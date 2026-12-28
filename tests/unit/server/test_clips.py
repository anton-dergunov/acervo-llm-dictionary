"""Turning a saved word into clip examples, against a fake corpus and a stubbed provider.

The corpus is faked at the HTTP boundary and fed the same recorded response
`tests/unit/clips/fixtures/search-es-picar.json` holds, so the real client runs for real — what is
stubbed is the network and the provider, and only those.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from acervo.clips.ids import clip_example_id
from acervo.errors import ApiError
from acervo.services import clips
from acervo.services.clips import find_clips

from graph_records import attestation, example, lexeme, sense, vocabulary

DEVICE = "device000000001"
FIXTURE = Path(__file__).resolve().parents[1] / "clips" / "fixtures" / "search-es-picar.json"
SPEECH_URL = "http://speech-retrieval:8000/api/v1"

STATUS = {
    "ready": True, "built_at": "2026-09-11T16:32:14.295846+00:00",
    "indexed_languages": ["es"], "videos": 251, "segments": 60704,
}


def recorded() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class CorpusStub:
    """The retrieval service, answering over a real `httpx` call path.

    `search` and `status` are set per test; either may be an exception to raise or a
    `(status_code, payload)` pair, which is how a 400, a 503 and a dropped connection are told apart
    without any of them being special-cased in the code under test.
    """

    def __init__(self) -> None:
        self.status: object = STATUS
        self.search: object = recorded()
        # One passage by its id, as `GET /clips/{id}` answers. By default, the recorded one asked for.
        self.clip: object = None
        # A stored clip by its place in the video, as `GET /clips` answers.
        self.place: object = (404, {"error": {"code": "clip_not_found", "message": "not there"}})
        self.calls: list[httpx.URL] = []

    def __call__(self, url, *, params=None, timeout=None, **kwargs):
        request = httpx.Request("GET", url, params=params)
        self.calls.append(request.url)
        path = request.url.path
        if path.endswith("/clips"):
            answer = self.place
        elif "/clips/" in path:
            answer = self.clip or self._passage(path.rsplit("/", 1)[1])
        else:
            answer = self.status if path.endswith("/status") else self.search
        if isinstance(answer, BaseException):
            raise answer
        status, payload = answer if isinstance(answer, tuple) else (200, answer)
        return httpx.Response(status, json=payload, request=request)

    @staticmethod
    def _passage(segment_id: str) -> object:
        for row in recorded()["results"]:
            if row["segment_id"] == segment_id:
                return {**{key: value for key, value in row.items() if key not in ("sentence", "match")},
                        "source_text": row["sentence"]}
        return 404, {"error": {"code": "not_found", "message": "no such clip"}}


@pytest.fixture
def corpus(server, monkeypatch) -> CorpusStub:
    from acervo.clips import corpus as corpus_module

    stub = CorpusStub()
    monkeypatch.setattr(corpus_module.httpx, "get", stub)
    monkeypatch.setattr(server.settings, "speech_url", SPEECH_URL)
    return stub


def word(server, *, region=None, **overrides):
    """One word with two senses and the owner's own sentence, saved and ready to be searched."""
    entry = lexeme(headword="picar", lemma="picar", **overrides)
    itch = sense(entry["id"], definition="Causar picor o comezón.", order=0)
    chop = sense(entry["id"], definition="Cortar en trozos muy pequeños.", order=1)
    source = attestation(entry["id"])
    sentence = example(
        itch["id"], text=source["text"], translation=source["translation"], translationLang="en",
        origin="attestation", sourceAttestationId=source["id"], modelId=None,
    )
    answer = server.push({
        "vocabularies": [vocabulary(region=region)],
        "lexemes": [entry], "senses": [itch, chop],
        "attestations": [source], "examples": [sentence],
    })
    assert answer.status_code == 200, answer.json()
    return entry, itch, chop


def chooses(server, *pairs):
    server.model.selection = {"senses": [
        {"senseId": one["id"], "segmentId": segment,
         "translation": "It is going to start itching.", "matchedTranslationForm": "itching"}
        if segment else {"senseId": one["id"], "segmentId": None}
        for one, segment in pairs
    ]}


