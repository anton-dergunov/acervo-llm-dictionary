"""The rows and track of a loop a bundle carried, for `services/bundle_import` to write with the rest.

The other half of a bundle's `loops/` directory (`docs/features/export.md`, "Import"). The client
reads the bundle and finds the loop's words among the ones it is importing; this builds what the
render's store step would have written, without the render: **an import spends nothing**, so nothing
here calls the generator or a model, and nothing is queued. A server with no generator, or none of
its samples, holds and plays an imported loop all the same — which is why a starter carries its track.

**A loop arrives whole or not at all**, in `loops.store`'s order: the track first, the rows in the
import's one merge, which removes the track again if it raises. The import keeps the script last,
after the rows it belongs to, so New music says the same lines (`docs/features/loops.md` §2.18).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from acervo.domain.ids import new_record_id, now_instant
from acervo.errors import ApiError
from acervo.models.call import audio_mime
from acervo.services import loops
from acervo.services.story_import import Place, Read


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _optional(value: Any) -> str | None:
    return _text(value) or None


def _seconds(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError(400, "invalid_input", f"{what} has no time.")
    return float(value)


def _maybe_seconds(value: Any, what: str) -> float | None:
    return None if value is None else _seconds(value, what)


def _track(value: Any, read: Read) -> bytes:
    """The MP3 the bundle carries. A loop is stored exactly as it was rendered, so nothing else will do."""
    if not value:
        raise ApiError(400, "invalid_input", "That loop carries no track.")
    data = read(value, "That loop's track")
    if audio_mime(data) != "audio/mpeg":
        raise ApiError(400, "unreadable_audio", "That loop's track is not an MP3.")
    if len(data) > loops.TRACK_LIMIT:
        raise ApiError(400, "invalid_input", "That loop's track is too large to keep.")
    return data


@dataclass(frozen=True)
class Script:
    """What the writer wrote for a loop, kept once its rows are stored (`loop_scripts.keep`)."""

    loop_id: str
    format_id: str
    script: dict[str, Any] | None


def loop_changes(owner: str, device: str, body: Mapping[str, Any], *, vocabulary: Mapping[str, Any],
                 lexemes: Mapping[str, Mapping[str, Any]], position: int, read: Read,
                 place: Place) -> tuple[dict[str, list[dict[str, Any]]], Script]:
    """A finished loop's rows, its track placed, in `vocabulary` at `position`; and its script.

    `lexemes` holds every word the loop may name: the owner's stored ones and the import's own.
    """
    vocabulary_id = vocabulary["id"]

    format_id = _text(body.get("format"))
    if not format_id:
        raise ApiError(400, "invalid_input", "That loop names no format.")
    switches = body.get("switches") if body.get("switches") is not None else {}
    if not isinstance(switches, dict):
        raise ApiError(400, "invalid_input", "A loop's choices are a set of named values.")
    seed = loops._seed(body.get("seed"))
    script = body.get("script")
    if script is not None and not isinstance(script, dict):
        raise ApiError(400, "invalid_input", "That loop's script could not be read.")

    items = body.get("items") if isinstance(body.get("items"), list) else []
    if not loops.MIN_WORDS <= len(items) <= loops.MAX_WORDS or not all(isinstance(item, dict) for item in items):
        raise ApiError(400, "invalid_input",
                       f"A loop takes between {loops.MIN_WORDS} and {loops.MAX_WORDS} words.")
    ids = [_text(item.get("lexemeId")) for item in items]
    if len(set(ids)) != len(ids):
        raise ApiError(400, "invalid_input", "A loop cannot teach the same word twice.")
    for identifier in ids:
        # Not required to be alive, as a loop item's word is not (`domain/validation.py`); required to
        # be this owner's and in this vocabulary, as `loops.create` requires of a new loop.
        lexeme = lexemes.get(identifier)
        if lexeme is None:
            raise ApiError(404, "not_found", "One of that loop's words is not in your vocabulary.")
        if lexeme.get("vocabularyId") != vocabulary_id:
            raise ApiError(400, "invalid_input", "Every word in a loop is from one vocabulary.")

    cues = body.get("cues") if isinstance(body.get("cues"), list) else []
    for number, cue in enumerate(cues, start=1):
        if not isinstance(cue, dict):
            raise ApiError(400, "invalid_input", f"Line {number} of that loop could not be read.")
        item = cue.get("item")
        if item is not None and (isinstance(item, bool) or not isinstance(item, int) or not 0 <= item < len(items)):
            raise ApiError(400, "invalid_input", f"Line {number} of that loop names a word it does not have.")

    # Everything is read and checked before the track is written, so a refusal leaves nothing.
    audio = _track(body.get("track"), read)
    loop_id = new_record_id()
    item_ids = [new_record_id() for _ in items]
    at = now_instant()
    stamp = {"ownerId": owner, "deleted": False, "createdAt": at, "editedAt": at,
             "editedBy": device, "revision": 0}
    rows = {
        "loopItems": [{
            "id": item_ids[index], "loopId": loop_id, "lexemeId": ids[index], "position": index,
            # What was said, verbatim: the track says it, whatever the word reads like now.
            "sourceText": _text(item.get("sourceText")), "targetText": _text(item.get("targetText")),
            "emotion": _optional(item.get("emotion")),
            "startSeconds": _seconds(item.get("startSeconds"), f"Word {index + 1} of that loop"),
            "sourceRevealSeconds": _maybe_seconds(item.get("sourceRevealSeconds"), f"Word {index + 1} of that loop"),
            "targetRevealSeconds": _maybe_seconds(item.get("targetRevealSeconds"), f"Word {index + 1} of that loop"),
            "endSeconds": _seconds(item.get("endSeconds"), f"Word {index + 1} of that loop"),
            **stamp,
        } for index, item in enumerate(items)],
        "loopCues": [{
            "id": new_record_id(), "loopId": loop_id, "position": position,
            "group": cue.get("group") if isinstance(cue.get("group"), int) else 0,
            "kind": _text(cue.get("kind")), "section": _text(cue.get("section")),
            "loopItemId": item_ids[cue["item"]] if cue.get("item") is not None else None,
            "side": _optional(cue.get("side")), "role": _text(cue.get("role")),
            "language": _text(cue.get("language")), "text": cue.get("text") if isinstance(cue.get("text"), str) else "",
            "take": cue.get("take") if isinstance(cue.get("take"), int) else 0,
            "startSeconds": _seconds(cue.get("startSeconds"), f"Line {position + 1} of that loop"),
            "endSeconds": _seconds(cue.get("endSeconds"), f"Line {position + 1} of that loop"),
            **stamp,
        } for position, cue in enumerate(cues)],
    }
    duration = body.get("durationSeconds")

    reference = loops.track_reference(vocabulary["language"], loop_id, audio)
    place(reference, audio)
    return {
        "loops": [{
            "id": loop_id, "vocabularyId": vocabulary_id, "language": vocabulary["language"],
            # Facts about the track, stored as given: they are what replays its bed, and a server
            # whose generator has moved on says so the day the owner asks for new music.
            "styleId": _optional(body.get("styleId")), "seed": seed,
            "engineVersion": _optional(body.get("engineVersion")),
            "bedFingerprint": _optional(body.get("bedFingerprint")),
            "format": format_id, "switches": switches, "fallbackFrom": _optional(body.get("fallbackFrom")),
            "audioRef": reference, "audioMime": "audio/mpeg",
            "durationSeconds": float(duration) if isinstance(duration, (int, float)) and not isinstance(duration, bool) else None,
            "position": position,
            "starred": body.get("starred") is True, "archived": body.get("archived") is True,
            **stamp,
        }],
        **rows,
    }, Script(loop_id, format_id, script)
