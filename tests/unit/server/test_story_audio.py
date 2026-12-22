"""Reading a story aloud: one voice for the whole story, whatever the models do.

Against the real service, the real chains and the real encoder. What is stubbed is the two providers
and only them — the text model (`acervo.models.call.completion`) that cuts a part into passages, and
Cloud TTS's adapter, which answers with a real WAV and records what it was asked. So a test can say
which voice read a passage, whether a direction reached it, and which pair was never asked.
"""

from __future__ import annotations

import io
import logging
import math
import struct
import wave
from pathlib import Path

import litellm
import pytest
from test_story_jobs import (
    Models, a_story, brief_reply, story_reply, translation_reply,
)

from acervo.models.errors import ProviderUnavailable
from acervo.pronunciation.speak import as_said
from acervo.repository import graph, image_settings, jobs, pronunciation_settings
from acervo.work.runner import Runner
from provider_rows import GOOGLE, VERTEX_IMAGE

DEVICE = "device000000001"
FIRST, SECOND = "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-tts"


def wav(words: str) -> bytes:
    frames = bytearray()
    for index in range(2_400 * max(len(words), 1)):
        frames += struct.pack("<h", int(12_000 * math.sin(2 * math.pi * 220 * index / 24_000)))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(24_000)
        out.writeframes(bytes(frames))
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def a_voice(server, monkeypatch, tmp_path):
    """Cloud TTS is credentialed and answers. `speech.fail[model]` makes one model refuse."""
    server.add_provider(GOOGLE)
    calls: list[dict] = []

    def speech(row, model, words, **kwargs):
        calls.append({"provider": row.id, "model": model, "words": words, **kwargs})
        if model in speech.fail:
            raise speech.fail[model]
        return wav(words), "audio/wav"

    speech.calls, speech.fail = calls, {}
    monkeypatch.setattr("acervo.models.google_tts.speech", speech)
    server.speech = speech
    return speech


@pytest.fixture
def models(server, monkeypatch) -> Models:
    stub = Models()
    server.add_provider(VERTEX_IMAGE)
    monkeypatch.setattr("acervo.models.call.completion", lambda **kw: stub.completion(**kw))
    monkeypatch.setattr("acervo.models.call.image_generation", lambda **kw: stub.image_generation(**kw))
    # This file is about the voice. Drawing from earlier pictures adds a text call to label them,
    # which would take a reply queued for narration, and is pinned in `test_story_jobs.py`.
    image_settings.save(server.owner, story_continuity="off")
    return stub


@pytest.fixture
def runner(server) -> Runner:
    return Runner(server.settings)


def narrate_reply(text: str, direction: str = "Hushed and slow.") -> dict:
    """What the text model returns for a part: one passage per sentence, verbatim."""
    sentences = [one.strip() + "." for one in text.split(".") if one.strip()]
    return {"segments": [{"text": one, "direction": f"{direction} {index}"} for index, one in enumerate(sentences)]}


def switch(server, **changes) -> None:
    pronunciation_settings.save(server.owner, **changes)


def written(server, models, runner, parts: int = 4) -> dict:
    """A story that has been written, translated, briefed and drawn — with nothing read aloud yet."""
    switch(server, pregenerate={"stories": False})
    story = a_story(server, 2)
    models.texts = [story_reply(parts), translation_reply(parts), brief_reply(parts)]
    runner.run_until_idle()
    switch(server, pregenerate={"stories": True})
    return story


def read(server, story, part, *, expect: int = 200):
    answer = server.post(f"/stories/{story['id']}/parts/{part['id']}/audio", {"deviceId": DEVICE})
    assert answer.status_code == expect, answer.text
    return answer.json()["data"] if expect == 200 else answer.json()["error"]


def parts_of(server, story) -> list[dict]:
    return graph.story_parts(server.owner, story["id"])


# ── one part, on demand ─────────────────────────────────────────────────────


