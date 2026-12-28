"""Asking for a loop: the route, the rows it writes, and the job it queues.

The generator is faked at the HTTP boundary and fed the responses recorded from the real one in
`tests/unit/loops/fixtures/`, so this is a test of Acervo's half and never of the network.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import httpx
import pytest
from graph_records import lexeme, sense, vocabulary

from acervo.loops.client import Loop, Operation

FIXTURES = Path(__file__).resolve().parents[1] / "loops" / "fixtures"
LEXIBEAT_URL = "http://lexibeat:8000/api/v1"


def recorded(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


class GeneratorStub:
    """Answers the four calls Acervo makes, and remembers what it was asked."""

    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []
        self.bodies: list[dict] = []
        self.operation = recorded("queued")
        self.schema = recorded("schema")
        self.failure: Exception | None = None
        self.started: list[dict] = []

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        request = httpx.Request(method, url, json=kwargs.get("json"))
        self.calls.append(request)
        if kwargs.get("json"):
            self.bodies.append(kwargs["json"])
        if self.failure is not None:
            raise self.failure
        path = httpx.URL(url).path
        if path.endswith("/schema"):
            return httpx.Response(200, json=self.schema)
        if path.endswith("/health"):
            return httpx.Response(200, json=recorded("health"))
        if method == "POST":
            self.started.append(kwargs.get("json") or {})
        return httpx.Response(200, json=self.operation)

    def get(self, url: str, **kwargs) -> httpx.Response:
        return httpx.Response(200, content=b"ID3-a-finished-track",
                              headers={"content-type": "audio/mpeg"})


@pytest.fixture
def generator(server, monkeypatch) -> GeneratorStub:
    stub = GeneratorStub()
    monkeypatch.setattr(server.settings, "lexibeat_url", LEXIBEAT_URL)

    class Client:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def request(self, method, url, **kwargs):
            return stub.request(method, url, **kwargs)

        def get(self, url, **kwargs):
            return stub.get(url, **kwargs)

    monkeypatch.setattr("acervo.loops.client.httpx.Client", Client)
    return stub


def words(server, count: int = 3, **overrides):
    """A vocabulary and `count` loop-eligible words."""
    made = []
    server.push({"vocabularies": [vocabulary()]})
    for index in range(count):
        entry = lexeme(headword=f"palabra{index}", lemma=f"palabra{index}", status="active",
                       primaryGloss=f"word {index}", emotion="plainly", **overrides)
        server.push({"lexemes": [entry], "senses": [sense(entry["id"])]})
        made.append(entry)
    return made


def ask(server, ids, **overrides):
    body = {"deviceId": "device000000001", "language": "es", "lexemeIds": ids}
    return server.post("/loops", {**body, **overrides})


# ── the schema passthrough ──────────────────────────────────────────────────


def test_the_generators_catalogues_are_read_rather_than_copied(server, generator):
    answer = server.get("/loops/schema")
    assert answer.status_code == 200, answer.text
    body = answer.json()["data"]
    # The generator's formats, Classic first, each with its own words, switches and requirements.
    formats = {one["id"]: one for one in body["formats"]}
    assert body["formats"][0]["id"] == "classic"
    assert {"classic", "radio-lesson", "story"} <= set(formats)
    assert formats["radio-lesson"]["requires"] == ["writer", "multilingual_voice"]
    assert (formats["radio-lesson"]["fallback"], formats["story"]["fallback"]) == ("classic", None)
    # How long a word takes in each, which the dialog's estimate scales by.
    assert (formats["classic"]["barsPerItem"], formats["echo"]["barsPerItem"]) == (8, 5)
    assert formats["radio-lesson"]["switches"]["repetitions"] == {
        "label": "Times each word is said", "default": "3", "choices": ["2", "3", "4"]}
    # And what only Acervo knows: whether a writing model is set up, and whether the loop voice —
    # the directed order, by default — can mix languages.
    assert isinstance(body["writerAvailable"], bool)
    assert body["mixesLanguages"] is True
    # Each kind of music with the generator's own words for it — and never "auto", which is the
    # absence of a choice and the dialog's to name ("Surprise me").
    ids = [family["id"] for family in body["families"]]
    assert "auto" not in ids and "acoustic-flow" in ids
    assert all(family["label"] and family["description"] for family in body["families"])
    assert (body["ready"], body["recorded"]) == (True, False)
    assert isinstance(body["voiceAvailable"], bool)
    # One route, written out. Nothing concatenates a path a client sent.
    assert [httpx.URL(str(call.url)).path for call in generator.calls] == ["/api/v1/schema"]


def test_no_generator_configured_is_said_rather_than_crashed(server):
    assert server.get("/loops/schema").status_code == 503


# ── asking for one ──────────────────────────────────────────────────────────


def test_a_loop_is_written_with_its_words_and_no_track_yet(server, generator):
    made = words(server, 3)
    answer = ask(server, [one["id"] for one in made])
    assert answer.status_code == 202, answer.text
    body = answer.json()["data"]

    loop = body["loop"]
    # Derived state: an absent reference is the whole of what "not rendered" means. There is no
    # status column to disagree with it.
    assert loop["audioRef"] is None and loop["audioMime"] is None
    assert loop["durationSeconds"] is None
    assert loop["language"] == "es" and loop["format"] == "classic"
    assert loop["switches"] == {} and loop["fallbackFrom"] is None
    assert body["job"]["kind"] == "loop" and body["job"]["subject"]["id"] == loop["id"]

    items = server.pull().json()["data"]["changes"]["loopItems"]
    assert [row["position"] for row in items] == [0, 1, 2]
    assert [row["sourceText"] for row in items] == ["palabra0", "palabra1", "palabra2"]
    assert [row["targetText"] for row in items] == ["word 0", "word 1", "word 2"]
    # Not timed yet, which the loop's own empty reference is what says.
    assert all(row["endSeconds"] == 0 for row in items)


def test_the_words_are_the_ids_that_were_sent_in_the_order_they_were_sent(server, generator):
    made = words(server, 3)
    reversed_ids = [one["id"] for one in reversed(made)]
    ask(server, reversed_ids)
    items = server.pull().json()["data"]["changes"]["loopItems"]
    assert [row["lexemeId"] for row in sorted(items, key=lambda r: r["position"])] == reversed_ids


def test_loops_are_numbered_after_the_last_one_in_that_language(server, generator):
    made = words(server, 2)
    first = ask(server, [made[0]["id"]]).json()["data"]["loop"]
    second = ask(server, [made[1]["id"]]).json()["data"]["loop"]
    assert second["position"] > first["position"]


# ── what it refuses ─────────────────────────────────────────────────────────


def test_a_word_with_no_single_term_to_speak_is_refused_by_name(server, generator):
    """Refused rather than silently dropped: a loop of two words where three were asked for, with
    nothing saying which went missing, is worse than a refusal. Nothing backfills `primaryGloss`."""
    made = words(server, 2)
    server.push({"vocabularies": [vocabulary()]})
    bare = lexeme(headword="singloss", lemma="singloss", status="active", primaryGloss=None)
    server.push({"lexemes": [bare], "senses": [sense(bare["id"])]})

    answer = ask(server, [made[0]["id"], bare["id"]])
    assert answer.status_code == 422
    assert "singloss" in answer.text
    # And nothing was written: a refused loop is not a half-made one.
    assert server.pull().json()["data"]["changes"]["loops"] == []


def test_a_word_another_account_holds_is_not_found(server, other, generator):
    made = words(server, 1)
    other.push({"vocabularies": [vocabulary()]})
    stranger = lexeme(status="active", primaryGloss="theirs")
    other.push({"lexemes": [stranger]})
    assert ask(server, [made[0]["id"], stranger["id"]]).status_code == 404


@pytest.mark.parametrize("ids", [[], ["not-an-id"], ["aaaaaaaaaaaaaaa"] * 2])
def test_a_list_that_is_not_words_is_refused(server, generator, ids):
    words(server, 1)
    assert ask(server, ids).status_code in (400, 404)


def test_two_vocabularies_in_one_loop_are_refused_even_of_one_language(server, generator):
    made = words(server, 1)
    server.push({"vocabularies": [vocabulary(id="vocaben00000001", language="en",
                                             definitionLang="en", glossLangs=["ru"], notesLang="ru"),
                                  vocabulary(id="vocabstarter001", displayName="Spanish · Everyday words")]})
    english = lexeme(vocabularyId="vocaben00000001", language="en", headword="turmoil", lemma="turmoil",
                     status="active", primaryGloss="turmoil")
    carro = lexeme(vocabularyId="vocabstarter001", headword="el carro", lemma="carro", status="active",
                   primaryGloss="the car")
    server.push({"lexemes": [english, carro], "senses": [sense(english["id"], definitionLang="en"), sense(carro["id"])]})
    for mixed in ([made[0]["id"], english["id"]], [made[0]["id"], carro["id"]]):
        refused = ask(server, mixed)
        assert refused.status_code == 400
        assert refused.json()["error"]["message"] == "Every word in a loop is from one vocabulary."


# ── trying again ────────────────────────────────────────────────────────────


def test_try_again_on_a_loop_queues_another_render_rather_than_a_second_loop(server, generator):
    made = words(server, 1)
    loop = ask(server, [made[0]["id"]]).json()["data"]["loop"]
    answer = server.post("/jobs", {"kind": "loop", "subject": {"kind": "loop", "id": loop["id"]}})
    assert answer.status_code == 202, answer.text
    assert answer.json()["data"]["subject"]["id"] == loop["id"]
    # Still one loop: the row already existed, so this re-renders it.
    assert len(server.pull().json()["data"]["changes"]["loops"]) == 1


def test_trying_again_on_a_loop_that_is_not_yours_is_not_found(server, generator):
    assert server.post(
        "/jobs", {"kind": "loop", "subject": {"kind": "loop", "id": "aaaaaaaaaaaaaaa"}}
    ).status_code == 404


# ── a server without its samples ────────────────────────────────────────────


def test_a_loop_is_refused_before_anything_is_written_when_there_is_no_sample_pack(server, generator):
    """Fifteen of the sixteen bed families name sampled instruments, so a pack-less render dies on
    `No samples cached for …` — how far it gets depends on which voices the seed draws. Refusing in
    a second beats failing in four minutes, and the sentence says what to do about it."""
    generator.schema = {**recorded("schema"), "production_bundle": False}
    made = words(server, 1)
    answer = server.post("/loops", {"deviceId": "device000000001", "language": "es",
                                    "lexemeIds": [made[0]["id"]]})
    assert answer.status_code == 409
    body = answer.json()["error"]
    assert body["code"] == "loops_no_samples"
    assert "--install-samples" in body["message"]
    # Nothing was written: no row, and therefore no job either.
    assert server.pull().json()["data"]["changes"]["loops"] == []
    assert generator.started == []


def test_a_loop_is_made_over_recorded_music_with_no_sample_pack(server, generator):
    """Acervo Desktop: one recorded piece for each style. All of them have to be there."""
    bundle = {"present": True, "complete": True, "version": "recorded-1"}
    generator.schema = {**recorded("schema"), "production_bundle": False, "music": "recorded", "bundle": bundle}
    body = server.get("/loops/schema").json()["data"]
    assert (body["ready"], body["recorded"]) == (True, True)
    made = words(server, 1)
    asked = {"deviceId": "device000000001", "language": "es", "lexemeIds": [made[0]["id"]]}
    assert server.post("/loops", asked).status_code == 202

    generator.schema["bundle"] = {**bundle, "complete": False}
    assert server.post("/loops", asked).json()["error"]["code"] == "loops_no_samples"


def test_the_music_the_dialog_chose_reaches_the_render(server, generator):
    made = words(server, 1)
    answer = server.post("/loops", {"deviceId": "device000000001", "language": "es",
                                    "lexemeIds": [made[0]["id"]], "family": "acoustic-flow"})
    assert answer.status_code == 202
    # It rides on the job rather than on the row: an instruction for the render, not a fact about
    # the loop — whose own `styleId` records what the render *chose*.
    assert answer.json()["data"]["job"]["input"] == {"family": "acoustic-flow"}


def test_a_favourite_is_asked_for_by_its_family_and_its_seed(server, generator):
    """Only the pair replays a bed: a seed read with `auto` may land on another family."""
    made = words(server, 1)
    answer = ask(server, [made[0]["id"]], family="acoustic-flow", seed=9007199254740991)
    assert answer.status_code == 202, answer.text
    assert answer.json()["data"]["loop"]["seed"] == 9007199254740991
    assert answer.json()["data"]["job"]["input"] == {"family": "acoustic-flow"}

    alone = ask(server, [made[0]["id"]], seed=5)
    assert alone.status_code == 400
    for wrong in (-1, 2 ** 53, 1.5, "7", True):
        assert ask(server, [made[0]["id"]], family="acoustic-flow", seed=wrong).status_code == 400


def test_a_favourite_bed_is_kept_and_outlives_its_loop(server, generator):
    from graph_records import stamp
    made = words(server, 1)
    loop = ask(server, [made[0]["id"]]).json()["data"]["loop"]
    bed = {"id": "bedbedbedbedbed", "styleId": "acoustic-flow", "seed": 104740,
           "engineVersion": "1.4.0", "bedFingerprint": "90c6ad267d159b0e",
           "sourceLoopId": loop["id"], **stamp()}
    assert server.push({"beds": [bed]}).status_code == 200
    assert server.delete(f"/loops/{loop['id']}",
                         headers={"x-acervo-device": "device000000001"}).status_code == 200
    kept = [row for row in server.pull().json()["data"]["changes"]["beds"] if row["id"] == bed["id"]]
    assert kept and not kept[0]["deleted"] and kept[0]["sourceLoopId"] == loop["id"]

    nowhere = {**bed, "id": "bedbedbedbedbe2", "sourceLoopId": "zzzzzzzzzzzzzzz"}
    assert server.push({"beds": [nowhere]}).status_code == 400


def test_music_the_generator_does_not_offer_is_refused_rather_than_sent(server, generator):
    made = words(server, 1)
    answer = server.post("/loops", {"deviceId": "device000000001", "language": "es",
                                    "lexemeIds": [made[0]["id"]], "family": "polka"})
    assert answer.status_code == 400
    assert "polka" in answer.json()["error"]["message"]


def test_the_generators_own_words_survive_into_acervos_refusal():
    """The code is ours because the interface branches on it; the sentence is theirs because only
    they know what went wrong. Keeping only the constant is how "No samples cached for 'salamander'"
    became "the loop generator refused the request"."""
    from acervo.loops.client import LoopError
    from acervo.services.loops import refusal

    raised = refusal(LoopError("refused", "No samples cached for 'salamander'."))
    assert raised.code == "loops_failed"
    assert "salamander" in raised.message
    # And a refusal that said nothing still reads as a sentence rather than trailing off.
    assert refusal(LoopError("busy", "")).message.endswith(".")


# ── the seed ────────────────────────────────────────────────────────────────


def test_acervo_mints_the_seed_and_the_render_is_told_which_one(server, generator):
    """Left to itself the generator uses `secrets.randbits(64)`, and a 64-bit integer does not
    survive the journey: a JSON number is a double in the browser, and the graph refused the first
    real render's seed after four minutes of work. Acervo sends one it can store."""
    made = words(server, 1)
    answer = server.post("/loops", {"deviceId": "device000000001", "language": "es",
                                    "lexemeIds": [made[0]["id"]]})
    loop = answer.json()["data"]["loop"]
    assert 0 <= loop["seed"] < 2 ** 31
    # It is a fact about the loop from the moment it is asked for, so Try again reproduces the same
    # bed rather than a different one.
    from acervo.services.loops import render_request
    request = render_request(server.settings, server.owner, loop["id"])
    assert request["seed"] == loop["seed"]


