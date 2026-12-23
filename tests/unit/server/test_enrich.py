"""A saved word is enriched by the server, with no client involved (`docs/architecture/jobs.md`).

A word goes in through `POST /graph` — the route every writer uses — and the runner is driven by
hand. What is stubbed is the corpus at its HTTP boundary and the providers, exactly as in the route
tests; the services, the runner and the graph are real.
"""

from __future__ import annotations

import time

import litellm
import pytest

from acervo.images.ids import image_prompt_id
from acervo.pronunciation.ids import pronunciation_id
from acervo.repository import jobs
from acervo.repository.session import transaction
from acervo.work.runner import Runner

from graph_records import example, lexeme, sense, vocabulary
from test_clips import SPEECH_URL, STATUS, CorpusStub, recorded
from test_pronunciations import wav
from provider_rows import GOOGLE, VERTEX_IMAGE


@pytest.fixture
def corpus(server, monkeypatch) -> CorpusStub:
    from acervo.clips import corpus as corpus_module

    stub = CorpusStub()
    monkeypatch.setattr(corpus_module.httpx, "get", stub)
    monkeypatch.setattr(server.settings, "speech_url", SPEECH_URL)
    return stub


@pytest.fixture
def voice(server, monkeypatch):
    server.add_provider(GOOGLE)
    said: list[str] = []

    def speech(row, model, words, **kwargs):
        said.append(words)
        return wav(words), "audio/wav"

    monkeypatch.setattr("acervo.models.google_tts.speech", speech)
    return said


@pytest.fixture(autouse=True)
def providers(server, monkeypatch):
    server.add_provider(VERTEX_IMAGE)


@pytest.fixture
def runner(server) -> Runner:
    return Runner(server.settings)


@pytest.fixture
def everything(server, corpus, voice):
    """Every switch on, including recording in advance, which is off until chosen."""
    answer = server.put(
        "/pronunciations/settings",
        {"pregenerate": {"headword": True, "definitions": True, "examples": True}},
    )
    assert answer.status_code == 200, answer.json()
    return corpus, voice


def save(server):
    entry = lexeme(headword="picar", lemma="picar")
    itch = sense(entry["id"], definition="Causar picor.", order=0)
    chop = sense(entry["id"], definition="Cortar en trozos.", order=1)
    sentence = example(itch["id"], text="Me pica la espalda.", textLang="es")
    answer = server.push({
        "vocabularies": [vocabulary()], "lexemes": [entry], "senses": [itch, chop],
        "examples": [sentence],
    })
    assert answer.status_code == 200, answer.json()
    return entry, itch, chop, sentence, answer.json()["data"]


def answers(server, itch, chop):
    segment = recorded()["results"][0]["segment_id"]
    server.model.selection = {"senses": [
        {"senseId": itch["id"], "segmentId": segment,
         "translation": "My back itches.", "matchedTranslationForm": "itches"},
        {"senseId": chop["id"], "segmentId": None},
    ]}
    server.model.brief = {"senses": [
        {"senseId": one["id"], "styleId": "oil-painting", "anchorExampleId": None,
         "situation": "a kitchen", "subject": "an onion", "brief": f"A picture for {one['id']}"}
        for one in (itch, chop)
    ]}


def held(server, key):
    return [row for row in server.pull().json()["data"]["changes"][key] if not row["deleted"]]


# ── a save starts it ────────────────────────────────────────────────────────


def test_a_save_queues_one_enrich_in_the_same_write(server):
    entry, *_, written = save(server)
    open_jobs = jobs.open_jobs(server.owner)
    assert [(job["kind"], job["subject"], job["trigger"]) for job in open_jobs] == [
        ("enrich", {"kind": "lexeme", "id": entry["id"]}, "save")
    ]
    assert written["enrich"] == {entry["id"]: open_jobs[0]["id"]}


def test_a_refused_save_leaves_no_job(server):
    entry = lexeme()
    broken = sense(entry["id"], definition="")  # refused by validation
    answer = server.push({"vocabularies": [vocabulary()], "lexemes": [entry], "senses": [broken]})
    assert answer.status_code == 400
    assert jobs.open_jobs(server.owner) == []