class Answered:
    """A service call, read the way these tests were written to read a route's answer.

    Searching for clips is a step of the `enrich` job now, not a route — but what it *does* is this
    service function, and what a refusal carries is an `ApiError`'s status and code.
    """

    def __init__(self, status_code: int, body: dict) -> None:
        self.status_code = status_code
        self.body = body

    def json(self) -> dict:
        return self.body


def find(server, entry, *senses):
    """One corpus search and one model call for a word, as the `clips` step makes them: for these
    senses, or for every one it has."""
    asked = [one["id"] for one in senses] or [
        row["id"] for row in server.pull().json()["data"]["changes"]["senses"]
        if row["lexemeId"] == entry["id"] and not row["deleted"]]
    try:
        return Answered(200, {"data": find_clips(server.settings, server.owner, DEVICE, entry["id"], asked)})
    except ApiError as refusal:
        return Answered(
            refusal.status, {"error": {"code": refusal.code, "message": refusal.message}}
        )


def segments():
    return [row["segment_id"] for row in recorded()["results"]]


def stored_clips(server):
    held = server.pull().json()["data"]["changes"]["examples"]
    return [row for row in held if row["origin"] == "subtitle" and not row["deleted"]]


# ── the happy path ──────────────────────────────────────────────────────────


def test_one_search_and_one_model_call_cover_every_sense(server, corpus):
    entry, itch, chop = word(server)
    chooses(server, (itch, segments()[0]), (chop, None))
    answer = find(server, entry)

    assert answer.status_code == 200, answer.json()
    assert len(server.model.calls) == 1, "batching per lexeme is why the model can tell senses apart"
    assert [url.path for url in corpus.calls] == ["/api/v1/status", "/api/v1/search"]
    # The lemma, in the lexeme's language, unioned over surface and lemma matches.
    query = dict(corpus.calls[1].params)
    assert query["q"] == "picar" and query["language"] == "es" and query["match_mode"] == "auto"


def test_a_chosen_clip_becomes_an_example_carrying_the_segment_it_quotes(server, corpus):
    entry, itch, chop = word(server)
    chooses(server, (itch, segments()[0]), (chop, None))
    find(server, entry)

    clips = stored_clips(server)
    assert len(clips) == 1
    clip = clips[0]
    first = recorded()["results"][0]
    # Verbatim: the corpus segments, the model only selects.
    assert clip["text"] == first["sentence"]
    assert clip["clipRef"] == first["segment_id"]
    assert clip["videoRef"] == first["video"]["url"]
    assert clip["videoChannel"] == first["video"]["channel"]
    assert clip["videoTitle"] == first["video"]["title"]
    assert clip["videoStart"] <= first["clip_start"] and clip["videoEnd"] >= first["clip_end"]
    assert clip["matchedForm"] == "picar" and clip["matchedForm"] in clip["text"]
    assert clip["translation"] == "It is going to start itching."
    assert clip["translationLang"] == "en"
    assert clip["matchedTranslationForm"] == "itching"
    # Like every other example a model produced.
    assert clip["modelId"]


def test_the_id_is_derived_from_the_sense_and_the_segment(server, corpus):
    """The whole reason the interface's engine and the sweep need no coordination."""
    entry, itch, chop = word(server)
    chooses(server, (itch, segments()[0]), (chop, None))
    find(server, entry)
    assert stored_clips(server)[0]["id"] == clip_example_id(itch["id"], segments()[0])


def test_searching_twice_finds_the_row_rather_than_adding_one(server, corpus):
    entry, itch, chop = word(server)
    chooses(server, (itch, segments()[0]), (chop, None))
    find(server, entry)
    assert find(server, entry).status_code == 200
    assert len(stored_clips(server)) == 1