def test_a_clear_voice_reads_the_part_in_one_go_with_no_passages_and_no_text_call(server, models, runner):
    story = written(server, models, runner, parts=4)
    switch(server, delivery={"stories": "plain"})
    part = parts_of(server, story)[0]

    row = read(server, story, part)

    assert len(server.speech.calls) == 1, "one call for the whole part"
    assert server.speech.calls[0]["words"] == as_said(part["text"]), "the part's own text, as a voice is sent it"
    assert not server.speech.calls[0].get("style"), "a clear voice is not sent a direction"
    assert models.texts == [] and len(models.prompts) == 3, "and nobody was asked where to cut it"
    assert len(row["audioSegments"]) == 1, "the whole part is one passage, so there is nothing to tap"
    only = row["audioSegments"][0]
    assert only["text"] == part["text"] and only["direction"] == ""
    assert only["audioRef"].startswith(f"stories/{story['id']}/{part['id']}-")
    assert only["audioMime"] == "audio/ogg" and only["durationSeconds"] > 0
    assert (row["audioProviderId"], row["audioModelId"]) == ("google-cloud", "Wavenet")
    assert Path(server.settings.media_path, only["audioRef"]).read_bytes()[:4] == b"OggS"


def test_a_directed_voice_reads_a_passage_at_a_time_and_says_where_each_is(server, models, runner):
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]

    row = read(server, story, part)

    passages = row["audioSegments"]
    assert [one["text"] for one in passages] == ["Marcos vio algo asombroso. ", "Numero 0."]
    assert "".join(one["text"] for one in passages) == part["text"], "what is read is exactly what is written"
    assert [call["words"] for call in server.speech.calls] == ["Marcos vio algo asombroso", "Numero 0"]
    assert [one["direction"] for one in passages] == ["Hushed and slow. 0", "Hushed and slow. 1"]
    for call, passage in zip(server.speech.calls, passages):
        assert passage["direction"] in call["style"], "the direction reached the voice"
        assert "storyteller" in call["style"], "framed as a narrator, not as a person in the moment"
    # **A file each, and no times at all.** A joined file has to be seeked into, and a browser seeks
    # a compressed stream to a page boundary, so a passage began after its first words or after the
    # end of the one before. A file that begins at the passage cannot be wrong.
    assert len({one["audioRef"] for one in passages}) == 2, "one recording each"
    for one in passages:
        assert one["durationSeconds"] > 0
        assert Path(server.settings.media_path, one["audioRef"]).read_bytes()[:4] == b"OggS"
    assert row["audioProviderId"] == "google-cloud" and row["audioModelId"] == FIRST


def test_only_a_voice_that_can_take_a_direction_reads_a_directed_story(server, models, runner):
    """The passages exist to carry a direction. A pair that cannot take one would turn four calls a
    part into four times the cost of one for nothing, which is what emptied a real allowance."""
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]

    row = read(server, story, part)

    assert row["audioModelId"] in (FIRST, SECOND), "one of the two that declare `instruction`"
    assert "Wavenet" not in {call["model"] for call in server.speech.calls}, "the plain voice was never asked"
    assert all(one["direction"] for one in row["audioSegments"])


def test_a_part_no_directed_voice_can_read_is_read_whole_and_plainly(server, models, runner):
    """The reason it is one call and not four: a part nobody can read expressively is going to be
    read plainly, so it is read plainly *once*, offers no passages to tap, and no model is asked
    where to cut it."""
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    server.put("/models/selection", {"chains": {"audioExpressive": [{"provider": "google-cloud", "model": "Standard"}]}})
    before = len(models.prompts)

    row = read(server, story, part)

    assert row["audioModelId"] == "Wavenet", "the clear order read it"
    assert len(row["audioSegments"]) == 1, "one passage, so there is nothing to tap"
    assert [call["words"] for call in server.speech.calls] == [as_said(part["text"])], "the whole part, in one call"
    assert len(models.prompts) == before, "no model was asked where to cut it"