def test_the_writer_is_told_which_sense_each_word_is_taught_in(server, generator):
    """A gloss alone does not pin a word with two meanings (Korean 다리: leg, bridge). The render
    sends the definition of the sense whose glosses hold the term the loop speaks, else the first;
    a word with no definition sends none."""
    server.push({"vocabularies": [vocabulary()]})
    banco = lexeme(headword="banco", lemma="banco", status="active", primaryGloss="Bench")
    hoja = lexeme(headword="hoja", lemma="hoja", status="active", primaryGloss="sheet")
    bare = lexeme(headword="nada", lemma="nada", status="active", primaryGloss="nothing")
    server.push({"lexemes": [banco, hoja, bare], "senses": [
        sense(banco["id"], definition="Entidad financiera.", order=0,
              glosses=[{"lang": "en", "terms": ["bank"]}]),
        sense(banco["id"], definition="Asiento  largo para\nvarias personas.", order=1,
              glosses=[{"lang": "en", "terms": ["seat", "bench"]}, {"lang": "ru", "terms": ["скамья"]}]),
        sense(hoja["id"], definition="Parte verde de una planta.", order=0,
              glosses=[{"lang": "en", "terms": ["leaf"]}]),
        sense(hoja["id"], definition="Lámina de papel.", order=1,
              glosses=[{"lang": "en", "terms": ["page"]}]),
    ]})
    loop = ask(server, [banco["id"], hoja["id"], bare["id"]]).json()["data"]["loop"]
    from acervo.services.loops import render_request
    items = render_request(server.settings, server.owner, loop["id"])["items"]
    assert [item.sense for item in items] == [
        "Asiento largo para varias personas.",  # matched by its gloss, whatever the case
        "Parte verde de una planta.",           # no gloss holds "sheet": the first sense
        "",                                     # no sense at all
    ]
    assert items[0].to_wire()["sense"] == "Asiento largo para varias personas."