def test_a_late_search_adds_nothing_beside_a_clip_the_meaning_already_has(server, corpus):
    entry, itch, chop = word(server)
    first, second, third = segments()
    chooses(server, (itch, first), (chop, None))
    find(server, entry)
    chooses(server, (itch, second), (chop, third))
    assert find(server, entry).status_code == 200
    assert {(row["senseId"], row["clipRef"]) for row in stored_clips(server)} == \
        {(itch["id"], first), (chop["id"], third)}


def test_a_search_never_puts_back_a_clip_the_owner_removed(server, corpus):
    entry, itch, chop = word(server)
    first = segments()[0]
    chooses(server, (itch, first), (chop, None))
    find(server, entry)
    [clip] = stored_clips(server)
    assert server.push({"examples": [{**clip, "deleted": True}]}).status_code == 200
    assert find(server, entry).json()["data"]["examples"] == []
    assert stored_clips(server) == []


# ── clips the corpus cannot play any more ───────────────────────────────────

GONE = (404, {"error": {"code": "segment_not_found", "message": "Segment was not found"}})


def with_a_clip(server, corpus):
    """A word with a clip on its first sense, and a corpus that has since forgotten the clip's id."""
    entry, itch, chop = word(server)
    chooses(server, (itch, segments()[0]), (chop, None))
    find(server, entry)
    [clip] = stored_clips(server)
    corpus.clip = GONE
    return entry, itch, chop, clip


def search_again(server, entry, clip):
    return find_clips(server.settings, server.owner, DEVICE, entry["id"], [clip["senseId"]],
                      replacing=[clip["id"]])


def test_a_clip_is_lost_only_when_neither_its_id_nor_its_place_is_known(server, corpus):
    _, _, _, clip = with_a_clip(server, corpus)
    assert [row["id"] for row in clips.lost_clips(server.settings, server.owner)] == [clip["id"]]
    asked = corpus.calls[-1]
    assert asked.path == "/api/v1/clips"
    assert dict(asked.params)["video_url"] == clip["videoRef"]
    assert dict(asked.params)["text"] == clip["text"]

    corpus.place = CorpusStub._passage(segments()[0])
    assert clips.lost_clips(server.settings, server.owner) == []
    corpus.clip = None
    corpus.place = GONE
    assert clips.lost_clips(server.settings, server.owner) == []


@pytest.mark.parametrize("trouble", [
    httpx.ConnectError("no route to host"),
    (503, {"error": {"code": "corpus_unavailable", "message": "no index"}}),
    # A corpus without the route, which says nothing about the clip.
    (404, {"error": {"code": "http_error", "message": "Not Found"}}),
])
def test_a_corpus_in_trouble_has_not_lost_anything(server, corpus, trouble):
    with_a_clip(server, corpus)
    corpus.place = trouble
    with pytest.raises(ApiError):
        clips.lost_clips(server.settings, server.owner)


def test_searching_again_puts_the_new_clip_in_place_of_the_lost_one(server, corpus):
    entry, itch, chop, clip = with_a_clip(server, corpus)
    chooses(server, (itch, segments()[1]), (chop, segments()[2]))
    answer = search_again(server, entry, clip)
    assert [row["clipRef"] for row in answer["examples"]] == [segments()[1]]
    assert [(row["senseId"], row["clipRef"]) for row in stored_clips(server)] == [(itch["id"], segments()[1])]


@pytest.mark.parametrize("outcome", ["nothing suitable", "no candidates", "failure"])
def test_the_lost_clip_stays_when_searching_again_brings_nothing(server, corpus, outcome):
    entry, itch, chop, clip = with_a_clip(server, corpus)
    chooses(server, (itch, None), (chop, None))
    if outcome == "no candidates":
        corpus.search = {"results": []}
    if outcome == "failure":
        corpus.search = httpx.ConnectError("gone")
        with pytest.raises(ApiError):
            search_again(server, entry, clip)
    else:
        assert search_again(server, entry, clip)["examples"] == []
    assert stored_clips(server) == [clip]