def test_editing_a_word_queues_nothing(server, runner, corpus):
    entry, itch, chop, _, _ = save(server)
    runner.run_until_idle()
    stored = next(row for row in held(server, "lexemes") if row["id"] == entry["id"])
    renamed = next(row for row in held(server, "senses") if row["id"] == itch["id"])
    answer = server.push({
        "lexemes": [{**stored, "shortGloss": "to sting"}],
        "senses": [{**renamed, "definition": "Producir picor."}],
    })
    assert answer.status_code == 200, answer.json()
    assert jobs.open_jobs(server.owner) == []


def test_a_new_sense_on_a_held_word_queues_it_again(server, runner, corpus):
    entry, *_ = save(server)
    runner.run_until_idle()
    answer = server.push({"senses": [sense(entry["id"], definition="Morder un pez.", order=2)]})
    assert answer.status_code == 200, answer.json()
    assert [job["subject"]["id"] for job in jobs.open_jobs(server.owner)] == [entry["id"]]


def add(server, entry, definition="Morder un pez el anzuelo.", order=2, **fields):
    """The owner adds a meaning to a word they have."""
    bite = sense(entry["id"], definition=definition, order=order, **fields)
    answer = server.push({"senses": [bite]})
    assert answer.status_code == 200, answer.json()
    return bite, answer.json()["data"]["enrich"].get(entry["id"])


def pictured(*senses):
    return {"senses": [
        {"senseId": one["id"], "styleId": "oil-painting", "anchorExampleId": None,
         "situation": "a river", "subject": "a fish", "brief": f"A picture for {one['id']}"}
        for one in senses]}


def clipped(server, *senses):
    """The model finds a passage for each of these, a different one apiece."""
    server.model.selection = {"senses": [
        {"senseId": one["id"], "segmentId": result["segment_id"], "translation": "It bites.",
         "matchedTranslationForm": "bites"}
        for one, result in zip(senses, recorded()["results"])]}


def by_sense(server, key="imagePrompts"):
    return {row["senseId"]: row for row in held(server, key)}


def test_the_job_names_the_meanings_the_save_created(server, runner, corpus):
    entry, itch, chop, _, written = save(server)
    first = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert first["input"] == {"senses": [itch["id"], chop["id"]], "headword": True}
    answers(server, itch, chop)
    runner.run_until_idle()
    bite, job = add(server, entry)
    assert jobs.get(server.owner, job)["input"] == {"senses": [bite["id"]], "headword": False}


def test_two_saves_before_it_starts_are_one_job_for_both(server, corpus):
    entry, itch, chop, _, written = save(server)
    bite, job = add(server, entry)
    assert job == written["enrich"][entry["id"]]
    assert jobs.get(server.owner, job)["input"] == {
        "senses": [itch["id"], chop["id"], bite["id"]], "headword": True}


def test_undoing_the_removal_of_a_meaning_queues_nothing(server, runner, corpus):
    """It was filled in once, or left as it was on purpose, when it was created."""
    entry, itch, *_ = save(server)
    runner.run_until_idle()
    for deleted in (True, False):
        stored = next(row for row in server.pull().json()["data"]["changes"]["senses"] if row["id"] == itch["id"])
        assert server.push({"senses": [{**stored, "deleted": deleted}]}).status_code == 200
    assert jobs.open_jobs(server.owner) == []


# ── a meaning is filled in once ─────────────────────────────────────────────


def test_a_removed_picture_and_clip_stay_removed_when_a_meaning_is_added(server, runner, everything):
    entry, itch, chop, *_ = save(server)
    answers(server, itch, chop)
    runner.run_until_idle()
    assert server.delete(f"/images/prompts/{image_prompt_id(itch['id'])}").status_code == 200
    clip = next(row for row in held(server, "examples") if row["origin"] == "subtitle")
    assert server.push({"examples": [{**clip, "deleted": True}]}).status_code == 200
    drawn = len(server.painter.calls)

    bite, job = add(server, entry)
    server.model.brief = pictured(itch, chop, bite)
    clipped(server, itch, chop, bite)
    runner.run_until_idle()

    assert jobs.get(server.owner, job)["state"] == "done"
    pictures = by_sense(server)
    assert pictures[itch["id"]]["imageRef"] is None and pictures[itch["id"]]["prompt"], "gone, its brief kept"
    assert pictures[bite["id"]]["imageRef"], "the added meaning gets its picture"
    assert len(server.painter.calls) == drawn + 1
    clips = [row["senseId"] for row in held(server, "examples") if row["origin"] == "subtitle"]
    assert clips == [bite["id"]], "and its clip, and no other meaning is given one"