def test_a_part_whose_directed_voices_run_out_is_read_on_by_the_clear_voice(server, models, runner):
    """Out of reach at the moment of asking rather than by configuration: the passages were already
    cut, so each is read plainly in turn, and none claims a direction it was not given."""
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    for model in (FIRST, SECOND):
        server.speech.fail[model] = ProviderUnavailable("unavailable", "down", provider_id="google-cloud", model=model)
    models.texts = [narrate_reply(part["text"])]

    row = read(server, story, part)

    assert row["audioModelId"] == "Wavenet", "the clear voice read it"
    assert "".join(one["text"] for one in row["audioSegments"]) == part["text"]
    assert not any(one["direction"] for one in row["audioSegments"])


def test_a_clear_voice_is_never_asked_where_to_cut_a_part(server, models, runner):
    """The text call exists to place the directions. With no direction to place it is a call spent
    on nothing, so it is not made — for the chosen clear voice, or for a directed one out of reach."""
    story = written(server, models, runner, parts=4)
    switch(server, delivery={"stories": "plain"})
    before = len(models.prompts)

    read(server, story, parts_of(server, story)[0])

    assert len(models.prompts) == before, "no model was asked where to cut it"


def test_a_part_that_is_not_in_the_story_is_not_found(server, models, runner):
    story = written(server, models, runner, parts=4)

    error = read(server, story, {"id": "notapart0000001"}, expect=404)

    assert error["code"] == "not_found"


# ── one voice for the whole story ───────────────────────────────────────────


def test_the_pair_that_answered_first_reads_every_later_passage_and_part(server, models, runner):
    story = written(server, models, runner, parts=4)
    first, second, *_ = parts_of(server, story)
    models.texts = [narrate_reply(first["text"]), narrate_reply(second["text"])]
    # The first pair in the order is down for the first passage, so the second answers it…
    server.speech.fail[FIRST] = ProviderUnavailable("unavailable", "down", provider_id="google-cloud", model=FIRST)

    read(server, story, first)
    server.speech.fail.clear()  # …and is healthy again by the time the next part is read.
    server.speech.calls.clear()
    row = read(server, story, second)

    assert {call["model"] for call in server.speech.calls} == {SECOND}, "the story keeps its speaker"
    assert row["audioModelId"] == SECOND
    held = parts_of(server, story)
    assert held[0]["audioVoice"] == held[1]["audioVoice"] != ""
    assert {call["voice"] for call in server.speech.calls} == {held[0]["audioVoice"]}


def test_a_pinned_voice_that_runs_out_is_stepped_over_so_the_story_still_finishes(server, models, runner):
    """The pin is a preference, not a cage. Insisting on it cost a real story three silent parts: the
    pinned pair was a free row whose daily allowance had gone, and a chain of one has no way out."""
    story = written(server, models, runner, parts=4)
    first, second, *_ = parts_of(server, story)
    models.texts = [narrate_reply(first["text"]), narrate_reply(second["text"])]
    read(server, story, first)
    pinned = parts_of(server, story)[0]["audioModelId"]
    server.speech.calls.clear()
    server.speech.fail[pinned] = ProviderUnavailable(
        "rate_limited", "no allowance left today", provider_id="google-cloud", model=pinned)

    row = read(server, story, second)

    assert row["audioSegments"], "the part was recorded rather than left silent"
    assert row["audioModelId"] != pinned, "by the next voice in the order"
    assert len({one["model"] for one in server.speech.calls if one["model"] != pinned}) == 1, \
        "and that one voice read the whole part, so a paragraph is never read by two"


def test_a_pinned_voice_is_not_stepped_over_for_a_mistake_in_the_deployment(server, models, runner):
    """A rejected credential is something to fix, not a condition to wait out or route around —
    `models/` states it for a chain and it holds here: spending another allowance hides it."""
    story = written(server, models, runner, parts=4)
    first, second, *_ = parts_of(server, story)
    models.texts = [narrate_reply(first["text"]), narrate_reply(second["text"])]
    read(server, story, first)
    pinned = parts_of(server, story)[0]["audioModelId"]
    server.speech.calls.clear()
    server.speech.fail[pinned] = ProviderUnavailable(
        "authentication", "that key was rejected", provider_id="google-cloud", model=pinned)

    error = read(server, story, second, expect=503)

    assert error["code"] == "llm_authentication"
    assert {call["model"] for call in server.speech.calls} == {pinned}, "nothing else was asked"


