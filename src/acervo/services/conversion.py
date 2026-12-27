"""Opening the words an earlier version saved: the served application does it as it starts
(`docs/architecture/server.md`, "Changing the schema").

Only the served application, because nothing else has the database open then: an admin command runs
beside a server that does.
"""

from __future__ import annotations

import time

from acervo import activity
from acervo.repository import conversion
from acervo.services import snapshots
from acervo.settings import Settings


class ConversionFailed(RuntimeError):
    """The database is as it was. The message is the reason, for a log or a person."""


def bring_up_to_date(settings: Settings) -> None:
    """Convert the database if an earlier version wrote it, after keeping a copy of it as it is.

    Raises `SnapshotFailed` when the copy could not be made and `ConversionFailed` when the change
    could not; the database is untouched either way.
    """
    planned = conversion.pending(settings.database_path)
    if not planned:
        return
    before, after = planned[0].FROM_REVISION, planned[-1].TO_REVISION
    started = time.monotonic()
    kept = snapshots.before_update(settings)
    try:
        conversion.run(settings.database_path, planned)
    except Exception as failure:  # noqa: BLE001 - whatever a step raises, the server cannot start
        activity.note("database conversion failed", failed=True, **{"from": before, "to": after},
                      error=f"{type(failure).__name__}: {failure}")
        # It holds what the database still holds, and a server that is started over and over would
        # leave one each time.
        snapshots.discard(kept, "the conversion failed")
        raise ConversionFailed(str(failure)) from failure
    activity.note("database converted", **{"from": before, "to": after}, steps=len(planned),
                  seconds=round(time.monotonic() - started, 2), snapshot=kept.name)
    snapshots.prune_quietly(settings)
