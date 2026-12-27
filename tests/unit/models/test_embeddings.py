"""The embedding routes against a stubbed transport: what each is sent, how each model is told the task,
and which answers are refused. The wording is the one measured in `experiments/map-embeddings/`; a change
to it makes every stored vector another model's, which `identity` is there to say."""

from __future__ import annotations

import json
import math

import httpx
import pytest
from provider_rows import CLOUDFLARE, CLOUDFLARE_ACCOUNT, GEMINI, GEMINI_KEY, VERTEX, provider

from acervo.models import call, embeddings, google_auth
from acervo.models.errors import ProviderRefused, ProviderUnavailable

TASK = "identify the topic or theme of the given word meaning"
QWEN = "@cf/qwen/qwen3-embedding-0.6b"
FLARE = provider({**CLOUDFLARE, "models": {"embed": [QWEN, "@cf/baai/bge-m3"]}})
KEYED = provider({**GEMINI, "models": {"embed": ["gemini-embedding-2", "gemini-embedding-001"]}})
CLOUD = provider({**VERTEX, "models": {"embed": ["gemini-embedding-2", "gemini-embedding-001"]}})


@pytest.fixture
def sent(monkeypatch):
    """Every request, and the answers to give: a function of the URL and the body."""
    calls: list[tuple[str, dict, dict]] = []
    answers = {"with": lambda url, body: httpx.Response(200, json={})}

    def post(*args, headers, json, timeout):
        url = args[-1]
        calls.append((url, json, headers))
        return answers["with"](url, json)

    monkeypatch.setattr(embeddings.httpx, "post", post)
    monkeypatch.setattr(embeddings.httpx.Client, "post", post)
    monkeypatch.setattr(google_auth, "headers", lambda row, model: {"Authorization": "Bearer a-token"})
    return calls, answers


def test_openais_route_takes_the_instruction_in_each_text_and_is_read_by_index(sent):
    calls, answers = sent
    answers["with"] = lambda url, body: httpx.Response(200, json={"data": [
        {"index": 1, "embedding": [0, 2]}, {"index": 0, "embedding": [3, 4]}]})
    found = call.embed(["uno", "dos"], row=FLARE, model=QWEN, task=TASK)
    [(url, body, headers)] = calls
    assert url == f"https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT}/ai/v1/embeddings"
    assert body["model"] == QWEN and headers["Authorization"].startswith("Bearer ")
    assert body["input"][0] == "Instruct: Identify the topic or theme of the given word meaning\nQuery:uno"
    assert found.vectors == [[0.6, 0.8], [0.0, 1.0]], "in the order sent, at unit length"
    assert found.answer.model == QWEN and found.answer.provider_id == "cloudflare"


def test_a_model_that_takes_no_instruction_is_sent_the_words_alone(sent):
    calls, answers = sent
    answers["with"] = lambda url, body: httpx.Response(200, json={
        "data": [{"index": 0, "embedding": [1, 0]}], "usage": {"prompt_tokens": 9}})
    found = call.embed(["uno"], row=FLARE, model="@cf/baai/bge-m3", task=TASK)
    assert calls[0][1]["input"] == ["uno"] and found.answer.spent.input_tokens == 9


@pytest.mark.parametrize(("model", "text", "extra"), [
    ("gemini-embedding-2", f"task: {TASK} | query: uno", {}),
    ("gemini-embedding-001", "uno", {"taskType": "CLUSTERING"}),
])
def test_a_gemini_key_sends_one_batch_of_separate_texts(sent, model, text, extra):
    calls, answers = sent
    answers["with"] = lambda url, body: httpx.Response(200, json={
        "embeddings": [{"values": [1, 1]} for _ in body["requests"]], "usageMetadata": {"promptTokenCount": 21}})
    found = call.embed(["uno", "dos"], row=KEYED, model=model, task=TASK)
    [(url, body, headers)] = calls
    assert url.endswith(f"/v1beta/models/{model}:batchEmbedContents") and headers == {"x-goog-api-key": GEMINI_KEY}
    assert body["requests"][0] == {"model": f"models/{model}", "outputDimensionality": 768, **extra,
                                   "content": {"parts": [{"text": text}]}}
    assert len(found.vectors) == 2 and math.isclose(sum(v * v for v in found.vectors[0]), 1)
    assert found.answer.spent.input_tokens == 21


