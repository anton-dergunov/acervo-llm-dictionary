#!/usr/bin/env python3
"""Make the starters' stories and loops on this laptop, through the app's own routes and jobs.

    .venv/bin/python scripts/starter/make_showcase.py --expect-account ACCOUNT --expect-project PROJECT \\
        --lexibeat-bundle DIR --check
    .venv/bin/python scripts/starter/make_showcase.py ... --only es-MX            # measure the first
    .venv/bin/python scripts/starter/make_showcase.py ...                         # the rest; rerun to resume
    .venv/bin/python scripts/starter/make_showcase.py ... --remake "es-MX:A dog at the wedding"

The design is `docs/features/starter-vocabularies.md`, "Stories and loops". No account on the deployed server is touched, and
nothing is deployed: this starts the app's own server and LexiBeat on 127.0.0.1, against a scratch
directory, with **two providers from `providers.local.json`**: the Google Cloud credentials (pictures and
voices, billed to the project that is named) and the Gemini API key (the writing), and asks them
for `scripts/starter/showcase.yaml`'s stories and loops exactly as the Story and Loop dialogs do.

What it does, in order (a miss at any step stops it before a paid call):

1. **Checks**, spending nothing: the showcase against the app's story kinds and picture styles, the
   zips, the Whisper weights, LexiBeat's samples, and that the Google credentials are the ones named.
2. **Starts** LexiBeat and the server (a scrubbed environment, so no other credential is in reach),
   makes an account in the scratch database, adds those two through `POST /providers` and
   pins every order to the one meant for it through `PUT /models/selection`.
3. **Installs** each starter with the app's own import (`web/scripts/install-bundle.ts`; an import
   spends nothing), resolves the showcase words to ids, and asks for the stories, waits for them,
   and only then asks for the loops. Asked together, the first story was read while the loops were
   rendering, the two ran the Gemini voices out of their quota, and 14 stories of 39 were read, in
   part or whole, by a plain voice.
4. **Waits** and judges each from the replica, not from the job's state alone (a refused picture still
   ends a job `done`), and audits the model-call log: every call must have gone to one of the two.
   A whole story with a part read by a voice that takes no direction is named, with the `--remake`
   that makes it again.
5. **Collects** the complete ones into `data/starter/showcase/<id>/` (`web/scripts/starter-showcase-collect.ts`),
   which `web/scripts/starter-bundle.ts` carries into the zips.

Everything is under the scratch directory (`data/starter/showcase-run/`, ignored: it holds a copy of
the credentials) and the run is resumable: a story or loop already asked for is never asked for twice,
and one whose job was interrupted by stopping is queued again. A failed one is reported, and queued
again only with `--retry` (the app's own Try again). A whole one the owner does not want is deleted
through the app and asked for afresh with `--remake ID:IDEA`; re-recording cannot replace it, because
a story keeps the voice its first part was read in.

**Corrections** (`--revise`, with `scripts/starter/revisions.yaml`) change the words of what is
already made, through the app: a story part's text is replaced (`PUT /stories/{id}/parts/{part}`)
and read again in its own voice; a loop's script is corrected (`PUT /loops/{id}/script`) and the
loop rendered again in its own style and seed, so only the lines change. Then the vocabulary is
collected again. A correction already made is skipped, so the same command resumes.

**Rendering again** (`--render-again`) asks for every loop `--revise` did not render again, in its
own style and seed, so no line keeps a plain voice the directed ones ran out on. Its lines are not
written again: the stored script is what is said.

    .venv/bin/python scripts/starter/make_showcase.py ... --render-again   # after --revise; rerun to resume

**Reading again** (`--reread ID:IDEA:N[,N]`) reads the named parts of a story again, text unchanged, in
the voice the story is read in. Every run ends by naming each part whose latest reading, by the call
log, had a passage in a plain voice (the directed voices ran out partway through it, which the part's
row does not show) or kept a passage that said more than its text, with the `--reread` for it.

    .venv/bin/python scripts/starter/make_showcase.py ... --reread "nl-NL:Why bees dance:2,3"

**Recording a loop line again** (`--retake ID:LOOP:TAKE:TEXT`) drops the cached take that loop's last
render used for that line and renders the loop again in its own style and seed: every other line comes
back from the take cache, and this one is recorded afresh and heard by Whisper. For a take heard to say
something else than its text and kept by the check (`loops.md` §2.4).

    .venv/bin/python scripts/starter/make_showcase.py ... --retake "tr-TR:How do you feel?:0:angry"
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

import httpx
import yaml

from acervo.client import API_PATH, AcervoClient, AcervoError
from acervo.models import journal
from acervo.models.local import LOCAL_PATH

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SHOWCASE = HERE / "showcase.yaml"
REVISIONS = HERE / "revisions.yaml"
CATALOGUE = ROOT / "vocabularies" / "catalogue.json"
ZIPS = ROOT / "vocabularies" / "out"
COLLECTED = ROOT / "data" / "starter" / "showcase"
SCRATCH = ROOT / "data" / "starter" / "showcase-run"
LEXIBEAT_PIN = ROOT / "deploy" / "acervo" / "lexibeat" / "pin.json"
LEXIBEAT_WHEEL = ROOT / "vendor" / "lexibeat"
HEARING_PIN = ROOT / "models" / "hearing.json"
WEB = ROOT / "web"

PROVIDER = "vertex"          # pictures and voices, billed to the Google Cloud project that is named
TEXT_PROVIDER = "gemini-api"  # the writing, billed to the Gemini API key
# Which provider may answer each order. A call to any other pair stops the run.
ALLOWED = {"text": TEXT_PROVIDER, "quick": TEXT_PROVIDER, "image": PROVIDER,
           "audioPlain": PROVIDER, "audioExpressive": PROVIDER, "ocr": PROVIDER}
DEVICE = "showcase0000000"           # the one device that asks; any [a-z0-9]{1,32}
POLL_SECONDS = 20.0
# From here on a loop take waits for the directed voices whenever they refuse for a passing reason,
# a usage-guidelines refusal included (bdd3448b), so a render asked for since then has no line in a
# plain voice. A render from before may have; `--render-again` asks for those once more.
VOICES_WAIT = "2026-12-05T23:41:26Z"
SINGULAR = {"stories": "story", "loops": "loop"}
# What a started process may see of this shell. Nothing else: not another provider's key, not a
# Google variable that would let a library find another account's credentials.
KEPT_ENVIRONMENT = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "HF_HOME", "SSL_CERT_FILE")


class ShowcaseError(RuntimeError):
    """Something that stops the run, in a sentence the person running it can act on."""


# ── what is asked for ────────────────────────────────────────────────────


@dataclass(frozen=True)
class Word:
    lemma: str
    pos: str | None = None

    def label(self) -> str:
        return f"{self.lemma} ({self.pos})" if self.pos else self.lemma


@dataclass(frozen=True)
class StoryAsk:
    idea: str
    kind: str
    style: str
    note: str | None
    words: tuple[Word, ...]


@dataclass(frozen=True)
class LoopAsk:
    idea: str
    format: str
    words: tuple[Word, ...]


@dataclass(frozen=True)
class Selection:
    stories: tuple[StoryAsk, ...]
    loops: tuple[LoopAsk, ...]


def _words(entries: Iterable[Any]) -> tuple[Word, ...]:
    return tuple(Word(str(one["lemma"]), one.get("pos")) if isinstance(one, dict) else Word(str(one))
                 for one in entries)


def load_showcase(path: Path = SHOWCASE) -> tuple[int, dict[str, Selection]]:
    """The number of parts of every story and, for each vocabulary, what to ask for."""
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    chosen = {
        identifier: Selection(
            stories=tuple(StoryAsk(str(one["idea"]), str(one["kind"]), str(one["style"]),
                                   (str(one["note"]).strip() or None) if one.get("note") else None,
                                   _words(one["words"])) for one in entry.get("stories", [])),
            loops=tuple(LoopAsk(str(one["idea"]), str(one["format"]), _words(one["words"]))
                        for one in entry.get("loops", [])),
        )
        for identifier, entry in document["vocabularies"].items()
    }
    return int(document["parts"]), chosen


def word_ids(words: Iterable[Word], lexemes: Iterable[dict[str, Any]], vocabulary_id: str, *,
             glossed: bool = False) -> list[str]:
    """The ids of the words asked for, in the order asked, in one vocabulary.

    A word is named by its lemma, and by its part of speech where two words share the lemma; naming
    one that is missing, or one that two words share, is refused, since a story about the wrong word
    cannot be told from the right one afterwards. A loop speaks a word's `primaryGloss`, and the
    route refuses a word without one, so that is said here, before anything is written.
    """
    live = [one for one in lexemes if one.get("vocabularyId") == vocabulary_id and not one.get("deleted")]
    found: list[str] = []
    problems: list[str] = []
    for word in words:
        lemma = unicodedata.normalize("NFC", word.lemma)
        matches = [one for one in live if unicodedata.normalize("NFC", one.get("lemma") or "") == lemma
                   and (word.pos is None or one.get("pos") == word.pos)]
        if not matches:
            problems.append(f"there is no word {word.label()}")
        elif len(matches) > 1:
            problems.append(f"{len(matches)} words are {word.label()}; name the part of speech")
        elif glossed and not (matches[0].get("primaryGloss") or "").strip():
            problems.append(f"{word.label()} has no primaryGloss, so a loop cannot say it")
        else:
            found.append(matches[0]["id"])
    if len(set(found)) != len(found):
        problems.append("a word is named twice")
    if problems:
        raise ShowcaseError("; ".join(problems))
    return found


def story_request(ask: StoryAsk, parts: int, vocabulary_id: str, ids: list[str]) -> dict[str, Any]:
    """The body the Story dialog sends (`web/src/StoryDialog.tsx`): its "Anything else?" only when
    something was typed."""
    body: dict[str, Any] = {"deviceId": DEVICE, "vocabularyId": vocabulary_id, "lexemeIds": ids,
                            "typeId": ask.kind, "styleId": ask.style, "parts": parts}
    if ask.note:
        body["guidance"] = ask.note
    return body


def format_problem(format_id: str, schema: dict[str, Any]) -> str | None:
    """Why this server cannot make the format as itself, or None. A format that lacks something it
    needs falls back to a plainer one, and a showcase of three kinds must not quietly hold two."""
    found = next((one for one in schema.get("formats", []) if one.get("id") == format_id), None)
    if found is None:
        return f"the generator has no format {format_id}"
    lacking = [need for need in found.get("requires", [])
               if (need == "writer" and not schema.get("writerAvailable"))
               or (need == "multilingual_voice" and not schema.get("mixesLanguages"))]
    return f"{format_id} needs {', '.join(lacking)}, which these providers lack" if lacking else None


def loop_request(ask: LoopAsk, vocabulary_id: str, ids: list[str], schema: dict[str, Any]) -> dict[str, Any]:
    """The body the Loop dialog sends: the format's own defaults, and no music chosen (surprise me)."""
    found = next(one for one in schema["formats"] if one["id"] == ask.format)
    switches = {name: spec["default"] for name, spec in found.get("switches", {}).items()}
    return {"deviceId": DEVICE, "vocabularyId": vocabulary_id, "lexemeIds": ids, "format": ask.format,
            "switches": switches}