def test_a_seed_a_browser_could_not_hold_is_refused_rather_than_stored(server, generator):
    """The bound is JavaScript's safe integer, because the replica is a browser. Anything larger
    would arrive there as a different number, and a seed that is not the one that made the bed is
    worse than no seed at all."""
    made = words(server, 1)
    answer = server.post("/loops", {"deviceId": "device000000001", "language": "es",
                                    "lexemeIds": [made[0]["id"]]})
    loop = answer.json()["data"]["loop"]
    # 2^53 is the first integer a double cannot distinguish from its neighbour.
    refused = server.push({"loops": [{**loop, "seed": 2 ** 53}]})
    assert refused.status_code == 400
    assert "seed" in refused.json()["error"]["message"].lower()
    # …and one just inside it is kept, which 2^31 would have refused.
    assert server.push({"loops": [{**loop, "seed": 2 ** 53 - 1}]}).status_code == 200


# ── the format ──────────────────────────────────────────────────────────────


def test_a_format_and_its_choices_are_kept_on_the_loop_and_sent_to_the_render(server, generator):
    made = words(server, 2)
    answer = ask(server, [one["id"] for one in made], format="radio-lesson",
                 switches={"repetitions": "4", "remarks": False})
    assert answer.status_code == 202, answer.text
    loop = answer.json()["data"]["loop"]
    assert loop["format"] == "radio-lesson"
    assert loop["switches"] == {"repetitions": "4", "remarks": False}


