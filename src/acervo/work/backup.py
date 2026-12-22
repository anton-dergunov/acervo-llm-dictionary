"""`backup`: the git backup run now, for Back up now in Settings ▸ Data (`services/backup.py`).

The nightly run's `backup` step calls the same function. Neither waits on a provider, so neither
holds a lane; a run is seconds once the first push of the pictures is made.
"""

from __future__ import annotations

from acervo.services import backup
from acervo.work.kinds import Kind, register
from acervo.work.runner import JobContext, Step

STEP = "backup"


def back_up(context: JobContext, step: Step) -> str | None:
    """None for done, `"skipped"` when the owner has set no repository. A failure is an `ApiError`
    whose sentence the runner puts on the step."""
    outcome = backup.run(context.settings, context.owner)
    if outcome is None:
        return "skipped"
    step.note(outcome=outcome.outcome, commit=outcome.commit, words=outcome.words,
              pictures=outcome.pictures)
    return None


def handler(context: JobContext) -> None:
    context.step(STEP, lambda step: back_up(context, step))


register(Kind("backup", (STEP,), handler))
