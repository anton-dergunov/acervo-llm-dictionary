"""Putting back a loop a bundle carried: its rows, its track and its script, in one go.

The other half of a bundle's `loops/` directory (`docs/features/export.md`, "Import"). The client
reads the bundle and finds the loop's words among the ones it has just imported; this writes what the
render's store step would have written, without the render: **an import spends nothing**, so nothing
here calls the generator or a model, and nothing is queued. A server with no generator, or none of
its samples, holds and plays an imported loop all the same — which is why a starter carries its track.

**A loop arrives whole or not at all**, in `loops.store`'s order: the track first, the rows in one
merge, and the track removed again if that merge raises. The script is kept last, after the rows it
belongs to, so New music says the same lines (`docs/features/loops.md` §2.18).
"""

from __future__ import annotations

import base64
import binascii
from pathlib import Path
from typing import Any

from acervo.domain.ids import new_record_id, now_instant
from acervo.errors import ApiError
from acervo.models.call import audio_mime
from acervo.repository import graph, loop_scripts
from acervo.services import loops
from acervo.services import media as media_files
from acervo.settings import Settings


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


def _track(value: Any) -> bytes:
    """The MP3 carried as base64. A loop is stored exactly as it was rendered, so nothing else will do."""
    if not isinstance(value, str) or not value:
        raise ApiError(400, "invalid_input", "That loop carries no track.")
    try:
        data = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise ApiError(400, "invalid_input", "That loop's track is not a readable file.") from None
    if audio_mime(data) != "audio/mpeg":
        raise ApiError(400, "unreadable_audio", "That loop's track is not an MP3.")
    if len(data) > loops.TRACK_LIMIT:
        raise ApiError(400, "invalid_input", "That loop's track is too large to keep.")
    return data


def import_loop(settings: Settings, owner: str, device: str, body: dict[str, Any]) -> dict[str, Any]:
    """Write a finished loop into one of the owner's vocabularies, and answer with its row."""
    vocabulary_id = _text(body.get("vocabularyId"))
    vocabulary = graph.owned_records(owner, "vocabularies", [vocabulary_id]).get(vocabulary_id)
    if vocabulary is None or vocabulary.get("deleted"):
        raise ApiError(404, "not_found", "That vocabulary is not yours.")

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
    held = graph.owned_records(owner, "lexemes", ids)
    for identifier in ids:
        # Not required to be alive, as a loop item's word is not (`domain/validation.py`); required to
        # be this owner's and in this vocabulary, as `loops.create` requires of a new loop.
        lexeme = held.get(identifier)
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
    audio = _track(body.get("track"))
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

    media = Path(settings.media_path)
    reference = loops.place_track(settings, vocabulary["language"], loop_id, audio)
    try:
        graph.merge_graph(owner, device, {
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
                "position": graph.next_loop_position(owner, vocabulary_id),
                "starred": body.get("starred") is True, "archived": body.get("archived") is True,
                **stamp,
            }],
            **rows,
        }, enqueue=None)
    except Exception:
        media_files.remove(media, reference, "rollback")
        raise
    loop_scripts.keep(owner, loop_id, format_id, script)
    return graph.owned_records(owner, "loops", [loop_id])[loop_id]