def test_a_picture_removed_while_the_job_rests_is_not_drawn_when_it_goes_on(server, runner, everything):
    entry, itch, chop, _, written = save(server)
    answers(server, itch, chop)
    server.painter.error = litellm.RateLimitError(message="quota", llm_provider="openai", model="gpt-image-1")
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert job["state"] == "queued", "resting, both briefs written"
    assert server.delete(f"/images/prompts/{image_prompt_id(itch['id'])}").status_code == 200

    server.painter.error = None
    later = Runner(server.settings, clock=lambda: time.time() + 7200)
    later.run_until_idle()
    assert jobs.get(server.owner, job["id"])["state"] == "done"
    pictures = by_sense(server)
    assert pictures[itch["id"]]["imageRef"] is None and pictures[chop["id"]]["imageRef"]


def test_an_own_picture_removed_before_try_again_stays_removed(server, runner, everything):
    from conftest import PNG

    corpus, _ = everything
    entry, itch, chop, _, written = save(server)
    answers(server, itch, chop)
    corpus.status = (500, {"detail": "down"})
    assert server.send(f"/images/senses/{itch['id']}/picture", PNG).status_code == 200
    runner.run_until_idle()
    assert jobs.get(server.owner, written["enrich"][entry["id"]])["state"] == "failed"
    assert server.delete(f"/images/prompts/{image_prompt_id(itch['id'])}").status_code == 200

    again = server.post("/jobs", {"kind": "enrich", "subject": {"kind": "lexeme", "id": entry["id"]}})
    assert again.status_code == 202, again.json()
    corpus.status = STATUS
    runner.run_until_idle()
    assert itch["id"] not in by_sense(server)
    assert [row["origin"] for row in held(server, "examples")].count("subtitle") == 1, "what failed was done"


# ── an import asks for nothing ──────────────────────────────────────────────


def imported(server):
    """A word as a bundle import writes it: a brief on its first sense, nothing on its second."""
    from bundle_plans import brief, sense_draft, word

    assert server.push({"vocabularies": [vocabulary()]}).status_code == 200
    picar = word("picar", [sense_draft(0, "Causar picor.", images=[brief()]), sense_draft(1, "Cortar en trozos.")])
    answer = server.import_bundle({"words": [picar]})
    assert answer.status_code == 200, answer.json()
    senses = sorted((row for row in held(server, "senses") if row["lexemeId"] == picar["draft"]["id"]),
                    key=lambda row: row["order"])
    return picar["draft"], senses


def test_an_import_queues_nothing(server, runner, everything):
    imported(server)
    assert jobs.open_jobs(server.owner) == []
    assert runner.run_until_idle() == 0


def test_an_imported_word_spends_nothing_when_a_meaning_is_added_except_on_that_meaning(
    server, runner, everything
):
    _, said = everything
    word, (itch, chop) = imported(server)
    before = by_sense(server)
    assert set(before) == {itch["id"]}, "only the brief the bundle carried"

    bite, job = add(server, word)
    # The writers see every sense of the word, so they answer for all three; only the owner's is kept.
    server.model.brief = pictured(itch, chop, bite)
    clipped(server, itch, chop, bite)
    runner.run_until_idle()

    assert jobs.get(server.owner, job)["state"] == "done"
    pictures = by_sense(server)
    assert set(pictures) == {itch["id"], bite["id"]}
    assert pictures[itch["id"]] == before[itch["id"]]
    assert pictures[bite["id"]]["imageRef"] and len(server.painter.calls) == 1
    assert [row["senseId"] for row in held(server, "examples") if row["origin"] == "subtitle"] == [bite["id"]]
    # Its definition alone: not the headword, which is the word's, and nobody asked for that.
    assert said == ["Morder un pez el anzuelo"]


def test_a_word_saved_as_a_tombstone_queues_nothing(server):
    entry = lexeme(deleted=True)
    answer = server.push({"vocabularies": [vocabulary()], "lexemes": [entry]})
    assert answer.status_code == 200, answer.json()
    assert jobs.open_jobs(server.owner) == []