def test_a_pair_that_can_no_longer_be_asked_for_does_not_hold_the_story_to_it(server, models, runner):
    story = written(server, models, runner, parts=4)
    first, second, *_ = parts_of(server, story)
    models.texts = [narrate_reply(first["text"]), narrate_reply(second["text"])]
    read(server, story, first)
    # The recorded pair is one this server no longer offers: rewrite what the first part says.
    stale = graph.owned_records(server.owner, "storyParts", [first["id"]])[first["id"]]
    graph.merge_graph(server.owner, DEVICE, {"storyParts": [{**stale, "audioModelId": "gone-model"}]}, enqueue=None)

    row = read(server, story, second)

    assert row["audioSegments"], "it was recorded with whatever answers first"


# ── when the models let it down ─────────────────────────────────────────────


def test_a_part_the_text_models_cannot_cut_is_read_whole_rather_than_left_silent(server, models, runner):
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [{"nonsense": True}] * 6

    row = read(server, story, part)

    assert [call["words"] for call in server.speech.calls] == [as_said(part["text"])]
    assert not server.speech.calls[0].get("style"), "there was no direction to send"
    assert len(row["audioSegments"]) == 1 and row["audioSegments"][0]["audioRef"]


def test_a_rate_limited_text_model_is_a_wait_not_a_fallback(server, models, runner, monkeypatch):
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]

    def limited(**kwargs):
        raise litellm.RateLimitError(message="no allowance", llm_provider="p", model="m")

    monkeypatch.setattr("acervo.models.call.completion", limited)

    error = read(server, story, part, expect=503)

    assert error["code"] == "llm_rate_limited"
    assert server.speech.calls == [], "the voice is not spent on a part nobody has cut yet"


def test_a_passage_already_paid_for_is_not_recorded_again(server, models, runner):
    """A part is written only once all its passages exist, so a part that ran out of allowance
    halfway used to buy its first passages twice. On ten calls a day that is the whole story."""
    story = written(server, models, runner, parts=4)
    first, second, *_ = parts_of(server, story)
    models.texts = [narrate_reply(first["text"]), narrate_reply(first["text"]), narrate_reply(second["text"])]
    read(server, story, first)
    spent = len(server.speech.calls)
    assert spent >= 2, "the passages were recorded the first time"

    # The same part again — "Record again" is not a thing here, but the job re-derives what is
    # missing and a retry must not re-spend. Ask for the part whose passages are already in hand.
    server.speech.calls.clear()
    held = graph.owned_records(server.owner, "storyParts", [first["id"]])[first["id"]]
    graph.merge_graph(server.owner, DEVICE, {"storyParts": [{
        **held, "audioProviderId": "", "audioModelId": "", "audioVoice": "", "audioSegments": [],
    }]}, enqueue=None)
    row = read(server, story, first)

    assert server.speech.calls == [], "every passage came from the take cache"
    assert row["audioSegments"], "and the part was written all the same"


# ── a passage that says more than it was given ──────────────────────────────
#
# The ear is the conftest's stub: it answers each hearing with the next transcript in `ear.saying`,
# and with silence once they run out. Each part is «Marcos vio algo asombroso. » and «Numero 0.».

INVENTED = "Marcos vio algo asombroso, y luego se fue a su casa sin decir nada."
SAID_ITS_DIRECTION = "Numero cero, susurrando y despacio, con un toque de misterio."


def said_more(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if "result=said-more" in r.getMessage()]


