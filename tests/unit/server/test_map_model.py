"""Which model draws the map, and what happens when a provider's stops partway (`services/map_model.py`,
`services/meaning.py`, `map.draw`)."""

from __future__ import annotations

import pytest
from provider_rows import CLOUDFLARE, GEMINI, VERTEX
from test_map import SPANISH, FakeEncoder, encoder, words  # noqa: F401 - `encoder` is a fixture

from acervo import activity
from acervo.errors import ApiError
from acervo.models import embeddings
from acervo.models.errors import ProviderRefused, ProviderUnavailable
from acervo.repository import jobs
from acervo.services import map_model, meaning
from acervo.work import retry
from acervo.work.runner import Runner

QWEN = "@cf/qwen/qwen3-embedding-0.6b"
GEMINI_2 = "gemini-embedding-2"
CLOUDFLARE_EMBED = {**CLOUDFLARE, "models": {"embed": [QWEN, "@cf/baai/bge-m3"]}}
GEMINI_EMBED = {**GEMINI, "models": {**GEMINI["models"], "embed": [GEMINI_2]}}
VERTEX_EMBED = {**VERTEX, "models": {"embed": [GEMINI_2]}}


class Provided:
    """Stands in for the embedding routes: how many batches it answers before it refuses, and with what."""

    def __init__(self) -> None:
        self.batches: list[tuple[str, str, int]] = []
        self.answers: int | None = None
        self.refusal: Exception = ProviderUnavailable("rate_limited", "Quota exceeded")
        self.vectors = FakeEncoder()

    def read(self, row, model, texts, *, task, timeout):
        assert task == "identify the topic or theme of the given word meaning"
        if self.answers == 0:
            raise self.refusal
        if self.answers is not None:
            self.answers -= 1
        self.batches.append((row.id, model, len(texts)))
        return self.vectors.encode(list(texts)).tolist(), 7 * len(texts)


@pytest.fixture
def provided(monkeypatch):
    found = Provided()
    monkeypatch.setattr(embeddings, "read", found.read)
    return found


@pytest.fixture
def no_own_model(monkeypatch):
    """A server without the encoder's library, which is what Acervo Desktop is."""
    monkeypatch.setattr(map_model, "find_spec", lambda name: None)


@pytest.fixture
def own_model(monkeypatch):
    monkeypatch.setattr(map_model, "find_spec", lambda name: object())


def chosen(server) -> tuple[str, str, str]:
    view = server.get("/models").json()["data"]["chains"]["map"]
    return view["source"], view["pairs"][0]["provider"], view["pairs"][0]["model"]


def choose(server, *pairs):
    return server.put("/models/selection", {"chains": {"map": [
        {"provider": provider, "model": model} for provider, model in pairs]}})


def drawing(server) -> dict | None:
    return jobs.open_for(server.owner, "map.draw", SPANISH)


def read_map(server):
    return server.get(f"/map/{SPANISH}")


# ── which model ─────────────────────────────────────────────────────────────


def test_a_preferred_model_draws_before_the_servers_own(server, own_model):
    server.add_provider(GEMINI_EMBED)
    server.add_provider(CLOUDFLARE_EMBED)
    assert chosen(server) == ("default", "cloudflare", QWEN)


def test_the_servers_own_draws_before_a_model_that_is_merely_there(server, own_model):
    """A Google key alone must not put a server that has a model of its own on a slow free allowance."""
    server.add_provider(GEMINI_EMBED)
    assert chosen(server)[:2] == ("default", "@server")


def test_without_a_model_of_its_own_one_google_account_is_enough(server, no_own_model):
    server.add_provider(VERTEX_EMBED)
    assert chosen(server) == ("default", "vertex", GEMINI_2)
    assert server.get("/models").json()["data"]["ownMapModel"] is None


def test_with_nothing_that_reads_a_word_it_says_so(server, no_own_model):
    words(server, 3)
    view = server.get("/models").json()["data"]["chains"]["map"]
    assert view == {"source": "default", "reason": "no provider is added for the map", "pairs": []}
    refused = read_map(server)
    assert refused.status_code == 503 and "Settings, under Providers" in refused.json()["error"]["message"]