def test_searching_again_leaves_a_removed_clip_and_a_newer_one_alone(server, corpus):
    entry, itch, chop, clip = with_a_clip(server, corpus)
    chooses(server, (itch, segments()[1]), (chop, None))
    # Not the clip that was named: the owner has taken another since.
    assert find_clips(server.settings, server.owner, DEVICE, entry["id"], [itch["id"]],
                      replacing=["anotherclip0000"])["examples"] == []
    assert stored_clips(server) == [clip]
    server.push({"examples": [{**clip, "deleted": True}]})
    assert search_again(server, entry, clip)["examples"] == []
    assert stored_clips(server) == []


def test_the_command_lists_and_replaces_only_when_told_to(server, corpus, monkeypatch, capsys):
    from acervo import admin

    entry, itch, chop, clip = with_a_clip(server, corpus)
    monkeypatch.setattr(admin, "read_settings", lambda: server.settings)
    monkeypatch.setattr(admin, "open_database", lambda path: None)
    monkeypatch.setattr(admin, "_open_activity_log", lambda settings: None)
    monkeypatch.setattr(admin, "_owner", lambda email: server.owner)
    chooses(server, (itch, segments()[1]), (chop, None))

    assert admin.main(["clips", "lost"]) == 0
    assert "1 of 1 clips open without a player." in capsys.readouterr().out
    assert stored_clips(server) == [clip]

    assert admin.main(["clips", "lost", "--search-again"]) == 0
    assert "1 replaced, 0 kept." in capsys.readouterr().out
    assert [row["clipRef"] for row in stored_clips(server)] == [segments()[1]]


def test_two_senses_may_each_get_their_own_clip(server, corpus):
    entry, itch, chop = word(server)
    chooses(server, (itch, segments()[0]), (chop, segments()[1]))
    find(server, entry)
    assert {row["senseId"] for row in stored_clips(server)} == {itch["id"], chop["id"]}


# ── refusing, which is the common case ──────────────────────────────────────


def test_only_the_senses_asked_for_get_a_clip_though_the_model_sees_them_all(server, corpus):
    entry, itch, chop = word(server)
    chooses(server, (itch, segments()[0]), (chop, segments()[1]))
    find(server, entry, chop)
    assert [row["senseId"] for row in stored_clips(server)] == [chop["id"]]
    assert itch["definition"] in server.model.calls[-1]["messages"][-1]["content"]


def test_choosing_nothing_writes_nothing_and_is_an_answer(server, corpus):
    """A thin corpus produces articles with no clips."""
    entry, itch, chop = word(server)
    chooses(server, (itch, None), (chop, None))
    answer = find(server, entry)

    assert answer.json()["data"]["examples"] == []
    assert stored_clips(server) == []


@pytest.mark.parametrize(("region", "variety"), [("MX", "es-MX"), (None, None), ("419", None)])
def test_a_vocabularys_country_is_heard_first(server, corpus, region, variety):
    """Latin America is no channel's home, and the corpus answers 400 to it, which would be read as
    a word it can never find."""
    entry, itch, _chop = word(server, region=region)
    chooses(server, (itch, segments()[0]))
    assert find(server, entry).status_code == 200
    (asked,) = [url for url in corpus.calls if url.path.endswith("/search")]
    assert asked.params.get("variety") == variety


def test_a_corpus_with_nothing_to_offer_costs_no_model_call(server, corpus):
    entry, _itch, _chop = word(server)
    corpus.search = {**recorded(), "results": [], "returned": 0}
    answer = find(server, entry)

    assert answer.status_code == 200
    assert server.model.calls == [], "no candidates is not a question worth asking a model"


def test_an_id_the_request_never_offered_is_dropped_and_counted(server, corpus):
    """Dropping rather than refusing keeps the good selections; the count is what finds the bug."""
    entry, itch, chop = word(server)
    chooses(server, (itch, "seg_invented000000000"), (chop, segments()[1]))
    answer = find(server, entry)

    assert answer.json()["data"]["dropped"] == 1
    assert [row["senseId"] for row in stored_clips(server)] == [chop["id"]]


# ── when nothing could be asked ─────────────────────────────────────────────