def test_vertex_asks_gemini_2_one_text_at_a_time_and_keeps_their_order(sent):
    """Two texts in one of its requests are answered with one vector between them."""
    calls, answers = sent
    answers["with"] = lambda url, body: httpx.Response(200, json={
        "embedding": {"values": [float(body["content"]["parts"][0]["text"].rsplit(" ", 1)[-1]), 1.0]},
        "usageMetadata": {"promptTokenCount": 3}})
    found = call.embed([str(n) for n in range(20)], row=CLOUD, model="gemini-embedding-2", task=TASK)
    assert len(calls) == 20 and all("/locations/global/" in url and url.endswith(":embedContent") for url, _, _ in calls)
    assert [round(x / y) for x, y in found.vectors] == list(range(20))
    assert found.answer.spent.input_tokens == 60


def test_vertex_asks_gemini_1_for_the_batch(sent):
    calls, answers = sent
    answers["with"] = lambda url, body: httpx.Response(200, json={"predictions": [
        {"embeddings": {"values": [1, 0], "statistics": {"token_count": 4}}} for _ in body["instances"]]})
    found = call.embed(["uno", "dos"], row=CLOUD, model="gemini-embedding-001", task=TASK)
    [(url, body, _)] = calls
    assert url.endswith(":predict") and body["parameters"] == {"outputDimensionality": 768}
    assert body["instances"] == [{"content": "uno", "task_type": "CLUSTERING"}, {"content": "dos", "task_type": "CLUSTERING"}]
    assert found.answer.spent.input_tokens == 8


@pytest.mark.parametrize(("status", "failure", "reason"), [
    (429, ProviderUnavailable, "rate_limited"), (503, ProviderUnavailable, "unavailable"),
    (401, ProviderRefused, "authentication"),
])
def test_a_refusal_is_told_apart_from_one_that_passes(sent, status, failure, reason):
    _, answers = sent
    answers["with"] = lambda url, body: httpx.Response(status, json={"error": {"message": "It said why"}})
    with pytest.raises(failure) as refused:
        call.embed(["uno"], row=FLARE, model=QWEN, task=TASK)
    assert refused.value.reason == reason and "It said why" in str(refused.value)


@pytest.mark.parametrize("rows", [
    [{"index": 0, "embedding": [1, 0]}],
    [{"index": 0, "embedding": [1, 0]}, {"index": 1, "embedding": [0, 0]}],
    [{"index": 0, "embedding": [1, 0]}, {"index": 1, "embedding": None}],
    [{"index": 0, "embedding": [1, 0]}, {"index": 1, "embedding": [1, 0, 0]}],
], ids=["one short", "all zeros", "no numbers", "two sizes"])
def test_an_answer_that_is_not_a_vector_for_each_text_is_unusable(sent, rows):
    _, answers = sent
    answers["with"] = lambda url, body: httpx.Response(200, content=json.dumps({"data": rows}))
    with pytest.raises(ProviderUnavailable) as refused:
        call.embed(["uno", "dos"], row=FLARE, model=QWEN, task=TASK)
    assert refused.value.reason == "unusable"


def test_the_identity_changes_with_the_task_and_the_model():
    named = embeddings.identity(QWEN, TASK)
    assert named.startswith(QWEN + "#") and named == embeddings.identity(QWEN, TASK)
    assert len({named, embeddings.identity(QWEN, None), embeddings.identity("gemini-embedding-2", TASK)}) == 3


def test_a_call_holds_no_more_than_a_batch():
    with pytest.raises(ValueError):
        embeddings.read(FLARE, QWEN, ["x"] * 101, task=None, timeout=1)
