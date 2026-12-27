"""`dictionary.install`: a published dictionary onto this server, for Install and Update in Settings ▸ Dictionaries
(`services/dictionaries/install.py`).

The largest is 130 MB, which is many minutes on a slow line, and the runner does one job at a time. So this
one downloads for a while and then puts itself back, and a word saved meanwhile is filled in before it goes on.
"""

from __future__ import annotations

import time
from pathlib import Path

from acervo import activity
from acervo.dictionaries.release import published
from acervo.errors import ApiError
from acervo.services.dictionaries import install
from acervo.work.kinds import Kind, register
from acervo.work.runner import Cancelled, JobContext, Requeue, Step

STEP = "dictionary.install"
# How long one turn may take, and how long to stand aside: long enough for a waiting job to be next.
TURN_SECONDS = 20.0
ASIDE_SECONDS = 0.5
# Each report is a write and a message to every open device.
REPORT_SECONDS = 1.0


def bring(context: JobContext, step: Step) -> None:
    wanted = published(context.subject_id)
    if wanted is None:
        raise ApiError(404, "not_found", "That dictionary is no longer published.")
    directory = Path(context.settings.dictionaries_path)
    began = reported = time.monotonic()

    def going_on(received: int) -> bool:
        nonlocal reported
        now = time.monotonic()
        if now - reported >= REPORT_SECONDS:
            reported = now
            context.check()
            step.progress(received, wanted.bytes)
        return now - began < TURN_SECONDS

    try:
        if not install.download(directory, wanted, going_on):
            raise Requeue(ASIDE_SECONDS)
        context.check()
        step.progress(wanted.bytes, wanted.bytes)
        install.install(directory, wanted)
    except Cancelled:
        install.give_up(directory, wanted)
        raise
    except ApiError as refusal:
        # The job log has the sentence. This has what the sentence leaves out.
        activity.note("dictionary not installed", failed=True, dictionary=wanted.id, code=refusal.code,
                      message=refusal.message, **refusal.noted)
        raise


register(Kind(STEP, (STEP,), lambda context: context.step(STEP, lambda step: bring(context, step))))