@pytest.mark.parametrize("given, said", [
    ({"format": "karaoke"}, "karaoke"),
    ({"format": "radio-lesson", "switches": {"volume": True}}, "volume"),
    ({"format": "radio-lesson", "switches": {"repetitions": "9"}}, "2, 3, 4"),
    ({"format": "radio-lesson", "switches": {"remarks": "yes"}}, "on or off"),
    ({"format": "classic", "switches": ["repetitions"]}, "choices"),
])
def test_a_format_or_choice_the_generator_does_not_offer_is_refused_by_name(server, generator, given, said):
    made = words(server, 1)
    answer = ask(server, [made[0]["id"]], **given)
    assert answer.status_code == 400
    assert said in answer.json()["error"]["message"]
    assert not server.pull().json()["data"]["changes"]["loops"]


# ── the writer calling home ─────────────────────────────────────────────────


def test_the_writer_route_answers_with_the_owner_s_text_chain(server, monkeypatch):
    from acervo.models.results import Answer

    asked = []

    def text(settings, owner, prompt, caller="text", **kwargs):
        asked.append((owner, prompt, caller))
        return '{"order": [0]}', Answer(provider_id="gemini-free", model="gemini-3.8-flash",
                                        seconds=1.0, cost_usd=None)

    monkeypatch.setattr("acervo.services.models.llm_text", text)
    answer = server.post("/loops/write", {"prompt": "Write the lines.", "purpose": "programme"})
    assert answer.status_code == 200, answer.text
    assert answer.json()["data"] == {"text": '{"order": [0]}', "provider": "gemini-free",
                                     "model": "gemini-3.8-flash"}
    assert asked == [(server.owner, "Write the lines.", "loop-programme")]


