"""Send the sample's packets to the second judge (Claude, via `claude -p` on the owner's subscription).

    cd experiments/second-judge
    ../../.venv/bin/python run.py --limit 25          # the pilot: the first 25 packets
    ../../.venv/bin/python run.py                     # the rest; resumes, skipping judged ids

Batches of 25 go out one at a time through a minimal headless Claude Code: no tools, no MCP, no
settings, run from an empty directory so no CLAUDE.md is found; `prompt.md` is the whole system
prompt. Each raw reply and its usage is appended to `replies.jsonl`; parsed verdicts go to
`verdicts.jsonl`. A failed call or an answer that cannot be read is written to `run.log` with its
sentence and those ids stay unjudged, so the next run sends them again.
"""

from __future__ import annotations

import argparse
import datetime
import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERDICTS = {"right", "not_true", "fixed_wrongly", "unsure"}
SEND = ("language", "headword", "pos", "shortGloss", "category", "path", "quote", "claim",
        "original", "corrected")


def log(line: str) -> None:
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    with (HERE / "run.log").open("a") as out:
        out.write(f"{stamp} {line}\n")
    print(line)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open()] if path.exists() else []


def call(batch: list[dict], model: str, effort: str) -> dict:
    text = "\n".join(json.dumps({"id": p["id"], **{k: p[k] for k in SEND}}, ensure_ascii=False)
                     for p in batch)
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(
            ["claude", "-p", "--model", model, "--effort", effort,
             "--system-prompt-file", str(HERE / "prompt.md"), "--tools", "", "--strict-mcp-config",
             "--setting-sources", "", "--no-session-persistence", "--output-format", "json"],
            input=text, capture_output=True, text=True, cwd=empty, timeout=900)
    if done.returncode != 0:
        raise RuntimeError(f"claude exited {done.returncode}: {(done.stderr or done.stdout).strip()[:300]}")
    return json.loads(done.stdout)


def parse(result: str, ids: set[str]) -> tuple[list[dict], list[str]]:
    """Verdicts for the batch's ids, and a sentence per line that could not be used."""
    verdicts, problems = [], []
    for line in result.splitlines():
        line = line.strip().strip("`")
        if not line.startswith("{"):
            continue
        try:
            answer = json.loads(line)
        except json.JSONDecodeError as error:
            problems.append(f"unreadable line ({error}): {line[:120]}")
            continue
        if answer.get("id") not in ids or answer.get("verdict") not in VERDICTS:
            problems.append(f"unknown id or verdict: {line[:120]}")
        elif answer["verdict"] == "fixed_wrongly" and not answer.get("fix"):
            problems.append(f"fixed_wrongly without a fix: {answer['id']}")
        else:
            verdicts.append(answer)
    return verdicts, problems


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="judge at most this many packets in all")
    parser.add_argument("--batch", type=int, default=25)
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--effort", default="medium")
    args = parser.parse_args()

    packets = read_jsonl(HERE / "packets.jsonl")[: args.limit]
    judged = {v["id"] for v in read_jsonl(HERE / "verdicts.jsonl")}
    todo = [p for p in packets if p["id"] not in judged]
    log(f"run model={args.model} effort={args.effort} todo={len(todo)} judged={len(judged)}")
    for start in range(0, len(todo), args.batch):
        batch = todo[start : start + args.batch]
        ids = {p["id"] for p in batch}
        try:
            reply = call(batch, args.model, args.effort)
        except Exception as error:  # noqa: BLE001 - every failure is logged with its sentence
            log(f"batch failed ids={len(ids)} first={batch[0]['id']} error={error}")
            continue
        with (HERE / "replies.jsonl").open("a") as out:
            out.write(json.dumps({"ids": sorted(ids), "model": args.model, "effort": args.effort,
                                  "result": reply.get("result"), "usage": reply.get("usage"),
                                  "modelUsage": reply.get("modelUsage")}, ensure_ascii=False) + "\n")
        verdicts, problems = parse(reply.get("result") or "", ids)
        with (HERE / "verdicts.jsonl").open("a") as out:
            for verdict in verdicts:
                out.write(json.dumps(verdict, ensure_ascii=False) + "\n")
        usage = reply.get("usage") or {}
        tokens_in = sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                                   "cache_read_input_tokens"))
        log(f"batch ok judged={len(verdicts)}/{len(ids)} in={tokens_in} out={usage.get('output_tokens')}")
        for problem in problems + [f"no verdict: {i}" for i in sorted(ids - {v['id'] for v in verdicts})]:
            log(f"  {problem}")


if __name__ == "__main__":
    main()
