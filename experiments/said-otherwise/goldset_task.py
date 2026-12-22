"""The listening task in goldset, the owner's labelling server and tablet app: does each take say its text?

    export GOLDSET=<path to goldset>/bin/goldset      # or put goldset's bin/ on PATH
    .venv/bin/python experiments/said-otherwise/goldset_task.py build   # the task folder, under out/
    .venv/bin/python experiments/said-otherwise/goldset_task.py push    # build, then publish
    .venv/bin/python experiments/said-otherwise/goldset_task.py pull    # labels -> results/labels.json

The cards are what `measure.py` wrote to `results/firings.jsonl` at its loose cell, in the languages the
owner can judge by ear (`LISTENER`), less any clip already judged in `take-verification/`, plus random
controls each rule passed (`CONTROLS` per rule and language), shuffled together so a card never says
why it is there. Languages the owner cannot judge are refereed by a stronger Whisper instead
(`referee.py`). One card more is the «F you!» take, which survives only inside the loop render made
before it was recorded again: the window around it is cut out (`FAULT_WINDOW`).

Each card plays its take — converted to loudness-matched AAC under `out/goldset/…/data/`, since Safari
on the iPad does not play every Ogg or FLAC, and named by a digest of the source — and shows the text
asked for; Whisper's transcript appears once the card is answered. The answer is
`{verdict, faults, note, plays}`: `right`, `retake` (wrong, record it again), `keep` (wrong, but keep
it: a laugh in place of a word) or `unsure`.

`pull` copies the full log to `results/goldset-labels.jsonl` and the latest answer per card to
`results/labels.json` (`{card: {verdict, faults, note}}`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import measure  # noqa: E402

TASK_ID = "acervo-said-otherwise"
OUT = HERE / "out" / "goldset"
TASK = OUT / TASK_ID
LABELS = OUT / "labels"
UI = HERE / "goldset_ui"
RESULTS = HERE / "results"
VERIFY_OUT = ROOT / "experiments" / "take-verification" / "out"

LISTENER = {"en", "es", "ru", "de", "fr", "it"}
NAMES = {"en": "English", "es": "Spanish", "ru": "Russian", "de": "German", "fr": "French", "it": "Italian"}
CONTROLS = 12
SEED = 20261222
FAULT_RENDER = ROOT / "data" / "starter" / "showcase-run" / "lexibeat-out" / "loops" / "a1cf9ae3c8604e46b085bcf50acfc4bb.mp3"
FAULT_WINDOW = (176.5, 191.0)    # seconds: kızgın, *angry* (take 0), kızgın


def _goldset() -> str:
    found = os.environ.get("GOLDSET") or shutil.which("goldset")
    if not found:
        sys.exit("goldset is not found: set GOLDSET to the path of goldset's bin/goldset, "
                 "or put that directory on PATH.")
    return found


def _source(row: dict[str, Any]) -> Path | None:
    """The take's own file."""
    if row.get("path"):
        return ROOT / row["path"]
    if row["key"].startswith("take/"):
        manifest = _manifest()
        entry = manifest.get(row["key"].split("/", 1)[1])
        return VERIFY_OUT / entry["path"] if entry else None
    return None


_manifest_cache: dict[str, dict] | None = None


