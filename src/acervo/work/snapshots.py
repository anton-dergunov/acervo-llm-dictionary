"""The daily database snapshot: a runner tick, not a job and not a step of the nightly run.

It is owner-independent housekeeping with nothing to decide, like the photo sweep (`work/photos.py`):
a step would give each owner a switch over a copy of everybody's data, and a job would put a row in
the activity list every day. It looks once an hour and acts at most once per date, read in
`ACERVO_TIMEZONE`.

A day whose vocabulary matches the newest daily snapshot is skipped (`services/snapshots.py`) and
leaves a `snapshot unchanged` line instead, once that day, so a quiet tick is told apart from a dead
one.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date, datetime, timezone

from acervo import activity
from acervo.services import schedule, snapshots
from acervo.settings import Settings

log = logging.getLogger("acervo.work")

CHECK_EVERY_SECONDS = 60 * 60


def timer(settings: Settings, clock: Callable[[], float]) -> Callable[[], None]:
    """The runner tick that takes the day's snapshot. Looks at most once an hour."""
    last: list[float] = []
    done: list[date] = []

    def tick() -> None:
        now = clock()
        if last and now - last[0] < CHECK_EVERY_SECONDS:
            return
        last[:] = [now]
        moment = datetime.fromtimestamp(now, timezone.utc)
        zone = schedule.zone(settings)
        today = moment.astimezone(zone).date()
        if done and done[0] == today:
            return
        # A restart later the same day must not take a second one.
        if any(one.reason == snapshots.DAILY and one.taken.astimezone(zone).date() == today
               for one in snapshots.listed(settings)):
            done[:] = [today]
            return
        try:
            taken = snapshots.take(settings, snapshots.DAILY, now=moment, only_if_changed=True)
        except snapshots.SnapshotFailed:
            # Written to the activity log already. Tried again at the next hourly look.
            return
        except Exception as failure:  # noqa: BLE001 - unattended work writes its own line
            activity.note("snapshot failed", failed=True, reason=snapshots.DAILY,
                          error=f"The daily snapshot was not taken: {failure}")
            return
        done[:] = [today]
        if taken is None:
            snapshots.note_unchanged(settings, snapshots.DAILY)
        else:
            log.info("took the daily snapshot %s", taken.name)

    return tick
