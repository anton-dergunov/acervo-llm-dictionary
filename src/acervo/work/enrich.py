"""`enrich`: what a saved word gets, whoever saved it (`docs/architecture/jobs.md`).

Three steps, in this order: clips, then pictures (a brief, then one draw per sense), then
pronunciations. Clips first because one call covers every sense and it is the step that changes the
example set; pictures second because they are what the owner is waiting to see; pronunciations last
because they are invisible, and by then the examples are final.

**A meaning is filled in once, when it is created.** The job names the meanings the save created, and
whether the word itself is new; nothing here touches any other, and after it only the owner changes
one. The models are still shown the whole word, because telling its meanings apart is their work.

Each step reads what those meanings still lack from the graph when it starts, and reads its own switch
then too, so a job that rested carries on where it was and a setting changed mid-job affects the next
step to run. Whatever the owner did meanwhile stands: a picture or clip they removed is not lacking.
"None" is a finished outcome: a word with no clip or no picture is complete.

Every step calls the service function a route calls. Nothing here is a second pipeline.
"""

from __future__ import annotations

from acervo.article import GENERATED_STATUSES, live
from acervo.errors import ApiError
from acervo.images.ids import image_prompt_id
from acervo.pronunciation.ids import pronunciation_id
from acervo.pronunciation.targets import COLLECTION, current, wanted
from acervo.repository import clip_settings, graph, image_settings, pronunciation_settings
from acervo.services import clips, images, pronunciations
from acervo.work import retry
from acervo.work.kinds import Kind, register
from acervo.work.runner import JobContext, Step

# What the graph records as having written an enrichment. A device id like any other writer's.
DEVICE = "acervorunner"

STEPS = ("clips", "pictures", "pronunciations")


def _word(context: JobContext) -> tuple[list[str] | None, dict[str, list[dict]]]:
    """The meanings to fill in that the word still has, and the word's records. No list at all when the
    word is gone or set aside, and every step then skips it."""
    records = graph.article_records(context.owner, context.subject_id)
    if not any(row["id"] == context.subject_id and row.get("status") in GENERATED_STATUSES
               for row in live(records["lexemes"])):
        return None, records
    present = {row["id"] for row in live(records["senses"])}
    return [sense for sense in context.input.get("senses") or [] if sense in present], records


# ── clips ───────────────────────────────────────────────────────────────────


def find_clips(context: JobContext, step: Step) -> str | None:
    if not clip_settings.settings(context.owner).search_enabled:
        return "skipped"
    if not context.settings.speech_url:
        # A deployment without a corpus. Not a failure of this word.
        return "skipped"
    senses, records = _word(context)
    lacking = clips.unclipped(records, senses or [])
    if not lacking:
        return "skipped"
    step.gate()
    answer = clips.find_clips(context.settings, context.owner, DEVICE, context.subject_id, lacking)
    if not answer["searched"]:
        step.note(skipped=answer["skipped"])
        return "skipped"
    # Named, so the interface can tell when the pull has brought each.
    step.note(found=len(answer["examples"]),
              clips={row["senseId"]: row["id"] for row in answer["examples"]})
    return None


# ── pictures ────────────────────────────────────────────────────────────────


def _unbriefed(records: dict[str, list[dict]], senses: list[str]) -> list[str]:
    """Senses with no picture record at all. A removed one counts as a record: the picture it held was
    taken away, and is not to come back by itself."""
    held = {row["id"] for row in records["imagePrompts"]}
    return [sense for sense in senses if image_prompt_id(sense) not in held]


def _drawable(records: dict[str, list[dict]], senses: list[str]) -> list[dict]:
    """Rows with a brief that nothing has settled yet: not drawn, not declined, not removed. Each of
    those counts as an attempt, so the owner's removal during a rest holds when the job goes on."""
    return [
        row for row in live(records["imagePrompts"])
        if row["senseId"] in senses and row["prompt"].strip()
        and not row["imageRef"] and not row["attempts"]
    ]


def draw_pictures(context: JobContext, step: Step) -> str | None:
    if not image_settings.settings(context.owner).draw_enabled:
        return "skipped"
    senses, records = _word(context)
    if not senses:
        return "skipped"
    unbriefed = _unbriefed(records, senses)
    briefed = bool(unbriefed)
    if briefed:
        step.gate()
        images.brief_lexeme(context.settings, context.owner, DEVICE, context.subject_id, senses=unbriefed)
        senses, records = _word(context)
        if not senses:
            return "skipped"

    drawable = sorted(_drawable(records, senses), key=lambda row: row["id"])
    if not drawable:
        return None if briefed else "skipped"
    # A step put back to wait keeps what it had already drawn, so "2 of 3" stays true across a rest.
    done = int(step.record.get("done") or 0)
    total = done + len(drawable)
    refused = int((step.record.get("detail") or {}).get("refused") or 0)
    step.progress(done, total)
    for row in drawable:
        step.gate()
        drawn = images.render_prompt(context.settings, context.owner, DEVICE, row["id"])
        if not drawn.get("imageRef"):
            refused += 1
            step.note(refused=refused)
        done += 1
        step.progress(done, total)
    if refused:
        raise ApiError(
            502, "image_refused",
            f"{total - refused} of {total} pictures drawn; the provider declined the rest.",
        )
    return None


# ── pronunciations ──────────────────────────────────────────────────────────


def record_pronunciations(context: JobContext, step: Step) -> str | None:
    chosen = pronunciation_settings.settings(context.owner)
    if not chosen.words_in_advance:
        return "skipped"
    senses, records = _word(context)
    if senses is None:
        return "skipped"
    # A meaning added to a word it already had asks for nothing of the word's own.
    choice = {**chosen.pregenerate,
              "headword": bool(chosen.pregenerate.get("headword") and context.input.get("headword"))}
    clips_held = {row["id"]: row for row in records.get("pronunciations", [])}
    targets = [
        target for target in wanted(records, context.subject_id, choice, senses)
        if not current(clips_held.get(pronunciation_id(target.kind, target.id)), target)
    ]
    if not targets:
        return "skipped"
    done = int(step.record.get("done") or 0)
    total = done + len(targets)
    step.progress(done, total)
    failure: ApiError | None = None
    for target in targets:
        step.gate()
        try:
            pronunciations.pronounce(
                context.settings, context.owner, DEVICE, COLLECTION[target.kind], target.id
            )
        except ApiError as refusal:
            # A busy provider is the runner's to wait out, for every field at once. Anything else is
            # this field's own problem, and the next field may well be fine.
            if retry.is_transient(refusal.code):
                raise
            failure = failure or refusal
        done += 1
        step.progress(done, total)
    if failure is not None:
        raise failure
    return None


def enrich(context: JobContext) -> None:
    context.step("clips", lambda step: find_clips(context, step), lane="clip")
    context.step("pictures", lambda step: draw_pictures(context, step), lane="image")
    context.step("pronunciations", lambda step: record_pronunciations(context, step), lane="audio")


register(Kind("enrich", STEPS, enrich))
