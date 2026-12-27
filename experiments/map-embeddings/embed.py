"""Embed the vocabularies with every candidate, and keep the vectors under `out/` (ignored).

    .venv/bin/python experiments/map-embeddings/embed.py ARM [VOCABULARY …]

`own` is a private vocabulary, read from `out/private/own.jsonl` when it is there; it is never sent to the
free Gemini key.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
from vocab import STARTERS, Meaning, starter

from acervo.models import google_auth
from acervo.models.local import load_local

OUT = Path(__file__).parent / "out"
ARMS = {
    # arm: (account, model, task, texts to a request, requests at once)
    "e5-small": ("local", "intfloat/multilingual-e5-small", "", 0, 1),
    "gemini-1": ("vertex", "gemini-embedding-001", "", 100, 4),
    "gemini-1-cluster": ("vertex", "gemini-embedding-001", "CLUSTERING", 100, 4),
    "gemini-1-similar": ("vertex", "gemini-embedding-001", "SEMANTIC_SIMILARITY", 100, 4),
    "gemini-2": ("vertex", "gemini-embedding-2", "", 1, 32),
    "gemini-2-cluster": ("vertex", "gemini-embedding-2", "task: clustering | query: ", 1, 32),
    # Not one of Google's listed tasks: the wording Qwen is given, so that the two are asked the same thing.
    "gemini-2-topic": ("vertex", "gemini-embedding-2", "task: identify the topic or theme of the given word meaning | query: ", 1, 32),
    "gemini-2-similar": ("vertex", "gemini-embedding-2", "task: sentence similarity | query: ", 1, 32),
    "multilingual-002": ("vertex", "text-multilingual-embedding-002", "CLUSTERING", 50, 1),
    "bge-m3": ("cloudflare", "@cf/baai/bge-m3", "", 100, 4),
    "qwen3-0.6b": ("cloudflare", "@cf/qwen/qwen3-embedding-0.6b", "", 100, 4),
    # Qwen's own form for a task (its model card), with a clustering task in its words.
    "qwen3-0.6b-cluster": ("cloudflare", "@cf/qwen/qwen3-embedding-0.6b",
                           "Instruct: Identify the topic or theme of the given word meaning\nQuery:", 100, 4),
}


def own() -> list[Meaning]:
    lines = (OUT / "private" / "own.jsonl").read_text(encoding="utf-8").splitlines()
    return [Meaning(o["word"], o["headword"], o["text"], frozenset(o["topics"])) for o in map(json.loads, lines)]


def vocabulary(name: str) -> list[Meaning]:
    return own() if name == "own" else starter(name)


def ask(account: str, model: str, task: str, texts: list[str], client: httpx.Client, row, headers) -> tuple[np.ndarray, int]:
    if account == "cloudflare":
        url = f"https://api.cloudflare.com/client/v4/accounts/{row.setting('accountId')}/ai/v1/embeddings"
        body = {"model": model, "input": [task + t for t in texts]}
    else:
        predict = model != "gemini-embedding-2"
        host, where = ("us-central1-aiplatform.googleapis.com", "us-central1") if predict else ("aiplatform.googleapis.com", "global")
        url = (f"https://{host}/v1/projects/{row.setting('project')}/locations/{where}/publishers/google/models/"
               f"{model}:{'predict' if predict else 'embedContent'}")
        body = ({"instances": [{"content": t, **({"task_type": task} if task else {})} for t in texts]} if predict
                else {"content": {"parts": [{"text": task + texts[0]}]}})
    for wait in (2, 5, 10, 20, None):
        r = client.post(url, json=body, headers=headers)
        if r.is_success or wait is None or r.status_code not in (429, 500, 502, 503, 504):
            break
        RETRIED.append(r.status_code)
        time.sleep(wait)
    if not r.is_success:
        raise SystemExit(f"{model}: HTTP {r.status_code}")
    said = r.json()
    if account == "cloudflare":
        rows = [one["embedding"] for one in sorted(said["data"], key=lambda one: one["index"])]
        return np.array(rows), int((said.get("usage") or {}).get("prompt_tokens") or 0)
    if "predictions" in said:
        rows = [one["embeddings"] for one in said["predictions"]]
        return np.array([one["values"] for one in rows]), int(sum(one["statistics"]["token_count"] for one in rows))
    return np.array([said["embedding"]["values"]]), int(said["usageMetadata"]["promptTokenCount"])


RETRIED: list[int] = []


def embed(arm: str, name: str) -> None:
    path = OUT / "vectors" / f"{arm}.{name}.npy"
    if path.exists():
        return
    account, model, task, size, together = ARMS[arm]
    texts = [m.text for m in vocabulary(name)]
    tokens = requests = 0
    RETRIED.clear()
    if account == "local":
        from acervo.meaning.encoder import SentenceEncoder, load_pin
        encoder = SentenceEncoder(load_pin())
        encoder.encode(["warm"])
        began = time.monotonic()
        vectors = encoder.encode(texts)
    else:
        row = load_local().find(account)
        headers = (google_auth.headers(row, model) if account == "vertex" else {"Authorization": f"Bearer {row.credential.key}"})
        began = time.monotonic()
        parts = [texts[i:i + size] for i in range(0, len(texts), size)]
        with httpx.Client(timeout=60, limits=httpx.Limits(max_connections=together)) as client, ThreadPoolExecutor(together) as pool:
            answers = list(pool.map(lambda part: ask(account, model, task, part, client, row, headers), parts))
        vectors, tokens, requests = np.vstack([a[0] for a in answers]), sum(a[1] for a in answers), len(parts)
    seconds = time.monotonic() - began
    assert len(vectors) == len(texts)
    vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, vectors.astype(np.float32))
    line = {"arm": arm, "vocabulary": name, "meanings": len(texts), "size": vectors.shape[1], "seconds": round(seconds, 1),
            "requests": requests, "tokens": tokens, "retried": len(RETRIED)}
    path.with_suffix(".json").write_text(json.dumps(line))
    print(json.dumps(line), flush=True)


if __name__ == "__main__":
    for each in sys.argv[2:] or STARTERS:
        embed(sys.argv[1], each)
