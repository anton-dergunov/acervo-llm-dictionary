"""What the documentation does not say: how a free Gemini key counts a batch, how many texts each route
takes in one request, and whether one model gives the same vectors on Vertex and on the Gemini API.

    .venv/bin/python experiments/map-embeddings/probe.py free|limits|same
"""

from __future__ import annotations

import json
import sys
import time

import httpx
import numpy as np
from vocab import starter

from acervo.models import google_auth
from acervo.models.local import load_local

providers = load_local()
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models"


def gemini(model: str, texts: list[str], **more) -> httpx.Response:
    body = {"requests": [{"model": f"models/{model}", "content": {"parts": [{"text": t}]}, **more} for t in texts]}
    return httpx.post(f"{GEMINI}/{model}:batchEmbedContents", json=body, timeout=60,
                      headers={"x-goog-api-key": providers.find("gemini-api").credential.key})


def vertex(model: str, texts: list[str], method: str, location: str = "us-central1") -> httpx.Response:
    row = providers.find("vertex")
    host = "aiplatform.googleapis.com" if location == "global" else f"{location}-aiplatform.googleapis.com"
    url = (f"https://{host}/v1/projects/{row.setting('project')}/locations/{location}"
           f"/publishers/google/models/{model}:{method}")
    body = ({"instances": [{"content": t} for t in texts]} if method == "predict"
            else {"content": {"parts": [{"text": t} for t in texts]}})
    return httpx.post(url, json=body, headers=google_auth.headers(row, model), timeout=60)


def cloudflare(model: str, texts: list[str]) -> httpx.Response:
    row = providers.find("cloudflare")
    return httpx.post(f"https://api.cloudflare.com/client/v4/accounts/{row.setting('accountId')}/ai/v1/embeddings",
                      headers={"Authorization": f"Bearer {row.credential.key}"},
                      json={"model": model, "input": texts}, timeout=60)


def said(label: str, r: httpx.Response, started: float) -> None:
    line = {"what": label, "status": r.status_code, "seconds": round(time.monotonic() - started, 2)}
    body = r.json()
    if r.is_success:
        rows = body.get("embeddings") or body.get("data") or body.get("predictions") or [body.get("embedding")]
        line["vectors"] = len(rows)
        first = rows[0]
        line["size"] = len(first.get("values") or first.get("embedding") or (first.get("embeddings") or {}).get("values"))
        line["usage"] = body.get("usage") or body.get("usageMetadata") or body.get("metadata")
    else:
        error = body.get("error") or body.get("errors")
        if isinstance(error, dict):
            line["message"] = error.get("message", "")[:300]
            line["quota"] = [v for d in error.get("details", []) for v in d.get("violations", [])]
            line["retry"] = [d["retryDelay"] for d in error.get("details", []) if "retryDelay" in d]
        else:
            line["message"] = str(error)[:300]
    # A project number or an account id has no place in a committed result.
    text = json.dumps(line, ensure_ascii=False)
    for row in providers:
        for name in ("project", "accountId"):
            if row.setting(name):
                text = text.replace(str(row.setting(name)), "<account>")
    print(text, flush=True)


if __name__ == "__main__":
    texts = [m.text for m in starter("es-ES")]
    if sys.argv[1] == "free":
        for model in ("gemini-embedding-001", "gemini-embedding-2"):
            # Two requests holding 110 texts: refused only if texts are what is counted.
            for size, start in ((100, 0), (10, 100)):
                began = time.monotonic()
                said(f"free {model} x{size}", gemini(model, texts[start:start + size]), began)
    if sys.argv[1] == "limits":
        for model in ("gemini-embedding-001", "text-multilingual-embedding-002"):
            for size in (1, 5, 100, 250):
                began = time.monotonic()
                said(f"vertex {model} x{size}", vertex(model, texts[:size], "predict"), began)
        for location in ("global", "us-central1"):
            began = time.monotonic()
            said(f"vertex gemini-embedding-2 {location} x2 parts", vertex("gemini-embedding-2", texts[:2], "embedContent", location), began)
        for model in ("@cf/baai/bge-m3", "@cf/qwen/qwen3-embedding-0.6b"):
            for size in (1, 32, 100, 200):
                began = time.monotonic()
                said(f"cloudflare {model} x{size}", cloudflare(model, texts[:size]), began)
    if sys.argv[1] == "same":
        for model, method in (("gemini-embedding-001", "predict"), ("gemini-embedding-2", "embedContent")):
            a = np.array(gemini(model, texts[:1]).json()["embeddings"][0]["values"])
            b = vertex(model, texts[:1], method, "us-central1" if method == "predict" else "global").json()
            b = np.array(b["predictions"][0]["embeddings"]["values"] if method == "predict" else b["embedding"]["values"])
            print(json.dumps({"what": f"{model}: Gemini API against Vertex", "cosine": round(float(a @ b / np.linalg.norm(a) / np.linalg.norm(b)), 6)}))
