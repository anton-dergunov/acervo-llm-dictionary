"""Texts to vectors, by hand: the Gemini API, Vertex, and the `/embeddings` route everybody else answers.

Not through LiteLLM, because what matters here is what it hides: how many texts one request takes, and
how each model is told what the vectors are for. Measured on 27 Dec 2026 (`experiments/map-embeddings/`):

- **A model has to be told the task.** Qwen3 0.6B sorted a vocabulary by subject no better than the far
  smaller encoder a server carries, and clearly better once told to look for the topic. Each model takes the
  task in its own form (`_worded`): Qwen and Gemini 2 at the head of every text, Gemini 1 as one of
  Google's named tasks.
- **`gemini-embedding-2` joins several texts of one request into one vector** unless each is a request
  of its own: a batch on the Gemini API, one call a text on Vertex, which answers only at `global`.
- **A free Gemini key counts texts, not requests**: 100 texts in one request spend its minute.
- **768 of Gemini's 3,072 numbers do as well**, at a quarter of the storage. A shortened vector of
  Gemini 1 is not of unit length, so every vector is made so here.

A vector is only comparable with those of the same model, told the same task, at the same size:
`identity` names that, for whoever keeps them.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import httpx

from acervo.models.errors import RETRYABLE, ProviderRefused, ProviderUnavailable

if TYPE_CHECKING:
    from acervo.models.providers import Provider as Row

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"
VERTEX_URL = "https://aiplatform.googleapis.com/v1/projects/{project}/locations/global/publishers/google/models/{model}:{method}"
# The most one call may hold: the Gemini API's own bound on a batch, which every other route takes too.
BATCH = 100
GEMINI_SIZE = 768
# Vertex's Gemini 2 takes one text a request. Sixteen at once draw a vocabulary in seconds.
TOGETHER = 16

Vectors = list[list[float]]


def read(row: "Row", model: str, texts: Sequence[str], *, task: str | None,
         timeout: float) -> tuple[Vectors, int]:
    """One unit vector a text, in order, and the tokens the provider says it read (0 when it does not)."""
    if len(texts) > BATCH:
        raise ValueError(f"at most {BATCH} texts to a call, not {len(texts)}")
    worded, named = _worded(model, texts, task)
    via = row.route("embed").via
    if via == "gemini-embeddings":
        vectors, tokens = _gemini(row, model, worded, named, timeout)
    elif via == "vertex-embeddings":
        vectors, tokens = _vertex(row, model, worded, named, timeout)
    elif via == "openai-embeddings":
        vectors, tokens = _openai(row, model, worded, timeout)
    else:
        raise ProviderRefused("configuration", f"no embeddings adapter named {via!r}")
    return _units(row, model, vectors, len(texts)), tokens


def identity(model: str, task: str | None) -> str:
    """What makes two vectors comparable: the model, how it was told the task, and the size. One model
    reached through two providers gives the same vectors (measured), so the provider is not in it."""
    worded, named = _worded(model, [""], task)
    size = GEMINI_SIZE if _is_gemini(model) else "own"
    return f"{model}#{hashlib.sha256(repr((worded[0], named, size)).encode()).hexdigest()[:8]}"


def _is_gemini(model: str) -> bool:
    return model.startswith("gemini-embedding")


def _worded(model: str, texts: Sequence[str], task: str | None) -> tuple[list[str], str | None]:
    """The texts as this model wants them for a task, and the task's name where it is a field instead."""
    if not task:
        return list(texts), None
    name = model.lower()
    if name.startswith("gemini-embedding-001"):
        return list(texts), "CLUSTERING"
    if name.startswith("gemini-embedding"):
        return [f"task: {task} | query: {text}" for text in texts], None
    if "qwen3-embedding" in name:
        return [f"Instruct: {task[0].upper()}{task[1:]}\nQuery:{text}" for text in texts], None
    if "embeddinggemma" in name:
        # From its model card, not tried: it was trained on these named tasks and no others.
        return [f"task: clustering | query: {text}" for text in texts], None
    return list(texts), None


def _gemini(row: "Row", model: str, texts: Sequence[str], task: str | None, timeout: float) -> tuple[Vectors, int]:
    one = {"model": f"models/{model}", "outputDimensionality": GEMINI_SIZE, **({"taskType": task} if task else {})}
    body = {"requests": [{**one, "content": {"parts": [{"text": text}]}} for text in texts]}
    said = _post(row, model, GEMINI_URL.format(model=quote(model, safe="")), body, timeout,
                 {"x-goog-api-key": row.credential.key or ""})
    return [each.get("values") for each in said.get("embeddings") or ()], _count(said.get("usageMetadata"), "promptTokenCount")


