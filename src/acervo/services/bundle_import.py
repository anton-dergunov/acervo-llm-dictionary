"""Importing a bundle in one go: one upload, one plan, one transaction (`docs/features/export.md`, "Import").

The device reads the bundle — `web/src/yaml.ts` stays the only place YAML is understood — and
decides everything an import decides: which vocabulary each word goes in, which words are already
held and skipped, the ids it mints, which stories and loops arrive. It sends the zip itself once
(`receive`), then **one plan** naming every word as a parsed draft and every file by its path in the
zip (`apply`). This builds each word's records with the builder every save uses
(`articles.article_changes`), checks every file the plan names, places the files under their digest
names, and merges everything in **one transaction**. If anything fails, the files it placed are
removed and nothing is stored: an import lands whole or not at all.

The server never parses YAML or a bundle's layout here; it reads the files at the paths it was given.
**An import spends nothing**: the merge queues no job, and a job names the meanings it fills in, so
nothing is ever generated for an imported one unless the owner asks. A picture put back names the
model that drew it, so it can be redrawn by hand like any drawn picture.

The upload waits beside the media (`media/.imports/<owner>/<id>/bundle.zip`), so it never sits in
memory; one owner has at most one waiting, a new upload replacing it, and the plan's request removes
it however it ends. A server that stops with one waiting removes it when it starts (`sweep`).
"""

from __future__ import annotations

import os
import shutil
import time
import zipfile
from collections import defaultdict
from contextlib import nullcontext
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from acervo import activity
from acervo.domain.ids import is_record_id, new_record_id
from acervo.errors import ApiError
from acervo.images.ids import image_prompt_id, image_reference
from acervo.images.render import as_master
from acervo.models.call import audio_mime
from acervo.pronunciation.ids import pronunciation_id
from acervo.pronunciation.targets import KINDS, target_in
from acervo.repository import graph, loop_scripts
from acervo.repository.session import patient
from acervo.services import articles, pronunciations
from acervo.services import media as media_files
from acervo.services.loop_import import Script, loop_changes
from acervo.services.story_import import story_changes
from acervo.settings import Settings

IMPORTS = ".imports"
BUNDLE = "bundle.zip"
# A starter is ~170 MB; an export of a large vocabulary with every picture and recording can be a
# few GB. The limit is a refusal before a disk fills, not a judgement on any real bundle.
BUNDLE_LIMIT = 8 * 1024 * 1024 * 1024
# The largest single file the plan may name: a loop track is the largest, at `loops.TRACK_LIMIT`.
FILE_LIMIT = 128 * 1024 * 1024


def owner_directory(settings: Settings, owner: str) -> Path:
    return Path(settings.media_path) / IMPORTS / owner


def waiting_file(settings: Settings, owner: str) -> tuple[str, Path]:
    """A new import id and the file its upload is written to, replacing one the owner left waiting."""
    directory = owner_directory(settings, owner)
    if directory.exists():
        shutil.rmtree(directory, ignore_errors=True)
        activity.note("import replaced", owner=owner)
    import_id = new_record_id()
    (directory / import_id).mkdir(parents=True)
    return import_id, directory / import_id / BUNDLE


def discard(settings: Settings, owner: str, import_id: str) -> None:
    shutil.rmtree(owner_directory(settings, owner) / import_id, ignore_errors=True)


def sweep(settings: Settings) -> None:
    """Remove every upload a stopped server left waiting. Run at startup, when none can be in use."""
    root = Path(settings.media_path) / IMPORTS
    if not root.exists():
        return
    for directory in sorted(path for path in root.glob("*/*") if path.is_dir()):
        size = sum(one.stat().st_size for one in directory.rglob("*") if one.is_file())
        shutil.rmtree(directory, ignore_errors=True)
        activity.note("import abandoned", owner=directory.parent.name, id=directory.name, bytes=size)
    shutil.rmtree(root, ignore_errors=True)