# ── the steps ───────────────────────────────────────────────────────────────


def test_a_saved_word_gets_clips_pictures_and_recordings_with_no_client(
    server, runner, everything
):
    corpus, said = everything
    entry, itch, chop, sentence, written = save(server)
    answers(server, itch, chop)

    assert runner.run_until_idle() == 1
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert job["state"] == "done", job
    assert [(step["name"], step["state"]) for step in job["steps"]] == [
        ("clips", "done"), ("pictures", "done"), ("pronunciations", "done"),
    ]
    clip = next(row for row in held(server, "examples") if row["origin"] == "subtitle")
    assert job["steps"][0]["detail"] == {"found": 1, "clips": {itch["id"]: clip["id"]}}
    assert (job["steps"][1]["done"], job["steps"][1]["total"]) == (2, 2)

    assert [row["origin"] for row in held(server, "examples")].count("subtitle") == 1

    pictures = {row["senseId"]: row for row in held(server, "imagePrompts")}
    assert set(pictures) == {itch["id"], chop["id"]}
    assert all(row["imageRef"] for row in pictures.values())
    assert (server.media / pictures[itch["id"]]["imageRef"]).exists()

    # The headword, both definitions and the owner's example — never the clip, which is already
    # recorded speech.
    recorded_ids = {row["id"] for row in held(server, "pronunciations")}
    assert recorded_ids == {
        pronunciation_id("lexeme", entry["id"]),
        pronunciation_id("sense", itch["id"]),
        pronunciation_id("sense", chop["id"]),
        pronunciation_id("example", sentence["id"]),
    }
    assert "picar" in said


def test_the_steps_run_in_order_clips_pictures_recordings(
    server, runner, everything, monkeypatch
):
    entry, itch, chop, *_ = save(server)
    answers(server, itch, chop)
    order: list[str] = []
    from acervo.services import clips, images, pronunciations

    for module, name in ((clips, "find_clips"), (images, "brief_lexeme"),
                         (images, "render_prompt"), (pronunciations, "pronounce")):
        original = getattr(module, name)

        def traced(*args, _original=original, _name=name, **kwargs):
            order.append(_name)
            return _original(*args, **kwargs)

        monkeypatch.setattr(module, name, traced)
    runner.run_until_idle()
    first = {name: order.index(name) for name in dict.fromkeys(order)}
    assert first["find_clips"] < first["brief_lexeme"] < first["render_prompt"] < first["pronounce"]


def test_a_job_whose_meanings_have_everything_writes_nothing(server, runner, everything):
    entry, itch, chop, *_ = save(server)
    server.model.brief = pictured(itch, chop)
    clipped(server, itch, chop)
    runner.run_until_idle()
    cursor = server.pull().json()["data"]["cursor"]
    calls = len(server.model.calls), len(server.painter.calls)

    with transaction() as connection:
        again = jobs.enqueue_enrich(connection, server.owner, entry["id"],
                                    jobs.filling([itch["id"], chop["id"]], headword=True), trigger="manual")
    runner.run_until_idle()
    finished = jobs.get(server.owner, again["id"])
    assert finished["state"] == "done"
    assert all(step["state"] == "skipped" for step in finished["steps"]), finished["steps"]
    assert server.pull().json()["data"]["cursor"] == cursor
    assert (len(server.model.calls), len(server.painter.calls)) == calls


def test_a_failed_clip_search_still_leaves_the_word_its_pictures(server, runner, everything):
    corpus, _ = everything
    corpus.status = (500, {"detail": "down"})
    entry, itch, chop, _, written = save(server)
    answers(server, itch, chop)
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert job["state"] == "failed"
    assert job["steps"][0]["state"] == "failed"
    assert job["steps"][0]["error"] == "corpus_unavailable"
    assert job["steps"][1]["state"] == "done"
    assert all(row["imageRef"] for row in held(server, "imagePrompts"))
    # Try again finds it, for the meanings that job was for.
    corpus.status = STATUS
    again = jobs.enqueue(server.owner, "enrich", trigger="manual", subject_kind="lexeme", subject_id=entry["id"])
    assert again["input"] == job["input"]
    runner.run_until_idle()
    assert [row["origin"] for row in held(server, "examples")].count("subtitle") == 1