# ── what counts as made ──────────────────────────────────────────────────


def story_problem(parts: list[dict[str, Any]], expected: int, narrated: bool) -> str | None:
    """What a story still lacks, or None when it is whole. A refused picture ends its job `done`, so
    this reads the parts themselves."""
    if len(parts) < expected:
        return f"{len(parts)} of {expected} parts written"
    undrawn = [index + 1 for index, part in enumerate(parts) if not part.get("imageRef")]
    if undrawn:
        return f"no picture for part {', '.join(map(str, undrawn))}"
    unread = [index + 1 for index, part in enumerate(parts) if narrated and not part.get("audioSegments")]
    if unread:
        return f"no narration for part {', '.join(map(str, unread))}"
    return None


def loop_problem(loop: dict[str, Any], asked: str) -> str | None:
    if not loop.get("audioRef"):
        return "no track"
    if loop.get("fallbackFrom") or loop.get("format") != asked:
        return f"made as {loop.get('format')} instead of {asked}"
    return None


def plain_parts(parts: list[dict[str, Any]], directed: set[tuple[str, str]]) -> list[int]:
    """The parts (from 1) of a read story whose voice is not one that takes a direction: the ones the
    Gemini voices ran out on, read by Wavenet in another speaker."""
    return [index + 1 for index, part in enumerate(parts) if part.get("audioSegments")
            and (part.get("audioProviderId"), part.get("audioModelId")) not in directed]


def narration_faults(lines: Iterable[str], directed: set[tuple[str, str]]) -> dict[tuple[str, str], list[str]]:
    """What is wrong with each story part's latest reading, from the call log, keyed (story, part).

    The row cannot say it: when the directed voices run out partway through a part, the passages left
    are read by a plain voice while the part keeps its pin (`services/story_audio.py`), and a passage
    that said more than its text and was kept looks like any other. The log says both: the
    `pronounce-story` calls and the `said-more remedy=kept` lines of a reading come before the
    `story-audio outcome story=… passages=` line that ends it. A part read again cleanly has no fault."""
    calls: list[str] = []
    kept = 0
    faults: dict[tuple[str, str], list[str]] = {}
    for line in lines:
        if " pronounce-story " in line and " ok in " in line:
            calls.append(line.split(" pronounce-story ", 1)[1].split(" ", 1)[0])
        elif " story-audio outcome " in line and "result=said-more" in line and "remedy=kept" in line:
            kept += 1
        elif " story-audio outcome story=" in line and " passages=" in line:
            fields = dict(one.split("=", 1) for one in line.split() if "=" in one)
            plain = sum(1 for call in calls if tuple(call.split(":", 1)) not in directed)
            found = ([f"{plain} passage{'s' * (plain != 1)} in a plain voice"] if plain else []) + (
                [f"{kept} passage{'s' * (kept != 1)} saying more than its text"] if kept else [])
            faults[(fields.get("story", ""), fields.get("part", ""))] = found
            calls, kept = [], 0
    return {key: found for key, found in faults.items() if found}


def rereads(names: Iterable[str], selections: dict[str, Selection], parts: int) -> dict[str, list[tuple[str, list[int]]]]:
    """`ID:IDEA:N[,N…]` names of story parts to read again, by starter, each as (idea, positions from 1)."""
    wanted: dict[str, list[tuple[str, list[int]]]] = {}
    for name in names:
        identifier, _, rest = name.partition(":")
        idea, _, numbers = rest.rpartition(":") if ":" in rest else (rest, "", "")
        identifier, idea = identifier.strip(), idea.strip()
        selection = selections.get(identifier)
        if selection is None:
            raise ShowcaseError(f"--reread {name!r}: no starter {identifier!r} in showcase.yaml")
        if not any(one.idea == idea for one in selection.stories):
            raise ShowcaseError(f"--reread {name!r}: {identifier} has no story {idea!r}; its stories are "
                                f"{', '.join(one.idea for one in selection.stories)}")
        try:
            positions = sorted({int(one) for one in numbers.split(",")})
        except ValueError:
            positions = []
        if not positions or not all(1 <= one <= parts for one in positions):
            raise ShowcaseError(f"--reread {name!r}: name the parts as numbers from 1 to {parts}, such as {identifier}:{idea}:2,3")
        wanted.setdefault(identifier, []).append((idea, positions))
    return wanted


def retakes(names: Iterable[str], selections: dict[str, Selection]) -> dict[str, list[tuple[str, int, str]]]:
    """`ID:IDEA:TAKE:TEXT` names of loop lines to record again, by starter, each as (idea, take, text)."""
    wanted: dict[str, list[tuple[str, int, str]]] = {}
    for name in names:
        pieces = [one.strip() for one in name.split(":", 3)]
        if len(pieces) != 4 or not pieces[3] or not pieces[2].isdigit():
            raise ShowcaseError(f"--retake {name!r}: name the line as ID:LOOP:TAKE:TEXT, such as "
                                f"\"tr-TR:How do you feel?:0:angry\"")
        identifier, idea, take, text = pieces
        selection = selections.get(identifier)
        if selection is None:
            raise ShowcaseError(f"--retake {name!r}: no starter {identifier!r} in showcase.yaml")
        if not any(one.idea == idea for one in selection.loops):
            raise ShowcaseError(f"--retake {name!r}: {identifier} has no loop {idea!r}; its loops are "
                                f"{', '.join(one.idea for one in selection.loops)}")
        wanted.setdefault(identifier, []).append((idea, int(take), text))
    return wanted


@functools.lru_cache(maxsize=None)
def take_fields(line: str) -> dict[str, str] | None:
    """The fields of a `pronounce-take outcome` line, with `at` its time, or None for another line.
    Remembered, since the log is read through once per line recorded again; not to be changed."""
    if " pronounce-take outcome " not in line:
        return None
    # As `journal.outcome` writes them: only a double quote quotes, so `text=l'avion` is one word.
    lexer = shlex.shlex(line.split(" pronounce-take outcome ", 1)[1], posix=True)
    lexer.whitespace_split, lexer.commenters, lexer.quotes = True, "", '"'
    try:
        words = list(lexer)
    except ValueError:
        return None
    fields = dict(one.split("=", 1) for one in words if "=" in one)
    fields["at"] = line[:19]
    return fields


def take_recorded(lines: list[str], render: str, text: str, take: int) -> dict[str, str] | None:
    """The line that recorded the take a loop's render used for this line, or None.

    A render again reads most takes from the cache (`result=cached`), so the take it used is found by
    its line in that render (`rid`), then the line where those bytes were recorded, whose time is the
    time the file was written."""
    used = None
    for line in lines:
        fields = take_fields(line)
        if fields and fields.get("rid") == render and fields.get("text") == text and fields.get("take") == str(take):
            used = fields
    if used is None:
        return None
    if used.get("result") != "cached":
        return used
    same = ("lang", "text", "emotion", "take", "pair", "bytes")
    found = None
    for line in lines:
        fields = take_fields(line)
        if fields and fields.get("result") not in ("cached", "refused") and all(fields.get(k) == used.get(k) for k in same):
            found = fields
    return found


def recorded_since(lines: list[str], recorded: dict[str, str]) -> bool:
    """Whether the same line with the same direction was recorded again after `recorded`, by whichever
    model: another loop that shares the take has had it dropped, and the new one is in the cache."""
    same = ("lang", "text", "emotion", "take")
    return any(fields.get("result") not in ("cached", "refused") and fields["at"] > recorded["at"]
               and all(fields.get(k) == recorded.get(k) for k in same)
               for line in lines if (fields := take_fields(line)))


def take_files(root: Path, recorded: dict[str, str]) -> list[Path]:
    """The cached take files of exactly that size, written in that second (the take cache is keyed on
    what was sent, which this cannot rebuild, and a file is written just before its line)."""
    size = int(recorded.get("bytes") or -1)
    stamps = {recorded["at"]}
    when = time.mktime(time.strptime(recorded["at"], "%Y-%m-%d %H:%M:%S"))
    stamps.add(time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(when - 1)))
    return [path for path in root.glob("*/*/*") if path.is_file() and path.stat().st_size == size
            and time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(path.stat().st_mtime)) in stamps]


def voiced(job: dict[str, Any]) -> bool:
    """Whether a loop's last render was a change of music (a seed in its input; a first render has
    none) that finished since the voices wait, so every line is in a directed voice."""
    return (job.get("state") == "done" and "seed" in (job.get("input") or {})
            and str(job.get("createdAt") or "") >= VOICES_WAIT)


def remakes(names: Iterable[str], selections: dict[str, Selection]) -> dict[str, list[tuple[str, str]]]:
    """`ID:IDEA` names to remake, by starter, each as (kind, idea). An idea is one in showcase.yaml."""
    wanted: dict[str, list[tuple[str, str]]] = {}
    for name in names:
        identifier, _, idea = name.partition(":")
        selection = selections.get(identifier.strip())
        if selection is None:
            raise ShowcaseError(f"--remake {name!r}: no starter {identifier.strip()!r} in showcase.yaml")
        idea = idea.strip()
        kind = ("stories" if any(one.idea == idea for one in selection.stories)
                else "loops" if any(one.idea == idea for one in selection.loops) else None)
        if kind is None:
            raise ShowcaseError(f"--remake {name!r}: {identifier.strip()} has no story or loop {idea!r}; "
                                f"its ideas are {', '.join(one.idea for one in (*selection.stories, *selection.loops))}")
        wanted.setdefault(identifier.strip(), []).append((kind, idea))
    return wanted