def _list(plan: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    value = plan.get(key)
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(one, dict) for one in value):
        raise ApiError(400, "invalid_input", f"The import's {key} must be a list of objects.")
    return value


def _paths(plan: Mapping[str, Any]) -> list[Any]:
    """Every file the plan names, wherever it names one."""
    named: list[Any] = []
    for word in _list(plan, "words"):
        named += [picture.get("path") for picture in word.get("pictures") or [] if isinstance(picture, dict)]
    named += [recording.get("path") for recording in _list(plan, "recordings")]
    for story in _list(plan, "stories"):
        for part in story.get("parts") or []:
            if isinstance(part, dict):
                if part.get("picture"):
                    named.append(part["picture"])
                named += [one.get("audio") for one in part.get("passages") or [] if isinstance(one, dict)]
    named += [loop.get("track") for loop in _list(plan, "loops")]
    return named


def _name(entry: zipfile.ZipInfo) -> str:
    """A file's name in the zip, as the interface reads it (`web/src/bundleZip.ts`). A zip says whether a
    name is UTF-8, and a Mac's own archiver writes UTF-8 without saying so, which Python then reads as
    the character set of an old PC."""
    if entry.flag_bits & 0x800:
        return entry.filename
    try:
        return entry.filename.encode("cp437").decode("utf-8")
    except UnicodeError:
        return entry.filename


class _Bundle:
    """The uploaded zip, read only at the paths the plan names, and the files placed from it."""

    def __init__(self, settings: Settings, archive: zipfile.ZipFile | None) -> None:
        self.media = Path(settings.media_path)
        self.archive = archive
        self.entries = {_name(entry): entry for entry in archive.infolist()} if archive else {}
        self.placed: list[str] = []

    def read(self, path: Any, what: str) -> bytes:
        if not isinstance(path, str) or not path:
            raise ApiError(400, "invalid_input", f"{what} names no file.")
        entry = self.entries.get(path)
        if entry is None:
            raise ApiError(400, "invalid_input", f"{what} is not in the bundle ({path}).",
                           noted={"file": path})
        if entry.file_size > FILE_LIMIT:
            raise ApiError(400, "invalid_input", f"{what} is too large to keep ({path}).", noted={"file": path})
        with self.archive.open(entry) as source:
            return source.read(FILE_LIMIT + 1)

    def place(self, reference: str, data: bytes) -> None:
        """Write a file under its media name, whole or not at all, and remember it for a rollback."""
        destination = self.media / reference
        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = destination.with_name(destination.name + ".part")
        partial.write_bytes(data)
        os.replace(partial, destination)
        self.placed.append(reference)


def apply(settings: Settings, owner: str, device: str, import_id: str | None,
          plan: Mapping[str, Any]) -> dict[str, Any]:
    """Write everything the plan names in one transaction, and answer what was written.

    `import_id` is the upload the plan's files are read from; None for a plan that names no file (a
    single word file). The upload is removed however this ends.
    """
    started = time.monotonic()
    directory = None
    if import_id is not None:
        if not is_record_id(import_id):
            raise ApiError(404, "not_found", "That upload is not waiting; import the bundle again.")
        directory = owner_directory(settings, owner) / import_id
        if not (directory / BUNDLE).is_file():
            raise ApiError(404, "not_found", "That upload is not waiting; import the bundle again.",
                           noted={"import": import_id})
    try:
        named = _paths(plan)
        seen: set[str] = set()
        for path in named:
            if isinstance(path, str) and path in seen:
                raise ApiError(400, "invalid_input", f"The import names one file twice ({path}).",
                               noted={"file": path})
            seen.add(path)
        if named and directory is None:
            raise ApiError(400, "invalid_input", "The import names files, and no bundle was uploaded for it.")
        try:
            archive = zipfile.ZipFile(directory / BUNDLE) if directory is not None else None
        except zipfile.BadZipFile:
            raise ApiError(400, "invalid_input", "The upload is not a zip file.", noted={"import": import_id}) from None
        with archive or nullcontext():
            bundle = _Bundle(settings, archive)
            try:
                # It waits for another write rather than lose the upload to it, and the scripts kept
                # after the merge must not be refused once their loops are stored.
                with patient():
                    counts = _write(settings, owner, device, plan, bundle)
            except BaseException as failed:
                for reference in bundle.placed:
                    media_files.remove(bundle.media, reference, "rollback")
                activity.note("import rolled back", failed=True, import_id=import_id, files=len(bundle.placed),
                              reason=failed.message if isinstance(failed, ApiError) else type(failed).__name__)
                raise
    finally:
        if directory is not None:
            shutil.rmtree(directory, ignore_errors=True)
    activity.note("bundle imported", import_id=import_id, **counts,
                  seconds=round(time.monotonic() - started, 2))
    return counts