def test_the_owner_may_choose_the_servers_own_and_go_back(server, own_model):
    server.add_provider(CLOUDFLARE_EMBED)
    own = server.get("/models").json()["data"]["ownMapModel"]
    assert choose(server, ("@server", own)).status_code == 200
    assert chosen(server) == ("owner", "@server", own)
    assert server.put("/models/selection", {"chains": {"map": None}}).status_code == 200
    assert chosen(server) == ("default", "cloudflare", QWEN)


def test_the_map_takes_one_model_that_exists(server, no_own_model):
    server.add_provider(CLOUDFLARE_EMBED)
    assert choose(server).status_code == 400
    assert choose(server, ("cloudflare", QWEN), ("cloudflare", "@cf/baai/bge-m3")).status_code == 400
    assert choose(server, ("cloudflare", "a-model-it-lacks")).status_code == 400
    assert choose(server, ("@server", "intfloat/multilingual-e5-small")).status_code == 400, "not installed here"


def test_a_chosen_model_that_is_gone_returns_to_the_default(server, own_model):
    server.add_provider(GEMINI_EMBED)
    server.add_provider(CLOUDFLARE_EMBED)
    choose(server, ("gemini-api", GEMINI_2))
    assert chosen(server) == ("owner", "gemini-api", GEMINI_2)
    server.add_provider(GEMINI)
    assert chosen(server)[:2] == ("default", "cloudflare")


def test_the_job_comes_back_when_the_provider_said_to(server, no_own_model, provided):
    """Google's window is a minute: half a minute's rest is refused, and then doubled."""
    server.add_provider(GEMINI_EMBED)
    words(server, 5)
    provided.answers = 0
    provided.refusal = ProviderUnavailable("rate_limited", "Quota exceeded. Please retry in 52.5s.")
    with pytest.raises(ApiError) as refused:
        meaning.draw(server.settings, server.owner, SPANISH, lambda: None, lambda done, of: None)
    assert refused.value.retry_after == 54.5
    read_map(server)
    for job in jobs.open_jobs(server.owner):
        if job["kind"] != "map.draw":
            jobs.finish(job["id"], "cancelled")
    runner = Runner(server.settings)
    runner.run_once()
    assert 52 < runner.lanes["embed"].delay() <= 54.5


# ── drawing with it ─────────────────────────────────────────────────────────


def test_a_providers_model_reads_in_batches_and_each_is_counted(server, no_own_model, provided):
    server.add_provider(CLOUDFLARE_EMBED)
    words(server, 125, senses_each=2)
    body = read_map(server).json()["data"]
    assert body["senses"] == 250 and body["model"] == embeddings.identity(QWEN, meaning.TASK)
    assert [size for _, _, size in provided.batches] == [100, 100, 50]
    read_map(server)
    assert len(provided.batches) == 3, "a map that is current asks the provider for nothing"
    used = next(group for group in server.get("/usage").json()["data"]["providers"] if group["id"] == "cloudflare")
    assert [(one["kind"], one["model"]) for one in used["models"]] == [("embed", QWEN)]


def test_going_back_to_a_model_reads_nothing_again(server, encoder, own_model, provided):  # noqa: F811
    server.add_provider(CLOUDFLARE_EMBED)
    words(server, 6)
    first = read_map(server).json()["data"]
    choose(server, ("@server", server.get("/models").json()["data"]["ownMapModel"]))
    own = read_map(server).json()["data"]
    assert own["model"] == encoder.model and own["fingerprint"] != first["fingerprint"]
    across = [max(p[axis] for p in own["points"]) - min(p[axis] for p in own["points"]) for axis in ("x", "y")]
    assert round(max(across)) == 1000, "another model's map fills its own square"
    choose(server, ("cloudflare", QWEN))
    assert read_map(server).json()["data"]["fingerprint"] == first["fingerprint"]
    assert len(provided.batches) == 1 and len(encoder.encoded) == 6


def test_a_choice_that_cannot_answer_is_not_replaced_by_another(server, no_own_model, provided):
    server.add_provider(CLOUDFLARE_EMBED)
    server.add_provider(GEMINI_EMBED)
    words(server, 3)
    provided.answers = 0
    assert read_map(server).json()["data"]["drawing"] is True
    assert provided.batches == []