def test_an_unreachable_corpus_is_a_failure_and_not_an_answer_of_nothing(server, corpus):
    entry, _itch, _chop = word(server)
    corpus.status = httpx.ConnectError("no route to host")
    answer = find(server, entry)

    assert answer.status_code == 502
    assert answer.json()["error"]["code"] == "corpus_unreachable"


@pytest.mark.parametrize(("vocabulary", "indexed", "searched"), [
    ("zh-Hans", ["es", "zh"], "zh"),
    ("zh", ["zh"], "zh"),
    ("zh-Hant", ["zh"], None),
    ("es", ["fr"], None),
])
def test_a_language_is_searched_under_the_corpuss_own_tag(vocabulary, indexed, searched):
    assert clips._indexed_as(vocabulary, indexed) == searched


def test_a_language_the_corpus_does_not_index_is_skipped(server, corpus):
    entry, _itch, _chop = word(server)
    corpus.status = {**STATUS, "indexed_languages": ["fr"]}
    answer = find(server, entry)

    assert answer.status_code == 200
    assert answer.json()["data"] == {
        "lexemeId": entry["id"], "searched": False, "skipped": "language_not_indexed",
        "examples": [], "dropped": 0, "usage": None,
    }


def test_a_query_the_corpus_will_never_accept_is_an_answer_of_nothing(server, corpus):
    """A 400 is the corpus answering, and that word's query will not get shorter."""
    entry, _itch, _chop = word(server)
    corpus.search = (400, {"error": {"code": "invalid_request", "message": "up to five words"}})
    answer = find(server, entry)

    assert answer.status_code == 200
    assert answer.json()["data"]["skipped"] == "query_rejected"


def test_a_provider_failure_writes_nothing_at_all(server, corpus):
    """A clip that could not be chosen fails in the same `llm_*` vocabulary as an entry that could
    not be written."""
    import litellm

    entry, _itch, _chop = word(server)
    server.model.error = litellm.RateLimitError(
        message="provider details", llm_provider="stub", model="gemini-2.5-flash"
    )
    answer = find(server, entry)

    assert answer.status_code == 503
    assert answer.json()["error"]["code"] == "llm_rate_limited"
    assert stored_clips(server) == []


def test_an_unusable_reply_is_refused(server, corpus):
    entry, _itch, _chop = word(server)
    server.model.selection = {"nonsense": True}
    answer = find(server, entry)

    assert answer.status_code == 502
    assert answer.json()["error"]["code"] == "llm_unusable"


def test_a_deployment_with_no_corpus_says_so(server):
    entry, _itch, _chop = word(server)
    answer = find(server, entry)
    assert answer.status_code == 503
    assert answer.json()["error"]["code"] == "corpus_unconfigured"


# ── scoping ─────────────────────────────────────────────────────────────────


def test_another_accounts_word_is_not_found(server, other, corpus):
    """One message for "no such word" and "somebody else's": telling them apart would answer
    whether an id exists in another account."""
    entry, _itch, _chop = word(server)
    answer = find(other, entry)
    assert answer.status_code == 404
    assert answer.json()["error"]["code"] == "not_found"


def test_a_word_set_aside_says_so_to_its_owner_and_nothing_to_anyone_else(server, other, corpus):
    entry, _itch, _chop = word(server, status="aside")
    answer = find(server, entry)
    assert answer.status_code == 409
    assert answer.json()["error"] == {
        "code": "set_aside", "message": "That word is set aside; bring it back first."}
    assert find(other, entry).status_code == 404
    assert corpus.calls == []


# ── settings ────────────────────────────────────────────────────────────────


def test_no_row_means_following_the_deployment_default(server, corpus):
    """The three-state doctrine `image_settings` and `model_selection` already live by."""
    answer = server.get("/clips/settings").json()["data"]
    assert answer["searchEnabled"] is True
    assert answer["chosen"] is False