def test_a_passage_heard_saying_more_is_recorded_once_more_by_the_same_voice(server, models, runner, ear, caplog):
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]
    ear.saying = [INVENTED, "Marcos vio algo asombroso.", "Numero 0."]

    with caplog.at_level(logging.INFO, logger="acervo.models.calls"):
        row = read(server, story, part)

    calls = server.speech.calls
    assert [call["words"] for call in calls] == ["Marcos vio algo asombroso", "Marcos vio algo asombroso", "Numero 0"]
    assert calls[1]["model"] == calls[0]["model"] and calls[1]["style"] == calls[0]["style"], "asked exactly as before"
    assert [one["text"] for one in row["audioSegments"]] == ["Marcos vio algo asombroso. ", "Numero 0."]
    [line] = said_more(caplog)
    assert "remedy=retook" in line and "passage=0" in line and "added=" in line and "casa" in line


def test_a_passage_that_says_more_twice_is_joined_to_the_next_and_heard_once(server, models, runner, ear, caplog):
    """What a fragment the voice cannot leave unfinished needs. One passage and one file where there
    were two, so playing the part says the sentence once and tapping it plays all of it."""
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]
    ear.saying = [INVENTED, INVENTED, part["text"]]

    with caplog.at_level(logging.INFO, logger="acervo.models.calls"):
        row = read(server, story, part)

    assert [call["words"] for call in server.speech.calls] == [
        "Marcos vio algo asombroso", "Marcos vio algo asombroso", as_said(part["text"])], "the second passage is never recorded alone"
    [joined] = row["audioSegments"]
    assert joined["text"] == part["text"], "the text is still exactly what is written, once"
    assert joined["direction"] == "Hushed and slow. 0", "in the first passage's direction"
    assert [line.split("remedy=")[1].split()[0] for line in said_more(caplog)] == ["retook-again", "joined"]


def test_the_last_passage_is_joined_to_the_one_before_it(server, models, runner, ear, caplog):
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]
    ear.saying = ["Marcos vio algo asombroso.", SAID_ITS_DIRECTION, SAID_ITS_DIRECTION, part["text"]]

    with caplog.at_level(logging.INFO, logger="acervo.models.calls"):
        row = read(server, story, part)

    [joined] = row["audioSegments"]
    assert joined["text"] == part["text"] and joined["direction"] == "Hushed and slow. 0"
    assert server.speech.calls[-1]["words"] == as_said(part["text"])
    assert "remedy=joined" in said_more(caplog)[-1]


def test_a_passage_that_says_more_whatever_is_done_is_kept_and_says_so(server, models, runner, ear, caplog):
    """A word too many is better than a part with no voice: the check never stops a story."""
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]
    ear.saying = [INVENTED, INVENTED, INVENTED]

    with caplog.at_level(logging.INFO, logger="acervo.models.calls"):
        row = read(server, story, part)

    assert len(row["audioSegments"]) == 1 and row["audioSegments"][0]["audioRef"]
    assert "remedy=kept" in said_more(caplog)[-1]


def test_a_bad_passage_in_the_take_store_is_heard_and_replaced_when_the_part_is_read_again(server, models, runner, ear):
    """How the passage already in the owner's store is put right: read the part again. The passage
    paid for is found, listened to like a new one, and only it is bought again."""
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]
    read(server, story, part)
    server.speech.calls.clear()

    models.texts = [narrate_reply(part["text"])]
    ear.saying = [INVENTED, "Marcos vio algo asombroso.", "Numero 0."]
    read(server, story, part)

    assert [call["words"] for call in server.speech.calls] == ["Marcos vio algo asombroso"]


def test_a_passage_nobody_could_listen_to_is_kept_and_the_line_says_why(server, models, runner, ear, caplog):
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]
    ear.failure = RuntimeError("Invalid data found when processing input")

    with caplog.at_level(logging.INFO, logger="acervo.models.calls"):
        row = read(server, story, part)

    assert len(row["audioSegments"]) == 2 and len(server.speech.calls) == 2, "nothing was recorded twice"
    assert any("result=unchecked" in r.getMessage() and "Invalid data" in r.getMessage() for r in caplog.records)


def test_a_clear_voice_is_not_listened_to(server, models, runner, ear):
    """It is sent no direction, so it has nothing of its own to add."""
    story = written(server, models, runner, parts=4)
    switch(server, delivery={"stories": "plain"})
    part = parts_of(server, story)[0]

    read(server, story, part)

    assert ear.calls == []