def _write(settings: Settings, owner: str, device: str, plan: Mapping[str, Any],
           bundle: _Bundle) -> dict[str, Any]:
    changes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    vocabularies = _list(plan, "vocabularies")
    topics = _list(plan, "topics")
    changes["vocabularies"] += vocabularies
    changes["topics"] += topics
    stored = articles.owned(owner)
    # The vocabularies and topics the bundle brings, so its words can name them before they are stored.
    held_by = articles.Known(
        stored.vocabularies + tuple(one for one in vocabularies if not one.get("deleted")),
        stored.topics + tuple(one for one in topics if not one.get("deleted")),
    )

    # Which word's records each recording's target is among, so it is found without a search.
    built_for: dict[str, Mapping[str, list[dict[str, Any]]]] = {}
    pictures = 0
    words = _list(plan, "words")
    for word in words:
        draft = word.get("draft")
        headword = str(draft.get("headword") or "") if isinstance(draft, Mapping) else ""
        minted = word.get("minted") if isinstance(word.get("minted"), list) else []
        try:
            built, lexeme_id = articles.article_changes(
                owner, device, draft, minted, vocabulary=word.get("vocabularyId"), held_by=held_by,
            )
        except ApiError as refused:
            raise ApiError(refused.status, refused.code, f"{headword or 'A word'}: {refused.message}",
                           noted={**refused.noted, "headword": headword}) from None
        prompts = {row["id"]: row for row in built.get("imagePrompts", [])}
        for picture in word.get("pictures") or []:
            sense_id = picture.get("senseId") if isinstance(picture, dict) else None
            row = prompts.get(image_prompt_id(sense_id)) if isinstance(sense_id, str) else None
            if row is None or row.get("senseId") != sense_id:
                raise ApiError(400, "invalid_input", f"{headword}: a picture names a meaning the word does not have.")
            data = bundle.read(picture.get("path"), f"The picture of {headword}")
            try:
                # Kept byte for byte when it already is a master, which a picture Acervo drew is.
                master = as_master(data)
            except Exception:  # noqa: BLE001 — every decoder failure means the same thing here
                raise ApiError(400, "unreadable_image", f"The picture of {headword} could not be read as an image.",
                               noted={"file": picture.get("path")}) from None
            reference = image_reference(lexeme_id, row["id"], master)
            bundle.place(reference, master)
            drawn_by = str(picture.get("drawnBy") or "").strip()[:240]
            # Put back as it was drawn: naming its model, and replaceable like any drawn picture.
            row.update(imageRef=reference, imageModelId=drawn_by or None, failureReason=None)
            pictures += 1
        for key, rows in built.items():
            changes[key] += rows
            if key in ("lexemes", "senses", "examples", "attestations"):
                for row in rows:
                    built_for[row["id"]] = built

    recordings = _list(plan, "recordings")
    for recording in recordings:
        kind, target_id = recording.get("targetKind"), recording.get("targetId")
        built = built_for.get(target_id) if isinstance(target_id, str) else None
        target = target_in(built, kind, target_id) if built is not None and kind in KINDS else None
        if target is None:
            raise ApiError(400, "invalid_input", "A recording names something this import does not bring.",
                           noted={"target": f"{kind}:{target_id}"})
        if recording.get("text") != target.text:
            raise ApiError(400, "invalid_input", f'A recording is of other words than "{target.text}".',
                           noted={"target": f"{kind}:{target_id}"})
        data = bundle.read(recording.get("path"), f'The recording of "{target.text}"')
        mime = audio_mime(data)
        if mime == "application/octet-stream":
            raise ApiError(400, "unreadable_audio", f'The recording of "{target.text}" could not be read as audio.',
                           noted={"file": recording.get("path")})
        provider_id = str(recording.get("providerId") or "").strip()
        model_id = str(recording.get("modelId") or "").strip()
        if not provider_id or not model_id:
            raise ApiError(400, "invalid_input",
                           f'The recording of "{target.text}" does not name the provider and model that recorded it.')
        clip_id = pronunciation_id(target.kind, target.id)
        reference = pronunciations.place_clip(settings, target, clip_id, data, mime)
        bundle.placed.append(reference)
        changes["pronunciations"].append(pronunciations.clip_row(
            device, target, None, clip_id, reference, mime, provider_id=provider_id[:80], model_id=model_id[:240],
            voice=str(recording.get("voice") or "") or None, emotion=str(recording.get("emotion") or "") or None,
        ))

    stories = _list(plan, "stories")
    loops = _list(plan, "loops")
    lexemes = _lexemes(owner, changes["lexemes"], stories + loops)
    vocabulary_of = {one["id"]: one for one in held_by.vocabularies}
    positions: dict[tuple[str, str], int] = {}

    def placed_in(kind: str, body: Mapping[str, Any]) -> tuple[Mapping[str, Any], int]:
        """The vocabulary a story or loop goes in, and its place there after the others."""
        vocabulary = vocabulary_of.get(body.get("vocabularyId"))
        if vocabulary is None:
            raise ApiError(404, "not_found", "That vocabulary is not yours.")
        key = (kind, vocabulary["id"])
        if key not in positions:
            positions[key] = (graph.next_story_position if kind == "story" else graph.next_loop_position)(
                owner, vocabulary["id"])
        position = positions[key]
        positions[key] += 1
        return vocabulary, position

    for story in stories:
        vocabulary, position = placed_in("story", story)
        for key, rows in story_changes(owner, device, story, vocabulary=vocabulary, lexemes=lexemes,
                                       position=position, read=bundle.read, place=bundle.place).items():
            changes[key] += rows
    scripts: list[Script] = []
    for loop in loops:
        vocabulary, position = placed_in("loop", loop)
        rows_of, script = loop_changes(owner, device, loop, vocabulary=vocabulary, lexemes=lexemes,
                                       position=position, read=bundle.read, place=bundle.place)
        for key, rows in rows_of.items():
            changes[key] += rows
        scripts.append(script)

    graph.merge_graph(owner, device, dict(changes), enqueue=None, doing="An import")
    # After the rows they belong to, as a render keeps them (`loop_import`).
    for script in scripts:
        loop_scripts.keep(owner, script.loop_id, script.format_id, script.script)
    return {
        "words": len(words), "pictures": pictures, "recordings": len(recordings),
        "stories": len(stories), "loops": len(loops), "files": len(bundle.placed),
    }


def _lexemes(owner: str, bringing: list[dict[str, Any]], made: list[dict[str, Any]]) -> dict[str, Any]:
    """Every word a story or loop names: the import's own, and the owner's stored ones it links to."""
    lexemes = {row["id"]: row for row in bringing}
    named = {
        str(one.get("lexemeId"))
        for body in made
        for one in (body.get("words") or body.get("items") or [])
        if isinstance(one, dict)
    }
    missing = [identifier for identifier in named if identifier not in lexemes]
    lexemes.update(graph.owned_records(owner, "lexemes", missing) if missing else {})
    return lexemes