def test_a_render_token_may_write_and_take_but_do_nothing_else(server, monkeypatch):
    from acervo.models.results import Answer
    from acervo.repository import accounts
    from acervo.tokens import mint_render, resolve_secret

    monkeypatch.setattr("acervo.services.models.llm_text",
                        lambda *a, **k: ("lines", Answer("p", "m", 0.0, None)))
    token = mint_render(resolve_secret(server.settings), accounts.by_id(server.owner), "render1")
    headers = {"Authorization": f"Bearer {token}"}
    wrote = server.client.post("/api/acervo/v1/loops/write", json={"prompt": "x"}, headers=headers)
    assert wrote.status_code == 200, wrote.text
    # A render's token is not a session: it opens the two routes it calls home to and no other.
    assert server.client.get("/api/acervo/v1/loops/schema", headers=headers).status_code == 401


def test_a_render_s_writer_is_told_its_vocabulary_s_level_and_variety_and_the_rules(
        server, generator, monkeypatch):
    """As a story's writer is, lightly and in the same words — but never the learner's note."""
    from acervo.models.results import Answer
    from acervo.repository import accounts
    from acervo.services.reader import reader_section
    from acervo.tokens import mint_render, resolve_secret
    from test_prompt_rules import RULES

    note = "Preparing for a trip to Argentina in March."
    server.push({"vocabularies": [vocabulary(level="B1", region="AR", learnerNote=note)]})
    entry = lexeme(headword="palabra", lemma="palabra", status="active", primaryGloss="word",
                   emotion="plainly")
    server.push({"lexemes": [entry], "senses": [sense(entry["id"])]})
    loop = ask(server, [entry["id"]]).json()["data"]["loop"]
    assert server.put("/rules", {"rules": RULES}).status_code == 200

    asked = []
    monkeypatch.setattr("acervo.services.models.llm_text",
                        lambda settings, owner, prompt, **k: (asked.append(prompt) or "lines",
                                                              Answer("p", "m", 0.0, None)))
    token = mint_render(resolve_secret(server.settings), accounts.by_id(server.owner), loop["id"])
    wrote = server.client.post("/api/acervo/v1/loops/write", json={"prompt": "Write the lines."},
                               headers={"Authorization": f"Bearer {token}"})
    assert wrote.status_code == 200, wrote.text

    prompt = asked[0]
    section = reader_section({"language": "es", "level": "B1", "region": "AR"})
    assert prompt.startswith(f"Write the lines.\n\n{section}\n\n"), "LexiBeat's prompt first, untouched"
    assert "B1, intermediate" in prompt and "Spanish of Argentina" in prompt
    assert note not in prompt and "own words" not in prompt
    assert prompt.endswith(RULES)


