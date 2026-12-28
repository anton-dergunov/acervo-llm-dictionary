"""Acervo's binding to the corpus's updates: settings in, an operation to follow and a history out.

The corpus is deployment-wide and its operator token is deployment configuration, so this is the
one place that token is attached to an update request. What the corpus says goes through
`clips/corpus.py`, the only module that reads its wire shape.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from acervo import trace
from acervo.clips.corpus import Corpus, CorpusError, Operation, Update
from acervo.errors import ApiError
from acervo.repository import corpus_settings
from acervo.services.clips import CORPUS_REFUSALS
from acervo.services.schedule import zone
from acervo.settings import Settings

#: What Settings ▸ Clips may ask for: the column, and the largest number. YouTube refuses long before
#: a thousand videos a night, and the bounds are only there to catch a slip of the finger.
NUMBERS = {"nightlyVideos": ("nightly_videos", 1_000, "New videos per night"),
           "videosPerLanguage": ("videos_per_language", 10_000, "Videos per language")}


def configured(settings: Settings) -> bool:
    return bool(settings.speech_url)


def _corpus(settings: Settings) -> Corpus:
    if not settings.speech_url:
        raise ApiError(
            503, "corpus_unconfigured",
            "This Acervo server has no spoken-usage corpus configured, so it cannot be updated.",
        )
    if not settings.speech_operator_token:
        raise ApiError(
            503, "corpus_unmanaged",
            "This Acervo server holds no operator token for the spoken-usage corpus, "
            "so it cannot ask for an update.",
        )
    return Corpus(settings.speech_url, operator_token=settings.speech_operator_token,
                  request_id=trace.current())


def _refusal(error: CorpusError) -> ApiError:
    status, code, message = CORPUS_REFUSALS.get(error.reason, CORPUS_REFUSALS["refused"])
    return ApiError(status, code, message.replace(", so nothing was added", ""))


def start_update(settings: Settings) -> Operation:
    """Start an update, or join the one the corpus is already running, with the numbers chosen in
    Settings ▸ Clips. The nightly run and Update now both come through here."""
    chosen = corpus_settings.settings()
    try:
        return _corpus(settings).start_update(target_videos=chosen.videos_per_language,
                                              acquisition_limit=chosen.nightly_videos)
    except CorpusError as error:
        raise _refusal(error) from None


def operation(settings: Settings, operation_id: str) -> Operation:
    try:
        return _corpus(settings).operation(operation_id)
    except CorpusError as error:
        raise _refusal(error) from None


# ── Settings ▸ Clips: how fast it grows ─────────────────────────────────────


def _moment(update: Update) -> datetime:
    moment = datetime.fromisoformat(update.completed_at)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _failed(update: Update) -> list[str]:
    return [one.language for one in update.languages if one.stopped == "failed"]


def _day(day: date, updates: list[Update]) -> dict[str, Any]:
    """One night's bar. Several updates in a day, newest first, are added up; what is said about it is
    the newest one's, except that a refusal or a failure is never hidden by a later success."""
    added: dict[str, int] = {}
    for update in updates:
        for one in update.languages:
            if one.downloaded:
                added[one.language] = added.get(one.language, 0) + one.downloaded
    return {
        "day": day.isoformat(),
        # Null for a day without an update, which is not a day that brought nothing.
        "added": sum(update.downloaded for update in updates) if updates else None,
        "total": next((update.videos for update in updates if update.videos is not None), None),
        "byLanguage": added,
        "refused": any(update.refused for update in updates),
        "failed": sorted({language for update in updates for language in _failed(update)}),
        "exhausted": [one.language for one in updates[0].languages
                      if one.stopped == "exhausted"] if updates else [],
        "error": next((update.error for update in updates if update.error), None),
    }


def growth_view(settings: Settings, now: datetime | None = None) -> dict[str, Any]:
    """What every night of the past year brought, and the two numbers that count.

    Days are the server's (`ACERVO_TIMEZONE`), like the hour of the nightly run. Every day from the first
    update on is there, so a night the server was off shows as a gap.
    """
    try:
        found = _corpus(settings).updates()
    except CorpusError as error:
        raise _refusal(error) from None
    chosen = corpus_settings.settings()
    local = zone(settings)
    today = (now or datetime.now(timezone.utc)).astimezone(local).date()
    by_day: dict[date, list[Update]] = {}
    for update in found.updates:
        by_day.setdefault(_moment(update).astimezone(local).date(), []).append(update)
    first = min(by_day, default=today)
    last = found.updates[0] if found.updates else None
    return {
        "nightlyVideos": chosen.nightly_videos or found.acquisition_limit,
        "videosPerLanguage": chosen.videos_per_language or found.target_videos,
        "today": today.isoformat(),
        "days": [_day(first + timedelta(days=place), by_day.get(first + timedelta(days=place), []))
                 for place in range((today - first).days + 1)],
        "last": last and {
            "at": _moment(last).isoformat(), "added": last.downloaded, "refused": last.refused,
            "failed": last.status != "completed" or bool(last.error or _failed(last)),
        },
    }


def apply_growth(body: dict[str, Any]) -> dict[str, Any]:
    """Keep the numbers named, for every update from the next one on. Asks the corpus nothing."""
    changes: dict[str, int] = {}
    for field, (column, most, label) in NUMBERS.items():
        if field in body:
            value = body[field]
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= most:
                raise ApiError(400, "invalid_input", f"{label} is a whole number from 1 to {most:,}.")
            changes[column] = value
    stored = corpus_settings.save(**changes) if changes else corpus_settings.settings()
    return {field: getattr(stored, column) for field, (column, _, _) in NUMBERS.items()}