def test_an_allowance_that_runs_out_leaves_the_rest_to_a_job(server, no_own_model, provided):
    """A free Gemini key reads a hundred meanings a minute, and nothing it read is read again."""
    server.add_provider(GEMINI_EMBED)
    words(server, 125, senses_each=2)
    provided.answers = 1
    assert read_map(server).json()["data"] == {"drawing": True, "read": 100, "senses": 250}
    waiting = drawing(server)
    assert waiting and waiting["state"] == "queued"

    # Opening the map again while the job waits asks the provider for nothing.
    provided.answers = None
    assert read_map(server).json()["data"] == {"drawing": True, "read": 100, "senses": 250}
    assert len(provided.batches) == 1 and drawing(server)["id"] == waiting["id"]

    for job in jobs.open_jobs(server.owner):
        if job["kind"] != "map.draw":
            jobs.finish(job["id"], "cancelled")
    now = [1_800_000_000.0]
    runner = Runner(server.settings, clock=lambda: now[0])
    provided.answers = 1
    runner.run_once()
    step = drawing(server)["steps"][0]
    assert step["state"] == "waiting" and (step["done"], step["total"]) == (200, 250)
    provided.answers = None
    now[0] += retry.LONGEST_REST
    runner.lanes["embed"] = retry.lanes()["embed"]
    runner.run_once()
    assert drawing(server) is None
    assert [size for _, _, size in provided.batches] == [100, 100, 50]
    body = read_map(server).json()["data"]
    assert body["senses"] == 250 and body["names"] == "pending"
    assert jobs.open_for(server.owner, "map.name", SPANISH), "a map a job drew has its regions named too"


def test_a_model_chosen_while_a_job_waits_is_asked_at_once(server, no_own_model, provided):
    server.add_provider(GEMINI_EMBED)
    words(server, 5)
    choose(server, ("gemini-api", GEMINI_2))
    provided.answers = 0
    read_map(server)
    assert drawing(server)
    server.add_provider(CLOUDFLARE_EMBED)
    choose(server, ("cloudflare", QWEN))
    provided.answers = None
    assert read_map(server).json()["data"]["senses"] == 5
    Runner(server.settings).run_until_idle()
    assert drawing(server) is None and len(provided.batches) == 1, "the job finds the map drawn"


def test_a_refusal_shows_the_earlier_map_and_says_why_in_the_log(server, no_own_model, provided, monkeypatch):
    server.add_provider(CLOUDFLARE_EMBED)
    senses = words(server, 5)
    first = read_map(server).json()["data"]
    record = next(r for r in server.pull().json()["data"]["changes"]["senses"] if r["id"] == senses[0]["id"])
    server.push({"senses": [{**record, "definition": "Otra cosa."}]})
    noted = []
    monkeypatch.setattr(activity, "note", lambda event, **facts: noted.append((event, facts)))
    provided.answers, provided.refusal = 0, ProviderRefused("authentication", "Invalid API token")
    assert read_map(server).json()["data"]["fingerprint"] == first["fingerprint"]
    assert drawing(server) is None, "a refused key is not something to wait out"
    [(event, facts)] = noted
    assert event == "map not drawn" and facts["failed"] is True and facts["read"] == 4
    assert facts["message"] == "The map’s model credential was rejected, so the map was not drawn."
    assert facts["detail"] == "Invalid API token"


def test_a_refusal_with_no_map_to_show_is_an_error_that_says_so(server, no_own_model, provided):
    server.add_provider(CLOUDFLARE_EMBED)
    words(server, 5)
    provided.answers, provided.refusal = 0, ProviderRefused("authentication", "Invalid API token")
    answer = read_map(server)
    assert answer.status_code >= 400 and "map" in answer.json()["error"]["message"]
    assert drawing(server) is None


def test_importing_words_asks_no_model_to_read_them(server, no_own_model, provided):
    server.add_provider(CLOUDFLARE_EMBED)
    words(server, 5)
    Runner(server.settings).run_until_idle()
    assert provided.batches == []