# ── the job ─────────────────────────────────────────────────────────────────


def _step(server, name: str) -> dict:
    job = [one for one in jobs.recent(server.owner) if one["kind"] == "story"][0]
    return next(step for step in job["steps"] if step["name"] == name)


def test_the_job_reads_every_part_in_one_voice_and_reports_how_far_it_has_got(server, models, runner):
    story = a_story(server, 2)
    models.texts = [story_reply(4), translation_reply(4), brief_reply(4)]
    models.texts += [narrate_reply(f"Marcos vio algo asombroso. Numero {index}.") for index in range(4)]

    runner.run_until_idle()

    held = parts_of(server, story)
    assert all(part["audioSegments"] for part in held)
    assert len({(part["audioProviderId"], part["audioModelId"], part["audioVoice"]) for part in held}) == 1
    step = _step(server, "story.audio")
    assert step["state"] == "done" and (step["done"], step["total"]) == (4, 4)


def test_a_story_is_not_recorded_when_the_switch_is_off(server, models, runner):
    switch(server, pregenerate={"stories": False})
    story = a_story(server, 2)
    models.texts = [story_reply(4), translation_reply(4), brief_reply(4)]

    runner.run_until_idle()

    assert server.speech.calls == []
    assert _step(server, "story.audio")["state"] == "skipped"
    assert not any(part["audioSegments"] for part in parts_of(server, story))


def test_trying_again_after_a_failed_recording_records_the_rest_and_writes_no_second_story(
        server, models, runner, monkeypatch):
    """The way a story most often fails is its last step. Try again queues every step again, and the
    first three must find their work already done — otherwise the retry writes the story a second
    time, beside the first, before it ever reaches the recording."""
    story = a_story(server, 2)
    models.texts = [story_reply(4), translation_reply(4), brief_reply(4)]
    models.texts += [narrate_reply(f"Marcos vio algo asombroso. Numero {index}.") for index in range(4)]
    # The second part's recording fails outright: a voice that refuses it, and no other in the chain.
    original = server.speech
    calls = {"count": 0}

    def flaky(row, model, words, **kwargs):
        calls["count"] += 1
        if "Numero 2" in words:
            raise ProviderUnavailable("authentication", "rejected", provider_id="google-cloud", model=model)
        return original(row, model, words, **kwargs)

    monkeypatch.setattr("acervo.models.google_tts.speech", flaky)
    runner.run_until_idle()
    assert [bool(part["audioSegments"]) for part in parts_of(server, story)] == [True, True, False, False]
    ids_before = [part["id"] for part in parts_of(server, story)]

    monkeypatch.setattr("acervo.models.google_tts.speech", original)
    models.texts = [narrate_reply(f"Marcos vio algo asombroso. Numero {index}.") for index in (2, 3)]
    answer = server.post("/jobs", {"kind": "story", "subject": {"kind": "story", "id": story["id"]}})
    assert answer.status_code in (200, 202), answer.text
    runner.run_until_idle()

    held = parts_of(server, story)
    assert [part["id"] for part in held] == ids_before, "no second set of parts"
    assert all(part["audioSegments"] for part in held)
    assert len(models.prompts) == 3 + 3 + 2, "the writer, translator and briefer were not asked again"


# ── deleting ────────────────────────────────────────────────────────────────


def test_deleting_a_story_removes_its_recordings_with_its_pictures(server, models, runner):
    story = written(server, models, runner, parts=4)
    part = parts_of(server, story)[0]
    models.texts = [narrate_reply(part["text"])]
    row = read(server, story, part)
    recordings = [Path(server.settings.media_path, one["audioRef"]) for one in row["audioSegments"]]
    assert recordings and all(one.exists() for one in recordings)

    answer = server.delete(f"/stories/{story['id']}", headers={"x-acervo-device": DEVICE})

    assert answer.status_code == 200, answer.text
    assert not any(one.exists() for one in recordings), "every passage's file went with the rows"