def test_a_busy_image_provider_rests_the_job_and_nothing_is_counted(server, runner, everything):
    entry, itch, chop, _, written = save(server)
    answers(server, itch, chop)
    server.painter.error = litellm.RateLimitError(
        message="quota", llm_provider="openai", model="gpt-image-1"
    )
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert job["state"] == "queued"
    assert job["steps"][0]["state"] == "done"
    assert job["steps"][1]["state"] == "waiting"
    assert job["steps"][1]["error"] == "llm_rate_limited"
    assert job["steps"][2]["state"] == "pending"
    assert all(row["attempts"] == 0 and not row["imageRef"] for row in held(server, "imagePrompts"))


def test_a_declined_picture_is_recorded_and_not_drawn_again_on_its_own(server, runner, everything):
    entry, itch, chop, _, written = save(server)
    answers(server, itch, chop)
    server.painter.data = None  # no image data: `call.image` reads this as a refusal
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert job["steps"][1]["state"] == "failed"
    assert job["steps"][1]["error"] == "image_refused"
    assert job["steps"][1]["detail"] == {"refused": 2}
    assert job["steps"][2]["state"] == "done", "a declined picture does not stop the recordings"
    drawn = len(server.painter.calls)

    jobs.enqueue(server.owner, "enrich", trigger="manual", subject_kind="lexeme",
                 subject_id=entry["id"])
    runner.run_until_idle()
    assert len(server.painter.calls) == drawn


def test_switches_that_are_off_skip_their_steps(server, runner, corpus):
    assert server.put("/clips/settings", {"searchEnabled": False}).status_code == 200
    assert server.put("/images/settings", {"drawEnabled": False}).status_code == 200
    corpus.calls.clear()  # the settings readout asks the corpus how it is; the job must not
    entry, itch, chop, _, written = save(server)
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert job["state"] == "done"
    assert [step["state"] for step in job["steps"]] == ["skipped", "skipped", "skipped"]
    assert server.model.calls == [] and server.painter.calls == [] and corpus.calls == []


def test_a_deployment_without_a_corpus_skips_the_clip_step(server, runner):
    entry, itch, chop, _, written = save(server)
    answers(server, itch, chop)
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert job["steps"][0]["state"] == "skipped"
    assert job["state"] == "done"


def test_a_word_deleted_before_its_job_ran_is_left_alone(server, runner, corpus):
    entry, *_ , written = save(server)
    stored = next(row for row in held(server, "lexemes") if row["id"] == entry["id"])
    assert server.push({"lexemes": [{**stored, "deleted": True}]}).status_code == 200
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert [step["state"] for step in job["steps"]] == ["skipped", "skipped", "skipped"]
    assert server.model.calls == []


def test_a_word_set_aside_before_its_job_ran_is_left_alone(server, runner, corpus):
    entry, *_ , written = save(server)
    stored = next(row for row in held(server, "lexemes") if row["id"] == entry["id"])
    assert server.push({"lexemes": [{**stored, "status": "aside"}]}).status_code == 200
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert [step["state"] for step in job["steps"]] == ["skipped", "skipped", "skipped"]
    assert server.model.calls == [] and corpus.calls == []


def test_a_brief_the_writer_refuses_is_recorded_on_the_sense_rather_than_failing(
    server, runner, corpus
):
    entry, itch, chop, _, written = save(server)
    server.model.selection = {"senses": []}
    server.model.brief = {"senses": [
        {"senseId": itch["id"], "refused": True, "refusalReason": "nothing to picture"},
        {"senseId": chop["id"], "styleId": "oil-painting", "anchorExampleId": None,
         "situation": "a kitchen", "subject": "an onion", "brief": "An onion."},
    ]}
    runner.run_until_idle()
    job = jobs.get(server.owner, written["enrich"][entry["id"]])
    assert job["steps"][1]["state"] == "done", job["steps"][1]
    pictures = {row["senseId"]: row for row in held(server, "imagePrompts")}
    assert (pictures[itch["id"]]["prompt"], pictures[itch["id"]]["failureReason"]) == ("", "nothing to picture")
    assert pictures[chop["id"]]["imageRef"]
    assert image_prompt_id(itch["id"]) == pictures[itch["id"]]["id"]