def _manifest() -> dict[str, dict]:
    global _manifest_cache
    if _manifest_cache is None:
        _manifest_cache = {}
        for line in (VERIFY_OUT / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            if entry["kind"] == "take":
                _manifest_cache[entry["id"]] = entry
    return _manifest_cache


def _kind(row: dict[str, Any]) -> str:
    if row["key"].startswith("word/"):
        return "Word" if row.get("target") == "lexeme" else "Example"
    return "Loop line"


def cards() -> list[dict[str, Any]]:
    """The rows to listen to: firings and controls in the listener's languages, unjudged."""
    firings = [json.loads(line) for line in (RESULTS / "firings.jsonl").read_text(encoding="utf-8").splitlines()]
    chosen: dict[str, dict] = {}
    for row in firings:
        if measure.primary(row["lang"]) in LISTENER and not row.get("verdict") and row["source"] != "known":
            chosen.setdefault(row["key"], row)
    fired = {row["key"] for row in firings}
    rng = random.Random(SEED)
    loops = [row for row in measure.loop_rows() if row["source"] != "known"]
    words = [row for row in measure.word_rows() if row["source"] != "known"]
    for rule, pool in (("unheard", loops), ("changed", words)):
        for lang in sorted({measure.primary(row["lang"]) for row in pool} & LISTENER):
            passed = [row for row in pool if measure.primary(row["lang"]) == lang and row["key"] not in fired
                      and not row.get("verdict")]
            for row in rng.sample(passed, min(CONTROLS, len(passed))):
                chosen.setdefault(row["key"], {**row, "rule": "control"})
    return list(chosen.values())


def _convert(source: Path, target: Path, window: tuple[float, float] | None = None) -> None:
    if target.exists():
        return
    command = ["ffmpeg", "-v", "error", "-y"]
    if window:
        command += ["-ss", str(window[0]), "-to", str(window[1])]
    command += ["-i", str(source), "-af", "loudnorm=I=-18:TP=-2", "-ac", "1", "-ar", "44100",
                "-c:a", "aac", "-b:a", "96k", str(target)]
    subprocess.run(command, check=True)


def build(task: Path = TASK) -> list[dict[str, Any]]:
    data = task / "data"
    data.mkdir(parents=True, exist_ok=True)
    items = []
    for row in cards():
        source = _source(row)
        if source is None or not source.exists():
            print(f"no audio for {row['key']}, left out", file=sys.stderr)
            continue
        digest = hashlib.sha256(source.read_bytes()).hexdigest()[:16]
        audio = f"data/{digest}.m4a"
        _convert(source, task / audio)
        lang = measure.primary(row["lang"])
        items.append({"id": row["key"], "lang": lang, "language": NAMES[lang], "kind": _kind(row),
                      "text": row["text"], "heard": row["heard"], "audio": audio})
    digest = hashlib.sha256(FAULT_RENDER.read_bytes() + repr(FAULT_WINDOW).encode()).hexdigest()[:16]
    audio = f"data/fault-{digest}.m4a"
    _convert(FAULT_RENDER, task / audio, FAULT_WINDOW)
    items.append({"id": "fault/angry", "lang": "en", "language": "English", "kind": "Loop line (inside the loop)",
                  "text": "angry", "heard": "F you!", "audio": audio,
                  "context": "Cut from the loop: «kızgın», then the English line, then «kızgın» again."})
    random.Random(SEED).shuffle(items)
    with (task / "items.jsonl").open("w", encoding="utf-8") as out:
        for item in items:
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
    meta = {"id": TASK_ID, "title": "Acervo · does the take say its text?",
            "description": "Listen to each recording and say whether it says the text shown: loop lines, "
                           "and words and examples of the starters.",
            "source_repo": "acervo-llm-dictionary", "state": "active", "order": "file",
            "progress_by": "language", "created": "2026-12-22"}
    (task / "task.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ui = task / "ui"
    if ui.exists():
        shutil.rmtree(ui)
    shutil.copytree(UI, ui)
    wanted = {task / item["audio"] for item in items}
    for path in data.iterdir():
        if path not in wanted:
            path.unlink()
    print(f"{len(items)} cards in {task.relative_to(ROOT)}")
    return items


def push() -> None:
    build()
    subprocess.run([_goldset(), "push", str(TASK)], check=True)


def pull() -> None:
    LABELS.mkdir(parents=True, exist_ok=True)
    subprocess.run([_goldset(), "pull", TASK_ID, "--to", str(LABELS)], check=True)
    shutil.copyfile(LABELS / f"{TASK_ID}.jsonl", RESULTS / "goldset-labels.jsonl")
    latest = json.loads((LABELS / f"{TASK_ID}.latest.json").read_text(encoding="utf-8"))
    answers = {item: {key: event["value"].get(key) for key in ("verdict", "faults", "note") if event["value"].get(key)}
               for item, event in sorted(latest.items()) if event.get("status") == "done"}
    (RESULTS / "labels.json").write_text(json.dumps(answers, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(answers)} answers in results/labels.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=("build", "push", "pull"))
    args = parser.parse_args(argv)
    {"build": build, "push": push, "pull": pull}[args.command]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
