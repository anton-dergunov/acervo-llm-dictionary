"""Putting back a story a bundle carried: its rows, its pictures and its narration, in one go.

The other half of a bundle's `stories/` directory (`docs/features/export.md`, "Import"). The client
reads the bundle and finds the story's words among the ones it has just imported; this writes what
the story job would have written, without the job: **an import spends nothing**, so nothing here
calls a model and nothing is queued.

**A story arrives whole or not at all.** Every file is written first and the rows after, in one
merge, and a merge that raises takes every file it was about to name with it — the order
`services/story_audio._place_and_store` writes a part in. A story with three pictures and a fourth
missing because the upload stopped halfway would read as a story that failed to draw, and Try again
would then spend money finishing a story nobody asked for.

A separate module because `story_audio` already imports `stories`, and this needs both.
"""

from __future__ import annotations

import base64
import binascii
from pathlib import Path
from typing import Any

from acervo.domain.ids import new_record_id, now_instant
from acervo.errors import ApiError
from acervo.images.render import as_master
from acervo.models.call import audio_mime
from acervo.pronunciation import encode
from acervo.repository import graph
from acervo.services import media as media_files
from acervo.services import pronunciations, stories, story_audio
from acervo.settings import Settings


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _strings(value: Any) -> list[str]:
    return [one for one in value if isinstance(one, str)] if isinstance(value, list) else []


def _bytes(value: Any, what: str) -> bytes:
    """A file carried as base64 in the JSON body. Unreadable is the sender's fault, and says which file."""
    if not isinstance(value, str) or not value:
        raise ApiError(400, "invalid_input", f"{what} carries no file.")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError(400, "invalid_input", f"{what} is not a readable file.") from None