def _vertex(row: "Row", model: str, texts: Sequence[str], task: str | None, timeout: float) -> tuple[Vectors, int]:
    from acervo.models import google_auth

    headers = google_auth.headers(row, model)

    def ask(method: str, body: dict[str, Any], client: httpx.Client | None = None) -> dict[str, Any]:
        url = VERTEX_URL.format(project=row.setting("project"), model=quote(model, safe=""), method=method)
        return _post(row, model, url, body, timeout, headers, client)

    if model.startswith("gemini-embedding") and not model.startswith("gemini-embedding-001"):
        with httpx.Client(limits=httpx.Limits(max_connections=TOGETHER)) as client, ThreadPoolExecutor(TOGETHER) as pool:
            answers = list(pool.map(lambda text: ask("embedContent", {
                "content": {"parts": [{"text": text}]}, "outputDimensionality": GEMINI_SIZE}, client), texts))
        return ([(one.get("embedding") or {}).get("values") for one in answers],
                sum(_count(one.get("usageMetadata"), "promptTokenCount") for one in answers))
    said = ask("predict", {
        "instances": [{"content": text, **({"task_type": task} if task else {})} for text in texts],
        **({"parameters": {"outputDimensionality": GEMINI_SIZE}} if _is_gemini(model) else {}),
    })
    found = [one.get("embeddings") or {} for one in said.get("predictions") or ()]
    return [one.get("values") for one in found], sum(_count(one.get("statistics"), "token_count") for one in found)


def _openai(row: "Row", model: str, texts: Sequence[str], timeout: float) -> tuple[Vectors, int]:
    base = row.filled(row.family.embed_url) or row.filled(row.family.list_url) or row.base_url()
    if not base:
        raise ProviderRefused("configuration", f"{row.label} has no address", provider_id=row.id, model=model)
    headers = {"Authorization": f"Bearer {row.credential.key}"} if row.credential.key else {}
    said = _post(row, model, f"{base}/embeddings", {"model": model, "input": list(texts)}, timeout, headers)
    listed = sorted((one for one in said.get("data") or () if isinstance(one, dict)), key=lambda one: one.get("index") or 0)
    return [one.get("embedding") for one in listed], _count(said.get("usage"), "prompt_tokens")


def _count(usage: Any, name: str) -> int:
    value = usage.get(name) if isinstance(usage, dict) else None
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else 0


def _units(row: "Row", model: str, vectors: Any, wanted: int) -> Vectors:
    """Every vector at unit length, or an answer that cannot be used: too few, or not all numbers."""
    out: Vectors = []
    for vector in vectors:
        try:
            length = math.sqrt(sum(value * value for value in vector))
        except TypeError:
            length = 0.0
        if not length or not math.isfinite(length):
            _fail(row, model, "unusable", "the answer holds a vector that is not one", None)
        out.append([value / length for value in vector])
    if len(out) != wanted or len({len(vector) for vector in out}) > 1:
        _fail(row, model, "unusable", f"{wanted} texts were sent and {len(out)} vectors came back", None)
    return out


def _post(row: "Row", model: str, url: str, body: dict[str, Any], timeout: float, headers: dict[str, str],
          client: httpx.Client | None = None) -> dict[str, Any]:
    from acervo.models import listing

    try:
        response = (client or httpx).post(url, headers=headers, json=body, timeout=timeout)
    except httpx.HTTPError as error:
        _fail(row, model, "unreachable", str(error) or type(error).__name__, None)
    if not response.is_success:
        _fail(row, model, None, listing.response_detail(response), response.status_code)
    try:
        said = response.json()
    except ValueError:
        said = None
    if not isinstance(said, dict):
        _fail(row, model, "unusable", "the answer was not JSON", response.status_code)
    return said


def _fail(row: "Row", model: str, reason: str | None, detail: str, status: int | None):
    from acervo.models.call import status_reason

    if reason is None:
        reason = status_reason(status)
    failure = ProviderUnavailable if reason in RETRYABLE else ProviderRefused
    raise failure(reason, detail, provider_id=row.id, model=model, status=status)  # type: ignore[arg-type]
