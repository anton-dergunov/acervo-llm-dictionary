"""Vertex AI batch jobs for the judge: submit a JSONL of keyed requests, wait, download.

Taken from task-concept-retrieval's `tcr/vertex_batch.py` and the lessons of its driver
(`scripts/vlm_rerank.py`), plus Acervo compose-judge's tolerant reading:

- one genai client per process (a garbage-collected Client closes its connection mid-chain);
- jobs on the `global` location (gemini-4-argon 404s on regional ones), the bucket in us-central1;
- every request carries its `key`; output records are matched by it, never by echoed text;
- `state.json` per run, so a submitted job is never resubmitted and any later session can resume;
- an ended job's output is read whatever its state: a FAILED job (Vertex's 24 h limit) still wrote,
  and billed, the rows it finished (`download(missing_ok=...)`);
- gcloud's stderr is shown when it fails;
- a candidate ending MALFORMED_RESPONSE has no parts: its text is empty and it is asked again;
- JSON mode, never a schema (no constrained decoding anywhere without a measurement).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import gcp

ENDED = {"JOB_STATE_SUCCEEDED", "JOB_STATE_FAILED", "JOB_STATE_CANCELLED", "JOB_STATE_EXPIRED",
         "JOB_STATE_PARTIALLY_SUCCEEDED"}
BUCKET_LOCATION = "us-central1"   # a bucket needs a real region; global jobs read it fine


def location() -> str:
    # gemini-4-argon is served on the global endpoint only (us-central1: 404).
    return os.environ.get("VERTEX_BATCH_LOCATION", "global")


_CLIENT = None


def client():
    global _CLIENT
    if _CLIENT is None:
        from google import genai
        pin = gcp.verify()
        _CLIENT = genai.Client(vertexai=True, project=pin.project, location=location(), credentials=pin.credentials)
    return _CLIENT


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def gcloud(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    """gcloud as the pinned account and project, on gs:// paths in the pinned bucket only."""
    flags = gcp.gcloud_flags()
    for arg in args:
        gcp.check_gs(str(arg))
    env = {**os.environ, "CLOUDSDK_ACTIVE_CONFIG_NAME": gcp.verify().gcloud_config}
    r = subprocess.run(["gcloud", *args, *flags], capture_output=True, text=True, check=False, env=env)
    if check and r.returncode != 0:
        print(f"gcloud {' '.join(map(str, args))} failed ({r.returncode}):\n{r.stderr.strip()}", file=sys.stderr)
        r.check_returncode()
    return r


def request_json(system: str, user: str, thinking: str | None, temperature: float = 1.0) -> dict[str, Any]:
    config: dict[str, Any] = {"temperature": temperature, "responseMimeType": "application/json"}
    if thinking:
        config["thinkingConfig"] = {"thinkingLevel": thinking.upper()}
    return {"contents": [{"role": "user", "parts": [{"text": user}]}],
            "systemInstruction": {"parts": [{"text": system}]},
            "generationConfig": config}


def response_text(response: dict[str, Any]) -> str:
    candidates = response.get("candidates") or []
    if not candidates:
        return ""
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(part.get("text", "") for part in parts if not part.get("thought"))


def usage_of(response: dict[str, Any]) -> dict[str, int]:
    meta = response.get("usageMetadata", {})
    return {"prompt": meta.get("promptTokenCount", 0), "output": meta.get("candidatesTokenCount", 0),
            "thoughts": meta.get("thoughtsTokenCount", 0), "cached": meta.get("cachedContentTokenCount", 0)}


class Run:
    """One batch job: `<dir>/{input.jsonl, state.json, output/}`, uploaded under
    gs://<bucket>/writer-faults/<name>-<stamp>/."""

    def __init__(self, folder: Path, name: str, model: str):
        self.dir = folder
        self.dir.mkdir(parents=True, exist_ok=True)
        self.name, self.model = name, model

    @property
    def input(self) -> Path:
        return self.dir / "input.jsonl"

    def state(self) -> dict[str, Any]:
        path = self.dir / "state.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def save_state(self, state: dict[str, Any]) -> None:
        (self.dir / "state.json").write_text(json.dumps(state, indent=1) + "\n")

    def submit(self) -> None:
        state = self.state()
        if state.get("job"):
            log(f"already submitted: {state['job']}; not resubmitting")
            return
        bucket = gcp.verify().bucket
        ensure_bucket(bucket)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        prefix = f"gs://{bucket}/writer-faults/{self.name}-{stamp}"
        log(f"uploading {self.input} to {prefix}/input.jsonl")
        gcloud("storage", "cp", str(self.input), f"{prefix}/input.jsonl")
        from google.genai import types
        job = client().batches.create(model=self.model, src=f"{prefix}/input.jsonl",
                                      config=types.CreateBatchJobConfig(dest=f"{prefix}/output",
                                                                        display_name=f"writer-faults-{self.name}"))
        gcp.check_job(job.name)
        state.update(job=job.name, prefix=prefix, submitted=stamp, location=location())
        self.save_state(state)
        log(f"submitted {job.name} ({job.state})")

    def job(self):
        state = self.state()
        if not state.get("job"):
            raise SystemExit(f"{self.dir}: nothing submitted")
        return client().batches.get(name=gcp.check_job(state["job"]))

    def wait(self, poll: int, stall_hours: float):
        """Until the job ends, or no request has finished for `stall_hours` (returns None then). Only a
        growing done count is progress: a job can sit RUNNING for Vertex's whole 24 h."""
        done, since = -1, time.monotonic()
        while True:
            job = self.job()
            log(describe(job))
            if ended(job):
                return job
            stats = job.completion_stats
            now_done = (stats.successful_count or 0) + (stats.failed_count or 0) if stats else 0
            if now_done > done:
                done, since = now_done, time.monotonic()
            elif time.monotonic() - since > stall_hours * 3600:
                log(f"no progress for {stall_hours} h: stalled")
                return None
            time.sleep(poll)

    def download(self, missing_ok: bool):
        state = self.state()
        out = self.dir / "output"
        out.mkdir(exist_ok=True)
        r = gcloud("storage", "cp", "-r", f"{state['prefix']}/output/*", str(out), check=not missing_ok)
        if r.returncode != 0:
            log(f"no output: {r.stderr.strip()[-200:]}")
            return
        for path in sorted(out.rglob("*.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    yield json.loads(line)


def ensure_bucket(bucket: str) -> None:
    if gcloud("storage", "buckets", "describe", f"gs://{bucket}", check=False).returncode == 0:
        return
    log(f"creating bucket gs://{bucket} in {BUCKET_LOCATION}")
    gcloud("storage", "buckets", "create", f"gs://{bucket}", f"--location={BUCKET_LOCATION}",
           "--uniform-bucket-level-access", "--public-access-prevention")


def describe(job) -> str:
    s = job.completion_stats
    stats = f"ok {s.successful_count}, failed {s.failed_count}, incomplete {s.incomplete_count}" if s else "no counts yet"
    return f"{job.state} ({stats})" + (f" error: {job.error}" if job.error else "")


def ended(job) -> bool:
    return str(job.state).split(".")[-1] in ENDED


def succeeded(job) -> bool:
    return "SUCCEEDED" in str(job.state)