# ── corrections ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Revision:
    """One correction: `before` replaced by `after` wherever it is, and why, for the list to check
    by ear. `form` is a taught word's surface form in a story, (old, new), when the correction
    changes it, so the reader still marks it; with no `before` and `after` it is (the word, a form)
    the text already uses and the word was never given, added to the part whose text has it. `quoted` is, in a loop, the words of the language being
    learnt that the guide line (intro, outro, remark) saying `after` quotes, so they are said in that
    language's voice rather than read by the guide; it replaces the line's list."""
    before: str
    after: str
    why: str
    form: tuple[str, str] | None = None
    quoted: tuple[str, ...] | None = None


def load_revisions(selections: dict[str, Selection], path: Path = REVISIONS) -> dict[str, dict[tuple[str, str], list[Revision]]]:
    """`revisions.yaml`: for each starter, for each idea, its corrections. Keyed (kind, idea)."""
    document = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
    found: dict[str, dict[tuple[str, str], list[Revision]]] = {}
    for identifier, ideas in (document or {}).items():
        selection = selections.get(identifier)
        if selection is None:
            raise ShowcaseError(f"{path.name}: no starter {identifier!r} in showcase.yaml")
        for idea, entries in (ideas or {}).items():
            kind = ("stories" if any(one.idea == idea for one in selection.stories)
                    else "loops" if any(one.idea == idea for one in selection.loops) else None)
            if kind is None:
                raise ShowcaseError(f"{path.name}: {identifier} has no story or loop {idea!r}")
            listed: list[Revision] = []
            for index, entry in enumerate(entries or []):
                where = f"{path.name}: {identifier} “{idea}” #{index + 1}"
                before, after = (str(entry.get(key) or "").strip() for key in ("from", "to"))
                quoted = entry.get("quoted")
                if quoted is not None:
                    if kind != "loops" or not (isinstance(quoted, list) and all(quoted)):
                        raise ShowcaseError(f"{where}: `quoted` is a list of words, and only in a loop")
                    missing = [str(one) for one in quoted if str(one) not in after]
                    if missing:
                        raise ShowcaseError(f"{where}: `to` does not say {', '.join(map(repr, missing))} of `quoted`")
                form = entry.get("form")
                if form is not None:
                    if kind != "stories" or not (isinstance(form, list) and len(form) == 2 and all(form)):
                        raise ShowcaseError(f"{where}: `form` is [old, new], and only in a story")
                if form is not None and not before and not after:
                    pass   # a form the story uses and never had: added where the text has it
                elif not before or not after or before == after:
                    raise ShowcaseError(f"{where}: needs a `from` and a different `to`")
                elif form is not None and str(form[1]) not in after:
                    raise ShowcaseError(f"{where}: the new form {form[1]!r} is not in `to`")
                listed.append(Revision(before, after, str(entry.get("why") or "").strip(),
                                       (str(form[0]), str(form[1])) if form else None,
                                       tuple(map(str, quoted)) if quoted is not None else None))
            found.setdefault(identifier, {})[(kind, idea)] = listed
    return found


def revised_text(value: str, revisions: Iterable[Revision], applied: set[int]) -> str:
    """`value` with every correction made, noting (by position) the ones that matched."""
    for index, revision in enumerate(revisions):
        if revision.before and revision.before in value:
            value = value.replace(revision.before, revision.after)
            applied.add(index)
    return value


def revised_script(value: Any, revisions: list[Revision], applied: set[int]) -> Any:
    """A loop script with every correction made in its words: every string but a `direction`, which
    is how a line is said rather than what."""
    if isinstance(value, str):
        return revised_text(value, revisions, applied)
    if isinstance(value, list):
        return [revised_script(one, revisions, applied) for one in value]
    if isinstance(value, dict):
        corrected = {key: one if key == "direction" else revised_script(one, revisions, applied)
                     for key, one in value.items()}
        if isinstance(value.get("text"), str) and "quoted" in value:
            # A guide line: a correction that names what it quotes sets the list, so a word it
            # brings in is said in the language being learnt rather than read by the guide.
            for index, revision in enumerate(revisions):
                if (revision.quoted is not None and revision.after in corrected["text"]
                        and list(revision.quoted) != list(corrected["quoted"] or [])):
                    corrected["quoted"] = list(revision.quoted)
                    applied.add(index)
        return corrected
    return value


def strings_of(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for one in value:
            yield from strings_of(one)
    elif isinstance(value, dict):
        for key, one in value.items():
            if key != "direction":
                yield from strings_of(one)


def outcomes(revisions: list[Revision], applied: set[int], now: Iterable[str],
             refused: dict[int, str] | None = None) -> list[tuple[str, Revision]]:
    """What became of each correction: `applied`; `REFUSED` by the server, with its sentence;
    `already`, its `from` gone and its `to` there (a run before this one made it); or `nowhere`,
    which is a mistake in `revisions.yaml`."""
    held = list(now)
    refused = refused or {}
    # A form added on its own is `already` once a run gave it, which is wherever its text still is.
    return [(f"REFUSED ({refused[index]})" if index in refused
             else "applied" if index in applied
             else "already" if any((revision.after or (revision.form or ("", ""))[1]) in one for one in held)
             else "nowhere", revision)
            for index, revision in enumerate(revisions)]


# ── whose credentials ────────────────────────────────────────────────────


def credential_file(entry: dict[str, Any]) -> Path:
    named = entry.get("credentials")
    if not isinstance(named, str):
        raise ShowcaseError(f"the {PROVIDER} entry of {LOCAL_PATH.name} must name its credentials file")
    return Path(named).expanduser()


def credential_problems(entry: dict[str, Any], file: dict[str, Any], account: str, project: str) -> list[str]:
    """What is wrong with the credentials, measured against the account and project that were named."""
    problems = []
    if file.get("type") != "authorized_user":
        problems.append(f"the credentials are a {file.get('type')} file; a person's sign-in was expected")
    if (entry.get("settings") or {}).get("project") != project:
        problems.append(f"the {PROVIDER} entry bills project {(entry.get('settings') or {}).get('project')}, "
                        f"not {project}")
    if file.get("quota_project_id") != project:
        problems.append(f"the credentials' quota project is {file.get('quota_project_id')}, not {project}")
    named = file.get("account")
    if named and named != account:
        problems.append(f"the credentials are {named}'s, not {account}'s")
    return problems


def identity_problems(named: str | None, revealed: str | None, account: str) -> list[str]:
    """Whose the credentials are, from the two places that can say: the file's own `account`, and what
    Google says of the token it gives for them. Neither is a guess to fill in for the other, so where
    neither says, the credentials are refused: they cannot be checked."""
    problems = []
    if not named and not revealed:
        problems.append("neither the credentials nor Google say whose they are, so they cannot be checked")
    if revealed and revealed != account:
        problems.append(f"Google says these credentials are {revealed}'s, not {account}'s")
    return problems


def token_account(file: dict[str, Any], http: Callable[..., httpx.Response] = httpx.get) -> str | None:
    """Whose sign-in Google says this is, where it says: the refresh token is exchanged for an access
    token and asked about. A sign-in granted only cloud scopes does not reveal an email, and then None
    is the answer, never a guess."""
    from google.auth.transport.requests import Request
    from google.oauth2 import credentials as user

    found = user.Credentials.from_authorized_user_info(file)
    found.refresh(Request())
    answer = http("https://oauth2.googleapis.com/tokeninfo", params={"access_token": found.token}, timeout=20)
    email = answer.json().get("email") if answer.status_code == 200 else None
    return str(email) if email else None


def provider_problems(view: dict[str, Any], account: str, project: str) -> list[str]:
    """What the server itself says it holds: the two providers and no other, the Google one as the one
    expected, both checks passed, and every order reaching only the provider it is meant for."""
    rows = view.get("providers", [])
    problems = []
    held = sorted(one.get("id") for one in rows)
    if held != sorted({PROVIDER, TEXT_PROVIDER}):
        problems.append(f"the server holds providers {held}, not only {PROVIDER} and {TEXT_PROVIDER}")
    for row in rows:
        if not (row.get("check") or {}).get("ok"):
            problems.append(f"the server's check of {row.get('id')} did not pass: {(row.get('check') or {}).get('said')}")
        if row.get("id") != PROVIDER:
            continue
        if (row.get("settings") or {}).get("project") != project:
            problems.append(f"the server's {PROVIDER} bills {(row.get('settings') or {}).get('project')}")
        named = (row.get("credential") or {}).get("account")
        # A file that names no account is not one, and the identity was checked with Google instead.
        if named and named != account:
            problems.append(f"the server's {PROVIDER} credentials are {named}'s")
    for kind, chain in view.get("chains", {}).items():
        elsewhere = sorted({pair["provider"] for pair in chain.get("pairs", [])} - {ALLOWED.get(kind, PROVIDER)})
        if elsewhere:
            problems.append(f"the {kind} order reaches {', '.join(elsewhere)}")
    return problems


def call_audit(lines: Iterable[str]) -> tuple[list[journal.Timing], list[str]]:
    """The call log's rows, and every pair whose provider is neither of the two."""
    rows = journal.summarise(lines)
    return rows, sorted({row.pair for row in rows if row.pair.split(":", 1)[0] not in (PROVIDER, TEXT_PROVIDER)})


def chains_for(vertex: dict[str, list[dict[str, Any]]],
               writer: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, str]]]:
    """The orders to pin, each to the one provider meant for it: the writing to the key-billed Gemini
    API's text models, pictures and voices to Vertex's, every model in the
    provider's own order, and for the expressive voices only the models that take a direction (the only
    ones that can be told how)."""
    def pairs(provider: str, models: dict[str, list[dict[str, Any]]], kind: str,
              keep: Callable[[dict[str, Any]], bool] = lambda _: True) -> list[dict[str, str]]:
        return [{"provider": provider, "model": one["id"]} for one in models.get(kind, []) if keep(one)]

    writing = pairs(TEXT_PROVIDER, writer, "text")
    return {"text": writing, "quick": writing,
            "image": pairs(PROVIDER, vertex, "image"), "audioPlain": pairs(PROVIDER, vertex, "audio"),
            "audioExpressive": pairs(PROVIDER, vertex, "audio", lambda one: bool(one.get("direction")))}