def test_a_loop_is_heard_in_the_variety_of_its_own_vocabulary(server, generator, monkeypatch, caplog):
    """The generator names only the language; the loop its token was minted for says which Spanish."""
    from acervo.repository import accounts
    from acervo.tokens import mint_render, resolve_secret
    from provider_rows import GOOGLE

    server.add_provider(GOOGLE)
    asked = []
    monkeypatch.setattr("acervo.models.google_tts.speech",
                        lambda row, model, said, **k: (asked.append(k["language"]) or b"ID3-a-line", "audio/mpeg"))
    castilian = vocabulary(id="vocabcastilian1", region="ES", displayName="Spanish (Spain)", order=1)
    coche = lexeme(vocabularyId=castilian["id"], headword="el coche", lemma="coche", status="active",
                   primaryGloss="car", emotion="plainly")
    server.push({"vocabularies": [vocabulary(region="AR"), castilian], "lexemes": [coche],
                 "senses": [sense(coche["id"])]})
    loop = ask(server, [coche["id"]], vocabularyId=castilian["id"]).json()["data"]["loop"]

    def take(render: str, said: str) -> str:
        token = mint_render(resolve_secret(server.settings), accounts.by_id(server.owner), render)
        answer = server.client.post("/api/acervo/v1/pronunciations/take",
                                    json={"text": said, "language": "es", "direction": None, "take": 0},
                                    headers={"Authorization": f"Bearer {token}"})
        assert answer.status_code == 200, answer.text
        return asked[-1]

    with caplog.at_level(logging.INFO, logger="acervo.models.calls"):
        assert take(loop["id"], "el coche") == "es-ES"
    assert any("outcome" in line and "lang=es-ES" in line for line in caplog.messages)
    # A loop deleted mid-render names no vocabulary: its line is read as text of none.
    assert take("loopgone0000001", "la calle") == "es-AR"