def test_the_settings_never_ask_the_corpus(server, corpus):
    """The switches are Acervo's own and come back at once; the corpus is another service, asked
    only by the route that reports on it — so a slow corpus cannot hold the page up."""
    assert "corpus" not in server.get("/clips/settings").json()["data"]
    assert server.put("/clips/settings", {"searchEnabled": False}).status_code == 200
    assert not [url for url in corpus.calls if url.path.endswith("/status")]


def test_the_corpus_reading_says_what_it_holds(server, corpus):
    answer = server.get("/clips/corpus").json()["data"]
    assert answer["configured"] is True and answer["reachable"] is True
    assert answer["indexedLanguages"] == ["es"]


def test_the_reading_counts_the_languages_an_update_adds_to(server, corpus):
    corpus.status = {**STATUS, "languages": [
        {"source_language": "es", "enabled": True, "videos": 251},
        {"source_language": "ja", "enabled": True, "videos": 0},
        {"source_language": "ko", "enabled": False, "videos": 9},
    ], "translation": {"provider_available": True, "provider": "acervo-chain", "model": "deployment-default"}}
    answer = server.get("/clips/corpus").json()["data"]
    assert answer["languages"] == [{"language": "es", "videos": 251}, {"language": "ja", "videos": 0}]
    # The name the corpus gives is a placeholder, so it is not passed on.
    assert answer["translation"] == {"available": True}


def test_a_slow_corpus_is_told_from_one_that_is_not_there(server, corpus, caplog):
    corpus.status = httpx.ReadTimeout("timed out")
    with caplog.at_level("WARNING", logger="acervo.activity"):
        answer = server.get("/clips/corpus").json()["data"]
    assert answer == {"configured": True, "reachable": False, "error": "slow"}
    assert any("reason=slow" in record.getMessage() for record in caplog.records)


def test_the_passage_rule_is_off_by_default_and_reaches_the_prompt_when_on(server, corpus):
    """Off is the deliberate half: real speech is messy, and preserving that is what a clip is for.

    Asserted against the prompt the model was actually sent, because the two halves of this are a
    marked section in a tracked file and a keyword at a call site — far enough apart to drift.
    """
    entry, itch, chop = word(server)
    chooses(server, (itch, segments()[0]), (chop, None))

    assert server.get("/clips/settings").json()["data"]["selfContainedOnly"] is False
    find(server, entry)
    sent = server.model.calls[-1]["messages"][-1]["content"]
    assert "followed on its own" not in sent
    assert "<!--" not in sent, "the markers are not sent to the model either"

    server.put("/clips/settings", {"selfContainedOnly": True})
    find(server, entry)
    assert "followed on its own" in server.model.calls[-1]["messages"][-1]["content"]


def test_switching_save_time_searching_off_is_recorded(server, corpus):
    stored = server.put("/clips/settings", {"searchEnabled": False}).json()["data"]
    assert stored["searchEnabled"] is False and stored["chosen"] is True
    assert server.get("/clips/settings").json()["data"]["searchEnabled"] is False


def test_the_route_searches_even_with_save_time_searching_off(server, corpus):
    """The switch gates the sweep and the enrichment engine, not the button: you pressed it, so you
    meant it — which is how you get a word with no clips and then add the one you want by hand."""
    entry, itch, chop = word(server)
    server.put("/clips/settings", {"searchEnabled": False})
    chooses(server, (itch, segments()[0]), (chop, None))
    assert find(server, entry).status_code == 200
    assert len(stored_clips(server)) == 1


def test_settings_open_with_the_corpus_down(server, corpus, caplog):
    """A corpus that is down is a fact to show, not an error to raise — and the owner was shown it,
    so it is written down where `admin log --failed` will find it."""
    corpus.status = httpx.ConnectError("no route to host")
    with caplog.at_level("WARNING", logger="acervo.activity"):
        answer = server.get("/clips/corpus")
    assert answer.status_code == 200
    assert answer.json()["data"] == {"configured": True, "reachable": False, "error": "unreachable"}
    line = next(record.getMessage() for record in caplog.records if record.name == "acervo.activity")
    assert line.startswith("corpus unanswered") and "reason=unreachable" in line