# ── the scratch directory ────────────────────────────────────────────────


class Scratch:
    """Everything a run keeps: the database, the media, the logs, who it is, and what has been asked."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.server = root / "server"
        self.media = root / "media"
        self.logs = root / "logs"
        self.state_path = root / "state.json"
        self.made_path = root / "showcase-made.json"
        self.state: dict[str, Any] = {}
        self.made: dict[str, Any] = {}

    def open(self, expectation: dict[str, str]) -> None:
        for folder in (self.server, self.media, self.logs):
            folder.mkdir(parents=True, exist_ok=True)
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
            changed = {name: value for name, value in expectation.items() if self.state.get(name) != value}
            if changed:
                raise ShowcaseError(
                    f"this scratch directory was begun for {', '.join(sorted(changed))} as "
                    f"{', '.join(repr(self.state.get(name)) for name in sorted(changed))}; a set made half "
                    f"under one account and half under another is not one set. Use another --scratch, or "
                    f"delete {self.root} to begin again.")
        else:
            self.state = {**expectation, "email": f"starters-{secrets.token_hex(3)}@scratch.example.com",
                          "password": secrets.token_urlsafe(24), "created": False}
            self.save_state()
        if self.made_path.exists():
            self.made = json.loads(self.made_path.read_text(encoding="utf-8"))

    def save_state(self) -> None:
        self.state_path.write_text(json.dumps(self.state, indent=2) + "\n", encoding="utf-8")
        self.state_path.chmod(0o600)

    def save_made(self) -> None:
        self.made_path.write_text(json.dumps(self.made, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ── processes ────────────────────────────────────────────────────────────


def scrubbed(extra: dict[str, str]) -> dict[str, str]:
    environment = {name: os.environ[name] for name in KEPT_ENVIRONMENT if name in os.environ}
    return {**environment, **extra}


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def wait_for(url: str, process: subprocess.Popen[bytes], what: str, seconds: float = 120.0) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ShowcaseError(f"{what} stopped on start (exit {process.returncode}); see its log in the scratch logs")
        try:
            if httpx.get(url, timeout=3).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise ShowcaseError(f"{what} did not answer at {url} within {int(seconds)} s")


SERVER_ENTRY = (
    "import uvicorn\n"
    "from acervo.api.app import create_app\n"
    "from acervo.settings import settings\n"
    "app = create_app(settings())\n"
    # A run makes loops and stories, not the nightly's or the samples' housekeeping: the music
    # samples would otherwise render every style's sample between the loops.
    "app.state.runner.ticks.clear()\n"
    # The collector reads the whole graph, takes seconds to load it, then asks again on the same
    # connection; uvicorn's 5 s keep-alive had closed it by then and Node's fetch failed with
    # ECONNRESET ("could not be reached"). A browser retries such a request; Node does not.
    "uvicorn.run(app, host='127.0.0.1', port=PORT, log_level='warning', timeout_keep_alive=600)\n"
)


class Stack:
    """LexiBeat and the app's server, on 127.0.0.1, until `stop`."""

    def __init__(self, scratch: Scratch, bundle: Path) -> None:
        self.scratch = scratch
        self.bundle = bundle
        self.processes: list[subprocess.Popen[bytes]] = []
        self.port = free_port()
        self.lexibeat_port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"

    def server_environment(self) -> dict[str, str]:
        logs, server = self.scratch.logs, self.scratch.server
        return scrubbed({
            "ACERVO_DB_PATH": str(server / "acervo.db"),
            "ACERVO_MEDIA_PATH": str(self.scratch.media),
            "ACERVO_PROMPTS_PATH": str(ROOT / "prompts"),
            "ACERVO_STROKES_PATH": str(ROOT / "vendor" / "strokes"),
            "ACERVO_DOWNLOADS_PATH": str(self.scratch.root / "downloads"),
            "ACERVO_DICTIONARIES_PATH": str(self.scratch.root / "dictionaries"),
            "ACERVO_WEB_PATH": str(self.scratch.root / "web"),
            "ACERVO_CALL_LOG_PATH": str(server / "model-calls.log"),
            "ACERVO_JOB_LOG_PATH": str(server / "jobs.log"),
            "ACERVO_ACTIVITY_LOG_PATH": str(server / "activity.log"),
            "ACERVO_LEXIBEAT_URL": f"http://127.0.0.1:{self.lexibeat_port}/api/v1",
            "HF_HUB_OFFLINE": "1",
            # A Google library that looked for a default sign-in would find nothing here.
            "CLOUDSDK_CONFIG": str(self.scratch.root / "no-gcloud"),
        })

    def admin_command(self) -> str:
        """What reads this run's logs as the app's own `admin log` does: the server's settings, pointed
        at the scratch directory."""
        names = ("ACERVO_DB_PATH", "ACERVO_CALL_LOG_PATH", "ACERVO_JOB_LOG_PATH", "ACERVO_ACTIVITY_LOG_PATH")
        environment = self.server_environment()
        return " ".join([*(f"{name}={environment[name]}" for name in names),
                         f"{Path(sys.executable).relative_to(ROOT) if Path(sys.executable).is_relative_to(ROOT) else sys.executable}",
                         "-m acervo.admin log --failed"])

    def create_account(self) -> None:
        if self.scratch.state.get("created"):
            return
        done = subprocess.run(
            [sys.executable, "-m", "acervo.admin", "accounts", "create", "--email", self.scratch.state["email"]],
            input=self.scratch.state["password"] + "\n", text=True, capture_output=True,
            env=self.server_environment(), check=False)
        if done.returncode != 0:
            raise ShowcaseError(f"the scratch account was not made: {done.stderr.strip() or done.stdout.strip()}")
        self.scratch.state["created"] = True
        self.scratch.save_state()

    def start(self) -> None:
        python = lexibeat_python(self.scratch)
        entry = Path(self.scratch.root / "lexibeat-serve.py")
        shutil.copyfile(ROOT / "deploy" / "acervo" / "lexibeat" / "serve.py", entry)
        lexibeat_log = (self.scratch.logs / "lexibeat.log").open("ab")
        # Politely: this machine has 16 GB and two heavy jobs would make it unusable.
        self.processes.append(subprocess.Popen(
            ["nice", "-n", "15", str(python), str(entry)], stdout=lexibeat_log, stderr=lexibeat_log,
            env=scrubbed({
                "ACERVO_API_URL": f"{self.url}{API_PATH}",
                "LEXIBEAT_BUNDLE_ROOT": str(self.bundle),
                "LEXIBEAT_SERVICE_OUT": str(self.scratch.root / "lexibeat-out"),
                "LEXIBEAT_SERVICE_HOST": "127.0.0.1",
                "LEXIBEAT_SERVICE_PORT": str(self.lexibeat_port),
                "LEXIBEAT_SERVICE_QUEUE": "4",
                "LEXIBEAT_SERVICE_RETAIN": "32",
            })))
        self.create_account()
        server_log = (self.scratch.logs / "server.log").open("ab")
        self.processes.append(subprocess.Popen(
            ["nice", "-n", "15", sys.executable, "-c", SERVER_ENTRY.replace("PORT", str(self.port))],
            stdout=server_log, stderr=server_log, env=self.server_environment(), cwd=ROOT))
        wait_for(f"http://127.0.0.1:{self.lexibeat_port}/api/v1/health", self.processes[0], "LexiBeat")
        wait_for(f"{self.url}{API_PATH}/health", self.processes[1], "the server")

    def stop(self) -> None:
        for process in reversed(self.processes):
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
        for process in self.processes:
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
        self.processes.clear()


def lexibeat_python(scratch: Scratch) -> Path:
    """LexiBeat's own interpreter: the pinned wheel and what its service needs, made once under the
    scratch directory, so the project's own environment stays as it is."""
    venv = scratch.root / "lexibeat-venv"
    python = venv / "bin" / "python"
    pin = json.loads(LEXIBEAT_PIN.read_text(encoding="utf-8"))
    wheel = LEXIBEAT_WHEEL / pin["artifacts"]["wheel"]["file"]
    if not wheel.exists():
        raise ShowcaseError(f"{wheel} is missing; run scripts/fetch_lexibeat.sh")
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != pin["artifacts"]["wheel"]["sha256"]:
        raise ShowcaseError(f"{wheel.name} is not the pinned wheel (deploy/acervo/lexibeat/pin.json)")
    stamp = venv / "installed-for"
    if python.exists() and stamp.exists() and stamp.read_text() == pin["version"]:
        return python
    shutil.rmtree(venv, ignore_errors=True)
    print(f"making LexiBeat's environment ({pin['version']}), once …", flush=True)
    subprocess.run(["uv", "venv", "--python", "3.12", str(venv)], check=True, capture_output=True)
    subprocess.run(["uv", "pip", "install", "--python", str(python), str(wheel),
                    "fastapi>=0.116,<1", "uvicorn>=0.35,<1", "pydantic>=2.9,<3", "httpx>=0.28,<1"], check=True)
    stamp.write_text(pin["version"])
    return python


# ── the checks that need nothing running ─────────────────────────────────