def import_story(settings: Settings, owner: str, device: str, body: dict[str, Any]) -> dict[str, Any]:
    """Write a finished story into one of the owner's vocabularies, and answer with its row."""
    vocabulary_id = _text(body.get("vocabularyId"))
    vocabulary = graph.owned_records(owner, "vocabularies", [vocabulary_id]).get(vocabulary_id)
    if vocabulary is None or vocabulary.get("deleted"):
        raise ApiError(404, "not_found", "That vocabulary is not yours.")

    words = body.get("words") if isinstance(body.get("words"), list) else []
    ids = [_text(word.get("lexemeId")) for word in words if isinstance(word, dict)]
    if len(ids) != len(words) or len(set(ids)) != len(ids):
        raise ApiError(400, "invalid_input", "A story names each of its words once.")
    held = graph.owned_records(owner, "lexemes", ids)
    for identifier in ids:
        # Not required to be alive, as a story word is not (`domain/validation.py`); required to be
        # this owner's and in this vocabulary, as `stories.create` requires of a new story.
        lexeme = held.get(identifier)
        if lexeme is None:
            raise ApiError(404, "not_found", "One of that story's words is not in your vocabulary.")
        if lexeme.get("vocabularyId") != vocabulary_id:
            raise ApiError(400, "invalid_input", "Every word in a story is from one vocabulary.")

    parts = body.get("parts") if isinstance(body.get("parts"), list) else []
    if not 1 <= len(parts) <= stories.MAX_PARTS or not all(isinstance(part, dict) for part in parts):
        raise ApiError(400, "invalid_input", f"A story has between 1 and {stories.MAX_PARTS} parts.")

    # Everything is read and checked before the first file is written, so a refusal leaves nothing.
    story_id = new_record_id()
    planned = []
    for number, part in enumerate(parts, start=1):
        text = part.get("text") if isinstance(part.get("text"), str) else ""
        if not text.strip():
            raise ApiError(400, "invalid_input", f"Part {number} of that story has no text.")
        picture = None
        if part.get("picture"):
            carried = _bytes(part["picture"], f"Part {number}'s picture")
            try:
                # Kept byte for byte when it already is a master, which a picture Acervo drew is.
                picture = as_master(carried)
            except Exception:  # noqa: BLE001 — every decoder failure means the same thing here
                raise ApiError(400, "unreadable_image", f"Part {number}'s picture could not be read as an image.") from None
        passages = part.get("passages") if isinstance(part.get("passages"), list) else []
        recorded = []
        for index, passage in enumerate(passages, start=1):
            if not isinstance(passage, dict) or not isinstance(passage.get("text"), str):
                raise ApiError(400, "invalid_input", f"Passage {index} of part {number} says nothing.")
            data = _bytes(passage.get("audio"), f"Passage {index} of part {number}")
            mime = audio_mime(data)
            if mime == "application/octet-stream":
                raise ApiError(400, "unreadable_audio", f"Passage {index} of part {number} could not be read as audio.")
            data, mime = encode.compact(data, mime)
            if len(data) > pronunciations.CLIP_LIMIT:
                raise ApiError(400, "invalid_input", f"Passage {index} of part {number} is too large to keep.")
            recorded.append((passage["text"], _text(passage.get("direction")), data, mime))
        # The reader tiles the passages onto the text by their lengths, so they must join back to it
        # exactly; a recording of other words would paint nothing and play the wrong sentence.
        if recorded and "".join(one[0] for one in recorded) != text:
            raise ApiError(400, "invalid_input", f"Part {number}'s recording is of other words than its text.")
        planned.append((new_record_id(), part, text, picture, recorded))

    media = Path(settings.media_path)
    written: list[str] = []
    try:
        rows = []
        for position, (part_id, part, text, picture, recorded) in enumerate(planned):
            image_ref = ""
            if picture is not None:
                image_ref = stories._picture_reference(story_id, part_id, picture)
                stories._place(media, image_ref, picture)
                written.append(image_ref)
            segments = []
            for index, (said, direction, data, mime) in enumerate(recorded):
                reference = story_audio.passage_reference(story_id, part_id, index, data, mime)
                stories._place(media, reference, data)
                written.append(reference)
                segments.append({"text": said, "direction": direction, "audioRef": reference,
                                 "audioMime": mime, "durationSeconds": story_audio.seconds_of(data)})
            voiced = bool(segments)
            rows.append({
                "id": part_id, "storyId": story_id, "position": position,
                "heading": _text(part.get("heading")), "headingTranslation": _text(part.get("headingTranslation")),
                "text": text, "translation": part.get("translation") if isinstance(part.get("translation"), str) else "",
                "imagePrompt": _text(part.get("imagePrompt")), "imageRef": image_ref,
                # A row may not name a drawing model with nothing drawn, nor a voice with nothing said.
                "imageModelId": _text(part.get("imageModelId")) if image_ref else "",
                "attempts": 0, "failureReason": "",
                "audioProviderId": _text(part.get("audioProviderId")) if voiced else "",
                "audioModelId": _text(part.get("audioModelId")) if voiced else "",
                "audioVoice": _text(part.get("audioVoice")) if voiced else "",
                "audioSegments": segments,
            })

        at = now_instant()
        stamp = {"ownerId": owner, "deleted": False, "createdAt": at, "editedAt": at,
                 "editedBy": device, "revision": 0}
        graph.merge_graph(owner, device, {
            "stories": [{
                "id": story_id, "vocabularyId": vocabulary_id, "language": vocabulary["language"],
                # Ids into config, stored as given: they are facts about the story, and a server that
                # lacks a style says so plainly the day the owner asks for a picture again.
                "typeId": _text(body.get("typeId")), "styleId": _text(body.get("styleId")),
                "title": _text(body.get("title")), "titleTranslation": _text(body.get("titleTranslation")),
                "emoji": _text(body.get("emoji")), "modelId": _text(body.get("modelId")),
                "position": graph.next_story_position(owner, vocabulary_id),
                "guidance": _text(body.get("guidance")), "parts": len(rows),
                "starred": body.get("starred") is True, "archived": body.get("archived") is True,
                **stamp,
            }],
            "storyParts": [{**row, **stamp} for row in rows],
            "storyWords": [{
                "id": new_record_id(), "storyId": story_id, "lexemeId": _text(word.get("lexemeId")),
                "position": index,
                # What the story was asked to teach; the word's own headword if the file left it out.
                "sourceText": _text(word.get("sourceText")) or str(held[_text(word.get("lexemeId"))].get("headword") or ""),
                "forms": _strings(word.get("forms")), "translationForms": _strings(word.get("translationForms")),
                **stamp,
            } for index, word in enumerate(words)],
        }, enqueue=None)
    except Exception:
        for reference in written:
            media_files.remove(media, reference, "rollback")
        raise
    return graph.owned_records(owner, "stories", [story_id])[story_id]
