"""A clip the owner found by searching, taken as a job (`docs/features/spoken-clips.md` §2.12).

A meaning has a clip or it does not, and either way the owner may put one there. Whatever goes
wrong, the clip that was there stays.
"""

from __future__ import annotations

import litellm
import pytest

from acervo.clips.ids import clip_example_id
from acervo.repository import jobs
from acervo.work.runner import Runner

from test_clips import CorpusStub, corpus, recorded, segments, stored_clips, word  # noqa: F401 - fixtures

ENGLISH = "And she's going to start itching, because it's odd, guys."


@pytest.fixture
def held(server, corpus):  # noqa: F811 - the fixture
    entry, itch, chop = word(server)
    for job in jobs.open_jobs(server.owner):
        jobs.request_cancel(server.owner, job["id"])
    server.model.passage = {"translation": ENGLISH, "matchedTranslationForm": "itching"}
    server.model.calls.clear()
    return entry, itch, chop


@pytest.fixture
def runner(server) -> Runner:
    return Runner(server.settings)


def ask(server, sense, segment, **extra):
    return server.post("/jobs", {
        "kind": "clip.take", "subject": {"kind": "sense", "id": sense["id"]},
        "input": {"segmentId": segment, "matchedForm": "picar", **extra},
    })


def take(server, runner, sense, segment, **extra):
    answer = ask(server, sense, segment, **extra)
    assert answer.status_code == 202, answer.json()
    runner.run_until_idle()
    return jobs.get(server.owner, answer.json()["data"]["id"])


def examples(server):
    return {row["id"]: row for row in server.pull().json()["data"]["changes"]["examples"]}


def test_a_meaning_with_no_clip_is_given_the_one_chosen(server, held, runner):
    _, itch, _ = held
    job = take(server, runner, itch, segments()[0])
    assert job["state"] == "done"
    [clip] = stored_clips(server)
    assert job["steps"][0]["detail"] == {"exampleId": clip["id"]}
    assert clip["id"] == clip_example_id(itch["id"], segments()[0])
    assert (clip["senseId"], clip["clipRef"]) == (itch["id"], segments()[0])
    # The corpus's sentence, and the form that was searched for.
    assert clip["text"] == recorded()["results"][0]["sentence"]
    assert (clip["matchedForm"], clip["videoChannel"]) == ("picar", "LUZU TV")
    assert (clip["translation"], clip["translationLang"], clip["matchedTranslationForm"]) == \
        (ENGLISH, "en", "itching")


def test_the_chosen_clip_takes_the_place_of_the_one_it_replaces(server, held, runner):
    _, itch, chop = held
    first, second, third = segments()
    take(server, runner, itch, first)
    take(server, runner, chop, third)
    old = clip_example_id(itch["id"], first)
    take(server, runner, itch, second, replaces=old)
    assert {(row["senseId"], row["clipRef"]) for row in stored_clips(server)} == \
        {(itch["id"], second), (chop["id"], third)}
    assert examples(server)[old]["deleted"] is True


def test_a_second_choice_made_before_the_first_arrives_leaves_one_clip(server, held, runner):
    """The dialog named no clip, or one already replaced: whichever is there now gives way."""
    _, itch, _ = held
    first, second, third = segments()
    take(server, runner, itch, first)
    take(server, runner, itch, second)
    take(server, runner, itch, third, replaces=clip_example_id(itch["id"], first))
    assert [row["clipRef"] for row in stored_clips(server)] == [third]


def test_putting_a_clip_back_costs_no_model_call(server, held, runner):
    _, itch, _ = held
    first, second, _ = segments()
    for segment in (first, second):
        take(server, runner, itch, segment)
    spent = len(server.model.calls)
    assert take(server, runner, itch, first)["state"] == "done"
    assert len(server.model.calls) == spent
    [clip] = stored_clips(server)
    assert (clip["clipRef"], clip["translation"]) == (first, ENGLISH)


def test_a_form_that_is_not_in_the_passage_is_not_stored(server, held, runner):
    _, itch, _ = held
    take(server, runner, itch, segments()[0], matchedForm="comezón")
    assert stored_clips(server)[0]["matchedForm"] is None


def test_a_translation_that_fails_leaves_the_clip_that_was_there(server, held, runner):
    _, itch, _ = held
    first, second, _ = segments()
    take(server, runner, itch, first)
    # The passage handed back instead of translated.
    server.model.passage = {"translation": recorded()["results"][1]["sentence"]}
    job = take(server, runner, itch, second)
    assert job["state"] == "failed" and job["steps"][0]["message"]
    assert [row["clipRef"] for row in stored_clips(server)] == [first]


def test_a_provider_that_refuses_the_key_fails_the_job_with_its_sentence(server, held, runner):
    _, itch, _ = held
    server.model.error = litellm.AuthenticationError(message="no", llm_provider="stub", model="m")
    job = take(server, runner, itch, segments()[0])
    assert job["state"] == "failed" and job["steps"][0]["message"]
    assert stored_clips(server) == []


def test_a_passage_the_corpus_let_go_says_so(server, held, runner):
    _, itch, _ = held
    job = take(server, runner, itch, "seg_gone")
    assert (job["steps"][0]["error"], job["steps"][0]["message"]) == \
        ("clip_gone", "That passage is no longer in the spoken-usage corpus, so nothing was added.")
    assert server.model.calls == []


def test_a_job_that_names_no_passage_is_refused(server, held, runner):
    _, itch, _ = held
    assert take(server, runner, itch, "")["steps"][0]["error"] == "invalid_input"


def test_somebody_elses_meaning_cannot_be_given_a_clip(server, other, held):
    _, itch, _ = held
    assert ask(other, itch, segments()[0]).status_code == 404