def local_entry(identifier: str = PROVIDER) -> dict[str, Any]:
    try:
        document = json.loads(LOCAL_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ShowcaseError(f"{LOCAL_PATH.name} does not exist; it lists the providers this laptop may call") from None
    entry = next((one for one in document.get("providers", []) if one.get("id") == identifier), None)
    if entry is None:
        raise ShowcaseError(f"{LOCAL_PATH.name} has no provider called {identifier}")
    return entry


def key_digest(entry: dict[str, Any]) -> str:
    """Which key the writing is billed to, as a digest: remembered beside the credentials' so a set is
    never made half with one key and half with another. The key itself is never kept or printed."""
    if not isinstance(entry.get("key"), str) or not entry["key"]:
        raise ShowcaseError(f"the {entry.get('id')} entry of {LOCAL_PATH.name} has no key")
    return hashlib.sha256(entry["key"].encode()).hexdigest()


def preflight(account: str, project: str, bundle: Path, selections: dict[str, Selection],
              only: list[str]) -> dict[str, Any]:
    """Everything that can be known without a server: the showcase, the files, the credentials."""
    problems: list[str] = []
    catalogue = {one["id"]: one for one in json.loads(CATALOGUE.read_text(encoding="utf-8"))["starters"]}
    from acervo.images.styles import load_styles
    from acervo.stories.types import load_types

    kinds, known_styles = load_types(), load_styles()
    for identifier in only:
        selection = selections[identifier]
        if identifier not in catalogue:
            problems.append(f"{identifier} is not a starter in catalogue.json")
        if not (ZIPS / f"acervo-starter-{identifier}.zip").exists():
            problems.append(f"vocabularies/out/acervo-starter-{identifier}.zip is missing; run web/scripts/starter-bundle.ts")
        for story in selection.stories:
            if story.kind not in kinds:
                problems.append(f"{identifier}: no story kind {story.kind}")
            if story.style not in known_styles:
                problems.append(f"{identifier}: no picture style {story.style}")
    pin = json.loads(LEXIBEAT_PIN.read_text(encoding="utf-8"))["bundle"]
    try:
        manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("asset_count") != pin["assets"] or not str(pin["root"]).endswith(f"v{manifest.get('version')}"):
            problems.append(f"{bundle} is not the pinned sample bundle ({pin['root']}, {pin['assets']} assets)")
    except (OSError, ValueError):
        problems.append(f"{bundle} holds no sample bundle manifest")
    try:
        from huggingface_hub import snapshot_download

        pinned = json.loads(HEARING_PIN.read_text(encoding="utf-8"))
        snapshot_download(pinned["model"], revision=pinned["revision"], allow_patterns=pinned["files"],
                          local_files_only=True)
    except Exception:  # noqa: BLE001 — whatever the reason, the check that listens would be let through
        problems.append("the Whisper weights are not in the Hugging Face cache; a directed take would go unchecked")
    writer = local_entry(TEXT_PROVIDER)
    key_digest(writer)
    entry = local_entry()
    path = credential_file(entry)
    try:
        file = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ShowcaseError("the credentials file named by the provider cannot be read") from None
    problems += credential_problems(entry, file, account, project)
    if not problems:
        try:
            revealed = token_account(file)
        except Exception as refused:  # noqa: BLE001 — a sign-in that does not refresh is a reason to stop
            problems.append(f"Google would not give a token for these credentials: {type(refused).__name__}")
        else:
            problems += identity_problems(file.get("account") or None, revealed, account)
    if problems:
        raise ShowcaseError("\n  ".join(["not ready:", *problems]))
    return {"entry": entry, "file": file, "writer": writer}


# ── the server, as the app's own client ──────────────────────────────────


class Run:
    """One account on the scratch server and what is asked of it."""

    def __init__(self, scratch: Scratch, stack: Stack, parts: int, account: str, project: str) -> None:
        self.scratch, self.stack, self.parts = scratch, stack, parts
        self.account, self.project = account, project
        self.client = AcervoClient(stack.url)
        self.records: dict[str, dict[str, dict[str, Any]]] = {}
        self.cursor = 0
        # The pairs that read with a direction, from the expressive order the run pinned.
        self.directed: set[tuple[str, str]] = set()

    def sign_in(self) -> None:
        self.client.sign_in(self.scratch.state["email"], self.scratch.state["password"])

    def pull(self) -> None:
        answer = self.client.pull_graph(self.cursor)
        for table, rows in (answer.get("changes") or {}).items():
            held = self.records.setdefault(table, {})
            for row in rows:
                held[row["id"]] = row
        self.cursor = answer.get("cursor", self.cursor)

    def table(self, name: str) -> list[dict[str, Any]]:
        return list(self.records.get(name, {}).values())

    # Vertex, and nothing else.

    def seed_provider(self, prepared: dict[str, Any]) -> None:
        view = self.client.models()
        held = {one["id"] for one in view["providers"]}
        if PROVIDER not in held:
            entry = {name: value for name, value in prepared["entry"].items()
                     if name not in ("key", "credentials", "position")}
            view = self.client.call("POST", f"{API_PATH}/providers", body={**entry, "credentials": prepared["file"]})
        if TEXT_PROVIDER not in held:
            # Its text models only: whatever else the entry lists (a voice) must not be reachable.
            entry = {name: value for name, value in prepared["writer"].items()
                     if name not in ("key", "credentials", "position")}
            entry["models"] = {"text": (entry.get("models") or {}).get("text", [])}
            view = self.client.call("POST", f"{API_PATH}/providers", body={**entry, "key": prepared["writer"]["key"]})
        models = {one["id"]: one["models"] for one in view["providers"]}
        wanted = chains_for(models[PROVIDER], models[TEXT_PROVIDER])
        empty = [kind for kind, pairs in wanted.items() if not pairs]
        if empty:
            raise ShowcaseError(f"the providers offer nothing for {', '.join(empty)}")
        view = self.client.call("PUT", f"{API_PATH}/models/selection", body={"chains": wanted})
        self.directed = {(pair["provider"], pair["model"])
                         for pair in view["chains"].get("audioExpressive", {}).get("pairs", [])}
        problems = provider_problems(view, self.account, self.project)
        if problems:
            raise ShowcaseError("the server does not hold what was named:\n  " + "\n  ".join(problems))
        print(f"providers: {PROVIDER} for {self.account} in {self.project} (pictures, voices), "
              f"{TEXT_PROVIDER} (writing)", flush=True)
        for kind, chain in view["chains"].items():
            print(f"  {kind:16} {', '.join(f'{pair['provider']}:{pair['model']}' for pair in chain['pairs']) or '—'}", flush=True)

    def narrated(self) -> bool:
        """Whether a story's narration is made by its job: the pregenerate switch, on by default."""
        settings = self.client.call("GET", f"{API_PATH}/pronunciations/settings")
        return bool((settings.get("pregenerate") or {}).get("stories", True))

    # Starters in, stories and loops asked for.

    def install(self, identifier: str) -> str:
        """The vocabulary a starter is in the account: the one it was installed as before, else the
        one the app's import adds. Found by what is new rather than by its name, which the import
        decides."""
        known = self.scratch.made.get(identifier, {}).get("vocabularyId")
        self.pull()
        if known and known in self.records.get("vocabularies", {}):
            return str(known)
        before = set(self.records.get("vocabularies", {}))
        print(f"{identifier}: installing the starter …", flush=True)
        subprocess.run(
            ["npx", "tsx", "scripts/install-bundle.ts", "--server", self.stack.url,
             "--email", self.scratch.state["email"], str(ZIPS / f"acervo-starter-{identifier}.zip")],
            cwd=WEB, input=self.scratch.state["password"] + "\n", text=True, check=True)
        self.pull()
        added = [one for key, one in self.records["vocabularies"].items() if key not in before and not one.get("deleted")]
        if len(added) != 1:
            raise ShowcaseError(f"{identifier}: installing it added {len(added)} vocabularies, not one")
        self.scratch.made.setdefault(identifier, {"stories": {}, "loops": {}})["vocabularyId"] = added[0]["id"]
        self.scratch.save_made()
        return str(added[0]["id"])

    def make(self, identifier: str, selection: Selection, vocabulary_id: str, schema: dict[str, Any],
             wanted: tuple[bool, bool]) -> None:
        entry = self.scratch.made.setdefault(identifier, {"vocabularyId": vocabulary_id, "stories": {}, "loops": {}})
        entry["vocabularyId"] = vocabulary_id
        lexemes = self.table("lexemes")
        if wanted[0]:
            for story in selection.stories:
                if f"{story.idea}" in entry["stories"]:
                    continue
                ids = word_ids(story.words, lexemes, vocabulary_id)
                made = self.client.call("POST", f"{API_PATH}/stories",
                                        body=story_request(story, self.parts, vocabulary_id, ids))
                entry["stories"][story.idea] = {"id": made["story"]["id"], "jobId": made["job"]["id"]}
                self.scratch.save_made()
                print(f"{identifier}: asked for the story “{story.idea}”", flush=True)
        if wanted[1]:
            for loop in selection.loops:
                if loop.idea in entry["loops"]:
                    continue
                ids = word_ids(loop.words, lexemes, vocabulary_id, glossed=True)
                made = self.client.call("POST", f"{API_PATH}/loops",
                                        body=loop_request(loop, vocabulary_id, ids, schema))
                entry["loops"][loop.idea] = {"id": made["loop"]["id"], "jobId": made["job"]["id"]}
                self.scratch.save_made()
                print(f"{identifier}: asked for the loop “{loop.idea}”", flush=True)

    # Waiting, and judging.

    def job(self, job_id: str) -> dict[str, Any]:
        """A job's state. The server forgets an ended job after two weeks (`runner.RETENTION`; an
        undismissed failure is kept), so one it no longer has ended, and the replica says the rest."""
        try:
            return self.client.job(job_id)
        except AcervoError as error:
            if error.code != "not_found":
                raise
            return {"state": "done", "forgotten": True}

    def judge(self, identifier: str, selection: Selection, narrated: bool, retry: bool) -> dict[str, str | None]:
        """Every item of one vocabulary asked for: None when whole, else what it lacks or is doing."""
        entry = self.scratch.made[identifier]
        asked = [(kind, ask, entry[kind][ask.idea]) for kind, asks in
                 (("stories", selection.stories), ("loops", selection.loops))
                 for ask in asks if ask.idea in entry[kind]]
        # The jobs first, then the replica: a job that has ended has written everything it will, so
        # a replica read after it cannot be older than what the job's state says.
        jobs = {held["jobId"]: self.job(held["jobId"]) for _, _, held in asked}
        self.pull()
        verdicts: dict[str, str | None] = {}
        for kind, ask, held in asked:
            if kind == "stories":
                parts = sorted((one for one in self.table("storyParts")
                                if one["storyId"] == held["id"] and not one.get("deleted")),
                               key=lambda one: one["position"])
                lacking = story_problem(parts, self.parts, narrated)
            else:
                loop = self.records.get("loops", {}).get(held["id"])
                lacking = loop_problem(loop, ask.format) if loop else "not found"
            if lacking is None and jobs[held["jobId"]].get("state") in ("queued", "running"):
                lacking = "being made again"   # a revised loop: the old track is still the row's
            job = jobs[held["jobId"]]
            if (lacking is None and kind == "loops" and "seed" in (job.get("input") or {})
                    and job.get("state") in ("failed", "cancelled")):
                # Rendered again and failed: the row still holds the old track, which would read as
                # whole. Asked for again by --render-again, never as a first render.
                verdicts[f"loop: {ask.idea}"] = (
                    f"FAILED ({job['state']}): its render again kept the old track. "
                    f"{job.get('message') or job.get('error') or ''} --render-again asks for it again").replace(".  ", ". ")
                continue
            verdicts[f"{SINGULAR[kind]}: {ask.idea}"] = (
                None if lacking is None else self.what_next(held, SINGULAR[kind], lacking, retry, jobs[held["jobId"]]))
        return verdicts

    def what_next(self, held: dict[str, Any], kind: str, lacking: str, retry: bool, job: dict[str, Any]) -> str:
        state = job.get("state")
        if state in ("queued", "running"):
            return f"{state}: {lacking}"
        again = state == "interrupted" or (retry and state in ("failed", "cancelled", "done"))
        if again:
            queued = self.client.call("POST", f"{API_PATH}/jobs", body={"kind": kind, "subject": {"kind": kind, "id": held["id"]}})
            held["jobId"] = queued["id"]
            self.scratch.save_made()
            return f"queued again ({state}): {lacking}"
        return f"FAILED ({state}): {lacking}. {job.get('message') or job.get('error') or ''}".rstrip()

    def wait(self, identifier: str, selection: Selection, narrated: bool, retry: bool,
             shown: dict[str, str | None] | None = None) -> bool:
        """Until every item is whole or has failed for good. True when all are whole. `shown` is what
        was already printed, so the loops' wait does not say the stories again."""
        shown = {} if shown is None else shown
        while True:
            verdicts = self.judge(identifier, selection, narrated, retry)
            for key, verdict in verdicts.items():
                if shown.get(key, "") != verdict:
                    print(f"{identifier}: {key} — {verdict or 'made'}", flush=True)
            shown.update(verdicts)
            if all(v is None or v.startswith("FAILED") for v in verdicts.values()):
                return all(v is None for v in verdicts.values())
            time.sleep(POLL_SECONDS)

    def remake(self, identifier: str, items: list[tuple[str, str]], again: bool) -> None:
        """Delete each named story or loop through the app and forget it, so it is asked for afresh.

        Once per item: what was deleted is remembered under `remade`, so running the same command
        again after a stop resumes rather than throwing away what the first one paid for. `again`
        makes one already remade once more."""
        entry = self.scratch.made.get(identifier, {})
        remade = entry.setdefault("remade", {})
        for kind, idea in items:
            held = entry.get(kind, {}).get(idea)
            if held is None:
                print(f"{identifier}: {SINGULAR[kind]} “{idea}” is not made; it will be asked for now", flush=True)
                continue
            if f"{kind}:{idea}" in remade and not again:
                print(f"{identifier}: the {SINGULAR[kind]} “{idea}” was made again already; "
                      f"--remake-again makes it once more", flush=True)
                continue
            state = self.job(held["jobId"]).get("state")
            if state in ("queued", "running"):
                raise ShowcaseError(f"{identifier}: the {SINGULAR[kind]} “{idea}” is still being made ({state}); "
                                    f"let it finish, then remake it")
            self.client.call("DELETE", f"{API_PATH}/{kind}/{held['id']}", headers={"X-Acervo-Device": DEVICE})
            remade[f"{kind}:{idea}"] = held["id"]
            del entry[kind][idea]
            self.scratch.save_made()
            print(f"{identifier}: deleted the {SINGULAR[kind]} “{idea}” to make it again", flush=True)

    def revise(self, identifier: str, wanted: dict[tuple[str, str], list[Revision]]) -> list[str]:
        """Make this starter's corrections through the app and answer with the report lines.

        Each re-record or re-render is noted under `revising` before it is asked for and dropped once
        it is, so a run stopped between the edit and the recording finishes it next time even though
        its `from` is gone by then. Stories are read again here (the route is synchronous); a loop's
        render is a job, waited for before the next is asked for, and judged by `wait` like any other.
        An edit the server refuses is reported as `REFUSED` with its sentence and the run goes on, so
        one bad entry does not leave the rest of a run of hours undone; a rerun once it is fixed
        makes it."""
        entry = self.scratch.made.get(identifier, {})
        pending = entry.setdefault("revising", {})
        report: list[str] = []
        self.pull()
        for (kind, idea), revisions in wanted.items():
            held = entry.get(kind, {}).get(idea)
            if held is None:
                raise ShowcaseError(f"{identifier}: the {SINGULAR[kind]} “{idea}” is not made, so it cannot be revised")
            key = f"{kind}:{idea}"
            if kind == "stories":
                applied, now, refused = self.revise_story(identifier, idea, held["id"], revisions, pending, key)
            else:
                applied, now, refused = self.revise_loop(identifier, idea, held, revisions, pending, key)
            if applied:
                entry["revised"] = int(entry.get("revised", 0)) + 1
                self.scratch.save_made()
            for verdict, revision in outcomes(revisions, applied, now, refused):
                change = (f"«{revision.before}» → «{revision.after}»" if revision.before
                          else f"form «{revision.form[1] if revision.form else ''}» of «{revision.form[0] if revision.form else ''}»")
                report.append(f"{identifier}: {SINGULAR[kind]} “{idea}” {verdict}: {change}"
                              + (f" ({revision.why})" if revision.why else ""))
        return report

    def revise_story(self, identifier: str, idea: str, story_id: str, revisions: list[Revision],
                     pending: dict[str, Any], key: str) -> tuple[set[int], list[str], dict[int, str]]:
        parts = sorted((one for one in self.table("storyParts")
                        if one["storyId"] == story_id and not one.get("deleted")),
                       key=lambda one: one["position"])
        words = [one for one in self.table("storyWords") if one["storyId"] == story_id and not one.get("deleted")]
        applied: set[int] = set()
        refused: dict[int, str] = {}
        now: list[str] = []
        fields = ("heading", "headingTranslation", "text", "translation")
        for part in parts:
            here: set[int] = set()
            changed = {field: revised_text(part.get(field) or "", revisions, here) for field in fields}
            changed = {field: value for field, value in changed.items() if value != (part.get(field) or "")}

            def word_of(form: str) -> dict[str, Any]:
                word = next((one for one in words if form in (one.get("forms") or [])
                             or one.get("sourceText") == form), None)
                if word is None:
                    raise ShowcaseError(f"{identifier}: no word of the story “{idea}” has the form {form!r}")
                return word

            forms: dict[str, list[str]] = {}
            for index in here:
                form = revisions[index].form
                if form is not None:
                    forms.setdefault(word_of(form[0])["id"], []).append(form[1])
            text = changed.get("text", part.get("text") or "")
            for index, revision in enumerate(revisions):
                if revision.before or revision.form is None or revision.form[1] not in text:
                    continue
                word = word_of(revision.form[0])
                if revision.form[1] not in [*(word.get("forms") or []), *forms.get(word["id"], [])]:
                    forms.setdefault(word["id"], []).append(revision.form[1])
                    here.add(index)
            if not changed and not forms:
                now += [part.get(field) or "" for field in fields]
                continue
            if "text" in changed:
                pending.setdefault(key, [])
                if part["id"] not in pending[key]:
                    pending[key].append(part["id"])
                self.scratch.save_made()
            try:
                answer = self.client.call("PUT", f"{API_PATH}/stories/{story_id}/parts/{part['id']}", body={
                    "deviceId": DEVICE, "revision": part["revision"], **changed,
                    **({"forms": forms} if forms else {})})
            except AcervoError as error:
                if not 400 <= error.status < 500:
                    raise
                if part["id"] in pending.get(key, []):
                    pending[key].remove(part["id"])
                    self.scratch.save_made()
                refused.update(dict.fromkeys(here, str(error)))
                now += [part.get(field) or "" for field in fields]
                print(f"{identifier}: story “{idea}” part {part['position'] + 1}: REFUSED: {error}", flush=True)
                continue
            applied |= here
            now += [changed.get(field, part.get(field) or "") for field in fields]
            print(f"{identifier}: story “{idea}” part {part['position'] + 1}: "
                  f"{', '.join(changed) + ' corrected' if changed else 'forms added'}", flush=True)
            if answer.get("unmarked"):
                print(f"{identifier}:   no longer marked: {', '.join(answer['unmarked'])} "
                      f"(give the new form with `form: [old, new]`)", flush=True)
        for part_id in list(pending.get(key, [])):
            self.client.call("POST", f"{API_PATH}/stories/{story_id}/parts/{part_id}/audio", body={"deviceId": DEVICE})
            pending[key].remove(part_id)
            self.scratch.save_made()
            print(f"{identifier}: story “{idea}”: a corrected part is read again", flush=True)
        pending.pop(key, None)
        self.scratch.save_made()
        return applied, now, refused

    def revise_loop(self, identifier: str, idea: str, held: dict[str, Any], revisions: list[Revision],
                    pending: dict[str, Any], key: str) -> tuple[set[int], list[str], dict[int, str]]:
        loop_id = held["id"]
        script = self.client.call("GET", f"{API_PATH}/loops/{loop_id}/script").get("script")
        if script is None:
            raise ShowcaseError(f"{identifier}: the loop “{idea}” has no script to correct")
        applied: set[int] = set()
        corrected = revised_script(script, revisions, applied)
        if corrected != script:
            pending[key] = "music"
            self.scratch.save_made()
            try:
                self.client.call("PUT", f"{API_PATH}/loops/{loop_id}/script", body={"script": corrected})
            except AcervoError as error:
                if not 400 <= error.status < 500:
                    raise
                pending.pop(key, None)
                self.scratch.save_made()
                print(f"{identifier}: loop “{idea}”: REFUSED: {error}", flush=True)
                return set(), list(strings_of(script)), dict.fromkeys(applied, str(error))
            print(f"{identifier}: loop “{idea}”: script corrected", flush=True)
        if pending.get(key) == "music":
            self.render_loop(identifier, idea, held, lambda: pending.pop(key))
        return applied, list(strings_of(corrected)), {}

    def render_loop(self, identifier: str, idea: str, held: dict[str, Any],
                    asked: Callable[[], Any] = lambda: None) -> None:
        """Render a loop again in its own style and seed, the same music, so only its lines can differ,
        and wait for it. `asked` runs once the job is queued, before what is made is saved."""
        loop = self.records.get("loops", {}).get(held["id"]) or {}
        queued = self.client.call("POST", f"{API_PATH}/loops/{held['id']}/music",
                                  body={"family": loop.get("styleId"), "seed": loop.get("seed")})
        held["jobId"] = queued["job"]["id"]
        asked()
        self.scratch.save_made()
        print(f"{identifier}: loop “{idea}”: rendering again in {loop.get('styleId')}, seed {loop.get('seed')}", flush=True)
        self.settle_job(held["jobId"])

    def settle_job(self, job_id: str) -> None:
        # One render at a time: two at once ran the Gemini voices out of their per-minute quota,
        # and 21 of the Russian loops' lines fell through to a plain voice in another speaker.
        while self.job(job_id).get("state") in ("queued", "running"):
            time.sleep(POLL_SECONDS)

    def render_again(self, identifier: str, selection: Selection) -> tuple[int, int]:
        """Render again every loop of this starter whose track may hold a line in a plain voice, and
        answer how many were rendered and how many were left as they are.

        Nothing is kept to know which: a loop is left alone when its last job is a change of music
        finished since the voices wait (`voiced`), which is what this and `--revise` ask for, so a
        stopped run resumes. A render still open is waited for, not asked for twice."""
        entry = self.scratch.made.get(identifier, {})
        rendered = kept = 0
        self.pull()
        for loop in selection.loops:
            held = entry.get("loops", {}).get(loop.idea)
            if held is None:
                raise ShowcaseError(f"{identifier}: the loop “{loop.idea}” is not made, so it cannot be rendered again")
            job = self.job(held["jobId"])
            if job.get("state") in ("queued", "running"):
                print(f"{identifier}: loop “{loop.idea}”: a render is open; waiting for it", flush=True)
                self.settle_job(held["jobId"])
                job = self.job(held["jobId"])
            if job.get("forgotten"):
                raise ShowcaseError(f"{identifier}: the loop “{loop.idea}”'s last render is older than the server "
                                    f"keeps jobs, so whether its lines are all in directed voices cannot be told; "
                                    f"read the call log for it instead of rendering every loop again")
            if voiced(job):
                kept += 1
                continue
            self.render_loop(identifier, loop.idea, held)
            entry["rendered"] = int(entry.get("rendered", 0)) + 1
            self.scratch.save_made()
            rendered += 1
        return rendered, kept

    def voices(self, identifier: str, selection: Selection) -> bool:
        """Name every story part read, wholly or in a passage, by a voice that takes no direction, or
        keeping a passage that said more than its text, and the `--reread` that reads it again. True
        when there is none."""
        entry = self.scratch.made[identifier]
        self.pull()
        lines: list[str] = []
        # Oldest first: model-calls.log.2, .1, then the one being written.
        for path in sorted(self.scratch.server.glob("model-calls.log*"),
                           key=lambda one: -int(one.suffix[1:]) if one.suffix[1:].isdigit() else 0):
            lines += path.read_text(encoding="utf-8", errors="replace").splitlines()
        faults = narration_faults(lines, self.directed)
        clean = True
        for story in selection.stories:
            held = entry["stories"].get(story.idea)
            if held is None:
                continue
            parts = sorted((one for one in self.table("storyParts")
                            if one["storyId"] == held["id"] and not one.get("deleted")),
                           key=lambda one: one["position"])
            found = {number: ["read by a plain voice"] for number in plain_parts(parts, self.directed)}
            for part in parts:
                for fault in faults.get((held["id"], part["id"]), []):
                    found.setdefault(part["position"] + 1, []).append(fault)
            for number, what in sorted(found.items()):
                print(f"{identifier}: the story “{story.idea}” part {number}: {'; '.join(dict.fromkeys(what))}", flush=True)
            if found:
                clean = False
                print(f"{identifier}:   --reread \"{identifier}:{story.idea}:{','.join(map(str, sorted(found)))}\" "
                      f"reads it again", flush=True)
        return clean

    def reread(self, identifier: str, wanted: list[tuple[str, list[int]]]) -> None:
        """Read the named story parts again, in the voice the story is read in (`story_audio._pin`:
        its first recorded part's), with the text as it is. Each run reads again what it names."""
        entry = self.scratch.made.get(identifier, {})
        self.pull()
        for idea, positions in wanted:
            held = entry.get("stories", {}).get(idea)
            if held is None:
                raise ShowcaseError(f"{identifier}: the story “{idea}” is not made, so it cannot be read again")
            parts = {one["position"] + 1: one for one in self.table("storyParts")
                     if one["storyId"] == held["id"] and not one.get("deleted")}
            for number in positions:
                if number not in parts:
                    raise ShowcaseError(f"{identifier}: the story “{idea}” has no part {number}")
                self.client.call("POST", f"{API_PATH}/stories/{held['id']}/parts/{parts[number]['id']}/audio",
                                 body={"deviceId": DEVICE})
                entry["reread"] = int(entry.get("reread", 0)) + 1
                self.scratch.save_made()
                print(f"{identifier}: story “{idea}” part {number}: read again", flush=True)

    def retake(self, identifier: str, wanted: list[tuple[str, int, str]]) -> None:
        """Record the named loop lines again: drop each one's cached take and render the loop again in its
        own style and seed, so every other line comes back from the cache and only these are new (and
        heard by Whisper, as any new directed take is). Loops share a take of the same line, so one already
        recorded again for another loop is only rendered with."""
        entry = self.scratch.made.get(identifier, {})
        lines: list[str] = []
        for path in sorted(self.scratch.server.glob("model-calls.log*"),
                           key=lambda one: -int(one.suffix[1:]) if one.suffix[1:].isdigit() else 0):
            lines += path.read_text(encoding="utf-8", errors="replace").splitlines()
        rendering: dict[str, dict[str, Any]] = {}
        # Every take is found before any is dropped, so a line that cannot be found costs nothing.
        dropping: dict[Path, str] = {}
        for idea, take, text in wanted:
            held = entry.get("loops", {}).get(idea)
            if held is None:
                raise ShowcaseError(f"{identifier}: the loop “{idea}” is not made, so no line of it can be recorded again")
            recorded = take_recorded(lines, held["jobId"], text, take)
            if recorded is None:
                raise ShowcaseError(f"{identifier}: the loop “{idea}”'s last render has no take {take} of «{text}» in the call log")
            rendering[idea] = held
            if recorded_since(lines, recorded):
                print(f"{identifier}: loop “{idea}”: take {take} of «{text}» was recorded again for another loop", flush=True)
                continue
            files = take_files(self.scratch.server / "takes", recorded)
            if len(files) != 1:
                raise ShowcaseError(f"{identifier}: take {take} of «{text}» (recorded {recorded['at']}, {recorded.get('bytes')} "
                                    f"bytes) matches {len(files)} cached files, not one; nothing was dropped")
            dropping[files[0]] = (f"{identifier}: loop “{idea}”: dropped take {take} of «{text}» "
                                  f"({recorded.get('pair')}, recorded {recorded['at']})")
        for path, said in dropping.items():
            path.unlink()
            print(said, flush=True)
        self.pull()
        for idea, held in rendering.items():
            self.render_loop(identifier, idea, held)
            entry["rendered"] = int(entry.get("rendered", 0)) + 1
            self.scratch.save_made()
            new = [fields for line in self.scratch.server.joinpath("model-calls.log").read_text(
                       encoding="utf-8", errors="replace").splitlines()
                   if (fields := take_fields(line)) and fields.get("rid") == held["jobId"]
                   and fields.get("result") != "cached"]
            for fields in new:
                heard = f", first heard «{fields['heard']}»" if fields.get("heard") else ""
                print(f"{identifier}: loop “{idea}”: take {fields.get('take')} of «{fields.get('text')}» "
                      f"{fields.get('result')} by {fields.get('pair')}{heard}", flush=True)

    # The audit.

    def audit(self) -> None:
        lines: list[str] = []
        for path in sorted(self.scratch.server.glob("model-calls.log*")):
            lines += path.read_text(encoding="utf-8", errors="replace").splitlines()
        rows, elsewhere = call_audit(lines)
        if elsewhere:
            raise ShowcaseError(f"calls went to {', '.join(elsewhere)}, not only {PROVIDER} and {TEXT_PROVIDER}; see model-calls.log")
        print(f"calls: {sum(r.answered for r in rows)} answered, {sum(r.failed for r in rows)} failed, "
              f"all {PROVIDER} or {TEXT_PROVIDER}", flush=True)

    def collected(self, identifier: str) -> bool:
        """Whether this vocabulary's folder already holds exactly what is made: collecting is a full
        pull and every file again, so an unchanged vocabulary is not collected twice."""
        marks = self.scratch.root / "collected.json"
        held = json.loads(marks.read_text(encoding="utf-8")) if marks.exists() else {}
        return (held.get(identifier) == collectable(self.scratch.made[identifier])
                and (COLLECTED / identifier / "showcase.json").exists())

    def collect(self, identifier: str) -> None:
        if self.collected(identifier):
            print(f"{identifier}: collected already, unchanged", flush=True)
            return
        made = {identifier: self.scratch.made[identifier]}
        path = self.scratch.root / f"collect-{identifier}.json"
        path.write_text(json.dumps(made, ensure_ascii=False), encoding="utf-8")
        subprocess.run(
            ["npx", "tsx", "scripts/starter-showcase-collect.ts", "--server", self.stack.url,
             "--email", self.scratch.state["email"], "--made", str(path), "--out", str(COLLECTED / identifier)],
            cwd=WEB, input=self.scratch.state["password"] + "\n", text=True, check=True)
        # Only after the collector has moved a whole folder into place.
        marks = self.scratch.root / "collected.json"
        held = json.loads(marks.read_text(encoding="utf-8")) if marks.exists() else {}
        held[identifier] = collectable(self.scratch.made[identifier])
        marks.write_text(json.dumps(held, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def collectable(entry: dict[str, Any]) -> dict[str, Any]:
    """What a collection is of: the vocabulary and the ids of its stories and loops."""
    return {"vocabularyId": entry.get("vocabularyId"),
            "stories": {idea: held["id"] for idea, held in entry.get("stories", {}).items()},
            "loops": {idea: held["id"] for idea, held in entry.get("loops", {}).items()},
            # A correction, a render again or a part read again keeps every id, so each is counted, or it would read
            # as unchanged.
            **({"revised": entry["revised"]} if entry.get("revised") else {}),
            **({"rendered": entry["rendered"]} if entry.get("rendered") else {}),
            **({"reread": entry["reread"]} if entry.get("reread") else {})}


def settle(identifier: str, ok: bool) -> None:
    if not ok:
        print(f"{identifier}: not all made; fix what failed (--retry makes it again) and rerun", flush=True)


# ── the command ──────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--expect-account", default=os.environ.get("STARTER_EXPECT_ACCOUNT"),
                        help="the Google account the credentials must be (or STARTER_EXPECT_ACCOUNT)")
    parser.add_argument("--expect-project", default=os.environ.get("STARTER_EXPECT_PROJECT"),
                        help="the Google Cloud project that is billed (or STARTER_EXPECT_PROJECT)")
    parser.add_argument("--lexibeat-bundle", default=os.environ.get("LEXIBEAT_BUNDLE_ROOT"),
                        help="the pinned LexiBeat sample bundle's directory (or LEXIBEAT_BUNDLE_ROOT)")
    parser.add_argument("--scratch", default=str(SCRATCH), help="where the run keeps its database, media and logs")
    parser.add_argument("--only", help="comma-separated starter ids, in showcase order")
    parser.add_argument("--stories", action="store_true", help="only the stories")
    parser.add_argument("--loops", action="store_true", help="only the loops")
    parser.add_argument("--check", action="store_true", help="start everything, check it, install the starters and find every word; ask for nothing")
    parser.add_argument("--retry", action="store_true", help="queue a failed story or loop again (the app's Try again)")
    parser.add_argument("--no-collect", action="store_true", help="do not write data/starter/showcase/")
    parser.add_argument("--remake", action="append", default=[], metavar="ID:IDEA",
                        help="delete this story or loop and make it again (repeatable; without --only, "
                             "only the starters named here are visited)")
    parser.add_argument("--remake-again", action="store_true",
                        help="remake one that --remake has already made again in this scratch directory")
    parser.add_argument("--revise", action="store_true",
                        help="make the corrections in scripts/starter/revisions.yaml (without --only, "
                             "the starters named there), then collect again")
    parser.add_argument("--render-again", action="store_true",
                        help="render again, in its own style and seed, every loop not rendered since the "
                             "voices wait for their allowance, then collect again")
    parser.add_argument("--reread", action="append", default=[], metavar="ID:IDEA:N[,N]",
                        help="read these parts of a story again, in the story's own voice, then collect "
                             "again (repeatable; without --only, only the starters named here are visited)")
    parser.add_argument("--retake", action="append", default=[], metavar="ID:LOOP:TAKE:TEXT",
                        help="record this line of a loop again (its cached take is dropped and the loop "
                             "rendered again in its own seed), then collect again (repeatable)")
    arguments = parser.parse_args(argv)
    for name in ("expect_account", "expect_project", "lexibeat_bundle"):
        if not getattr(arguments, name):
            parser.error(f"--{name.replace('_', '-')} is required")

    parts, selections = load_showcase()
    try:
        remaking = remakes(arguments.remake, selections)
    except ShowcaseError as wrong:
        parser.error(str(wrong))
    try:
        revising = load_revisions(selections) if arguments.revise else {}
    except ShowcaseError as wrong:
        parser.error(str(wrong))
    try:
        rereading = rereads(arguments.reread, selections, parts)
    except ShowcaseError as wrong:
        parser.error(str(wrong))
    try:
        retaking = retakes(arguments.retake, selections)
    except ShowcaseError as wrong:
        parser.error(str(wrong))
    if retaking and (rereading or arguments.revise or arguments.render_again or arguments.check or remaking):
        parser.error("--retake records loop lines again; run it on its own")
    if rereading and (arguments.revise or arguments.render_again or arguments.check or remaking):
        parser.error("--reread reads made story parts again; run --revise, --render-again, --check "
                     "or --remake on their own")
    if arguments.revise and (arguments.check or remaking):
        parser.error("--revise corrects what is made; run --check or --remake on their own")
    if arguments.render_again and (arguments.revise or arguments.check or remaking or arguments.stories):
        parser.error("--render-again renders loops that are made; run --revise, --check, --remake "
                     "or --stories on their own")
    only = ([one.strip() for one in arguments.only.split(",")] if arguments.only
            else [one for one in selections if one in remaking] if remaking
            else [one for one in selections if one in rereading] if rereading
            else [one for one in selections if one in retaking] if retaking
            else [one for one in selections if one in revising] if arguments.revise else list(selections))
    unknown = [one for one in only if one not in selections]
    if unknown:
        parser.error(f"not in showcase.yaml: {', '.join(unknown)}")
    if arguments.check and remaking:
        parser.error("--check asks for nothing, so it remakes nothing")
    wanted = (not arguments.loops or arguments.stories, not arguments.stories or arguments.loops)
    scratch = Scratch(Path(arguments.scratch))
    stack = Stack(scratch, Path(arguments.lexibeat_bundle).expanduser())
    try:
        scratch.open({"account": arguments.expect_account, "project": arguments.expect_project,
                      "credentials": hashlib.sha256(credential_file(local_entry()).read_bytes()).hexdigest(),
                      "writing key": key_digest(local_entry(TEXT_PROVIDER))})
        prepared = preflight(arguments.expect_account, arguments.expect_project, stack.bundle, selections, only)
        stack.start()
        run = Run(scratch, stack, parts, arguments.expect_account, arguments.expect_project)
        run.sign_in()
        run.seed_provider(prepared)
        narrated = run.narrated()
        schema = run.client.call("GET", f"{API_PATH}/loops/schema")
        if not schema.get("productionBundle"):
            raise ShowcaseError("the generator does not hold the whole sample bundle")
        refused = [why for ask in {one.format for s in selections.values() for one in s.loops}
                   if (why := format_problem(ask, schema))]
        if refused:
            raise ShowcaseError("; ".join(refused))
        if not narrated:
            raise ShowcaseError("the account does not narrate stories as they are made")
        print("checks passed", flush=True)
        print(f"why something failed: {stack.admin_command()}", flush=True)
        failed = False
        for identifier in only:
            selection = selections[identifier]
            vocabulary_id = run.install(identifier)
            run.pull()
            # Every word is resolved before any is asked for, so a misnamed word stops this vocabulary
            # at no cost.
            for story in selection.stories:
                word_ids(story.words, run.table("lexemes"), vocabulary_id)
            for loop in selection.loops:
                word_ids(loop.words, run.table("lexemes"), vocabulary_id, glossed=True)
            if arguments.check:
                print(f"{identifier}: installed, and every word of its {len(selection.stories)} stories and "
                      f"{len(selection.loops)} loops is found", flush=True)
                continue
            if retaking:
                run.retake(identifier, retaking.get(identifier, []))
                ok = run.wait(identifier, selection, narrated, arguments.retry)
                run.audit()
                settle(identifier, ok)
                failed = failed or not ok
                if ok and not arguments.no_collect:
                    run.collect(identifier)
                continue
            if rereading:
                run.reread(identifier, rereading.get(identifier, []))
                ok = run.wait(identifier, selection, narrated, arguments.retry)
                run.audit()
                clean = run.voices(identifier, selection)
                settle(identifier, ok)
                failed = failed or not ok or not clean
                if ok and not arguments.no_collect:
                    run.collect(identifier)
                continue
            if arguments.revise:
                report = run.revise(identifier, revising.get(identifier, {}))
                ok = run.wait(identifier, selection, narrated, arguments.retry)
                run.audit()
                clean = run.voices(identifier, selection)
                print(f"{identifier}: corrections, to check by ear:", flush=True)
                for line in report:
                    print(f"  {line}", flush=True)
                settle(identifier, ok)
                if any(" REFUSED (" in line for line in report):
                    print(f"{identifier}: a correction was refused; fix it in revisions.yaml and rerun", flush=True)
                    failed = True
                failed = failed or not ok or not clean
                if ok and not arguments.no_collect:
                    run.collect(identifier)
                continue
            if arguments.render_again:
                rendered, kept = run.render_again(identifier, selection)
                print(f"{identifier}: {rendered} loops rendered again, {kept} already in directed voices", flush=True)
                ok = run.wait(identifier, selection, narrated, arguments.retry)
                run.audit()
                clean = run.voices(identifier, selection)
                settle(identifier, ok)
                failed = failed or not ok or not clean
                if ok and not arguments.no_collect:
                    run.collect(identifier)
                continue
            if remaking.get(identifier):
                run.remake(identifier, remaking[identifier], arguments.remake_again)
            # The stories first, whole, and only then the loops: asked together, the loops' takes and
            # the first story's narration ran the Gemini voices out of their quota at once.
            ok, shown = True, {}
            for stage in ((True, False), (False, True)):
                if not wanted[0 if stage[0] else 1]:
                    continue
                run.make(identifier, selection, vocabulary_id, schema, stage)
                ok = run.wait(identifier, selection, narrated, arguments.retry, shown) and ok
            clean = run.voices(identifier, selection)
            run.audit()
            settle(identifier, ok)
            failed = failed or not ok or not clean
            if ok and not arguments.no_collect:
                run.collect(identifier)
        return 1 if failed else 0
    except ShowcaseError as stopped:
        print(f"make_showcase: {stopped}", file=sys.stderr)
        return 2
    except AcervoError as refused:
        print(f"make_showcase: the server said: {refused}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("stopped; run it again to carry on", file=sys.stderr)
        return 130
    finally:
        stack.stop()


if __name__ == "__main__":
    raise SystemExit(main())
