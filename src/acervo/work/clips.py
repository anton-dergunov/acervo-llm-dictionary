"""`clip.take`: the passage the owner found for a meaning (`docs/features/spoken-clips.md` §2.12).

A job because the passage has to be translated, which is a model call, and the owner has already
gone back to reading. The clip it replaces stays until the new one is written.
"""

from __future__ import annotations

from acervo.services import clips
from acervo.work.kinds import Kind, register
from acervo.work.runner import JobContext, Step

DEVICE = "acervorunner"


def take(context: JobContext, step: Step) -> None:
    step.gate()
    given = context.input
    taken = clips.take_clip(
        context.settings, context.owner, DEVICE, context.subject_id,
        str(given.get("segmentId") or ""), str(given.get("matchedForm") or ""),
        str(given.get("replaces") or ""),
    )
    # Named so the interface can tell when the pull has brought it.
    step.note(exampleId=taken["exampleId"])


register(Kind("clip.take", ("clip.take",),
              lambda context: context.step("clip.take", lambda step: take(context, step), lane="clip")))