def test_a_writer_asked_nothing_is_refused(server):
    assert server.post("/loops/write", {"prompt": "  "}).status_code == 400
    assert server.post("/loops/write", {"prompt": "x" * 70_000}).status_code == 400


def test_a_refusing_chain_keeps_its_own_sentence(server, monkeypatch):
    from acervo.errors import ApiError

    def refuse(*args, **kwargs):
        raise ApiError(503, "llm_unavailable", "Gemini is overloaded, and Cloudflare is out of allowance.")

    monkeypatch.setattr("acervo.services.models.llm_text", refuse)
    answer = server.post("/loops/write", {"prompt": "Write the lines."})
    assert answer.status_code == 503
    assert "Cloudflare is out of allowance" in answer.json()["error"]["message"]


# ── deleting one ────────────────────────────────────────────────────────────


def test_deleting_a_loop_takes_its_words_and_its_track_with_it(server, generator):
    """The row and the file are written by the same party, which is why this is a route.

    A track is megabytes and nothing else would ever remove it, so a client-side tombstone would
    leave one behind for every loop ever deleted.
    """
    made = words(server, 2)
    loop = ask(server, [one["id"] for one in made]).json()["data"]["loop"]

    track = server.media / "loops" / "es" / f"{loop['id']}-6ad2f019.mp3"
    track.parent.mkdir(parents=True, exist_ok=True)
    track.write_bytes(b"ID3-a-finished-track")
    assert server.push({"loops": [{**loop, "audioRef": str(track.relative_to(server.media)),
                                   "audioMime": "audio/mpeg", "durationSeconds": 90.0}]
                        }).status_code == 200

    answer = server.delete(f"/loops/{loop['id']}")
    assert answer.status_code == 200, answer.text
    assert answer.json()["data"]["deleted"] is True
    assert not track.exists()

    changes = server.pull().json()["data"]["changes"]
    assert [row["deleted"] for row in changes["loops"] if row["id"] == loop["id"]] == [True]
    # Its words go with it, and nothing else does: the lexemes it named are untouched.
    assert all(row["deleted"] for row in changes["loopItems"])
    assert all(not row["deleted"] for row in changes["lexemes"])


def test_deleting_a_loop_that_was_never_rendered_is_not_a_special_case(server, generator):
    made = words(server, 1)
    loop = ask(server, [made[0]["id"]]).json()["data"]["loop"]
    assert loop["audioRef"] is None
    assert server.delete(f"/loops/{loop['id']}").status_code == 200


def test_deleting_a_loop_twice_is_not_found_the_second_time(server, generator):
    made = words(server, 1)
    loop = ask(server, [made[0]["id"]]).json()["data"]["loop"]
    assert server.delete(f"/loops/{loop['id']}").status_code == 200
    assert server.delete(f"/loops/{loop['id']}").status_code == 404


def test_a_loop_another_account_holds_cannot_be_deleted(server, other, generator):
    made = words(server, 1)
    loop = ask(server, [made[0]["id"]]).json()["data"]["loop"]
    assert other.delete(f"/loops/{loop['id']}").status_code == 404
