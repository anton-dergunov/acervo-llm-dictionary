"""Whisper base hears every directed loop take the starters' run cached, once, for `measure.py`.

    nice -n 15 .venv/bin/python experiments/said-otherwise/transcribe.py [--limit 50]

The starters' loops were made by a local server (`scripts/starter/make_showcase.py`), whose call log
names each take it recorded — text, language, direction, take, voice, size — but carries a transcript
only for a take that leaked its direction. So the takes are heard again here, by the engine the server
ships (`acervo.hearing.ear.WhisperEar` from `models/hearing.json`: base, int8, four threads, greedy,
told the language), so what is measured is what would run.

A `pronounce-take outcome … result=recorded` line (or `leaked-kept`, `leaked-twice`: the take kept
after a leak) joins the cached file of exactly its size written in that second or the one before, the
rule `make_showcase.take_files` uses; the files are indexed once. A line with no file (dropped by a
`--retake`, or replaced) or more than one is skipped and counted. Undirected takes are left out: the
check runs only on a take sent a direction.

Writes `results/starter-loops-base.jsonl`, one line per file, resumable (a file already there is
skipped). The take files themselves stay where they are; `key` is the first sixteen hex of the file's
name, which is the take cache's digest.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "starter"))

from make_showcase import take_fields  # noqa: E402

RUN = ROOT / "data" / "starter" / "showcase-run" / "server"
OUT = HERE / "results" / "starter-loops-base.jsonl"
KEPT = {"recorded", "leaked-kept", "leaked-twice"}
MEASURED_UNTIL = "2026-12-22 19:00:00"      # the lines recorded again after it are after.py's


def stamp(seconds: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(seconds))


def takes() -> tuple[list[dict], Counter]:
    """Each directed take kept, with its file, and what could not be joined."""
    files: dict[tuple[int, str], list[Path]] = {}
    for path in (RUN / "takes").glob("*/*/*"):
        if path.is_file():
            info = path.stat()
            files.setdefault((info.st_size, stamp(info.st_mtime)), []).append(path)
    lines: list[str] = []
    for path in sorted(RUN.glob("model-calls.log*")):
        lines += path.read_text(encoding="utf-8", errors="replace").splitlines()
    found: dict[Path, dict] = {}
    skipped: Counter = Counter()
    for line in lines:
        fields = take_fields(line)
        if not fields or fields.get("result") not in KEPT or fields.get("style") != "sent":
            continue
        if fields["at"] >= MEASURED_UNTIL:
            continue
        size = int(fields.get("bytes") or -1)
        when = time.mktime(time.strptime(fields["at"], "%Y-%m-%d %H:%M:%S"))
        matches = files.get((size, fields["at"]), []) + files.get((size, stamp(when - 1)), [])
        if not matches:
            skipped["no file"] += 1
            continue
        if len(matches) > 1:
            skipped["ambiguous"] += 1
            continue
        found[matches[0]] = {
            "key": matches[0].name[:16], "lang": fields.get("lang", ""), "text": fields.get("text", ""),
            "direction": fields.get("emotion", ""), "take": int(fields.get("take", 0)),
            "pair": fields.get("pair", ""), "voice": fields.get("voice", ""), "result": fields["result"],
            "recorded": fields["at"], "path": str(matches[0].relative_to(ROOT)),
        }
    return list(found.values()), skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args(argv)
    rows, skipped = takes()
    print(f"{len(rows)} directed takes joined to a file; skipped: {dict(skipped)}", flush=True)
    done = set()
    if OUT.exists():
        done = {json.loads(line)["key"] for line in OUT.read_text(encoding="utf-8").splitlines() if line}
    todo = [row for row in rows if row["key"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(done)} already heard, {len(todo)} to hear", flush=True)

    from acervo.hearing.ear import WhisperEar, load_pin
    ear = WhisperEar(load_pin())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with OUT.open("a", encoding="utf-8") as out:
        for number, row in enumerate(todo, 1):
            primary = row["lang"].split("-")[0].lower()
            try:
                heard = ear.hear((ROOT / row["path"]).read_bytes(), primary)
            except Exception as failure:  # noqa: BLE001 — recorded, and the run goes on
                row = {**row, "heard": None, "error": f"{type(failure).__name__}: {failure}"}
            else:
                row = {**row, "heard": heard}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            if number % 200 == 0:
                rate = (time.monotonic() - started) / number
                print(f"{number}/{len(todo)} heard, {rate:.2f} s each, "
                      f"~{rate * (len(todo) - number) / 60:.0f} min left", flush=True)
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
