"""Word lists for one prompt change: words whose starter first draft had a kind of mistake, and words that had none.

    .venv/bin/python experiments/article-benchmark/lists.py

Writes `lists/<change>.json` in the shape of `words.json`, for `bench.py --words`. `HAD` words had a
severity-3 fault of the change's kinds in the first judge's reading of the starters
(`compose-judge/runs/full/faults.jsonl`); `CLEAN` words had no fault of those kinds at any severity.
Both are spread over the vocabularies in turn and drawn with a fixed seed; the test's own words and
the judge's calibration words are left out, so a list never overlaps the 200 the models are ranked on.
"""

from __future__ import annotations

import collections
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts" / "starter"))

import build  # noqa: E402  (scripts/starter/build.py)

FAULTS = HERE.parent / "compose-judge" / "runs" / "full" / "faults.jsonl"
SEED = 20261224
HAD, CLEAN = 60, 30
CHANGES = {
    "notes": {"note.false"},
    "missing-meanings": {"sense.missing"},
    "right-word": {"sense.wrong", "example.wrong-sense", "example.missing-word"},
}


def spread(rows: list[dict], n: int, rng: random.Random) -> list[dict]:
    """`n` rows taking each vocabulary in turn, so no language fills a list."""
    by_vocabulary: dict[str, list[dict]] = collections.defaultdict(list)
    for row in rows:
        by_vocabulary[row["vocabulary"]].append(row)
    for group in by_vocabulary.values():
        rng.shuffle(group)
    chosen: list[dict] = []
    while len(chosen) < n and any(by_vocabulary.values()):
        for vocabulary in sorted(by_vocabulary):
            if by_vocabulary[vocabulary] and len(chosen) < n:
                chosen.append(by_vocabulary[vocabulary].pop())
    return chosen


def main() -> int:
    used = {r["id"] for name in ("words.json", "calibration.json") for r in json.loads((HERE / name).read_text("utf-8"))}
    judged = [json.loads(line) for line in FAULTS.read_text("utf-8").splitlines() if line.strip()]
    stored = {}
    for vocabulary in {row["vocabulary"] for row in judged}:
        for word in build.read_json(build.OUT / vocabulary / "words.json")["words"]:
            stored[f"{vocabulary}/{word['key']}"] = {"id": f"{vocabulary}/{word['key']}", "vocabulary": vocabulary,
                                                     "key": word["key"], **{k: word[k] for k in ("headword", "lemma", "pos")}}
    (HERE / "lists").mkdir(exist_ok=True)
    for change, kinds in CHANGES.items():
        rng = random.Random(f"{SEED}:{change}")
        had, clean = [], []
        for row in judged:
            if row["id"] in used or row["id"] not in stored:
                continue
            mine = [f for f in row["faults"] if f["category"] in kinds]
            if any(f["severity"] >= 3 for f in mine):
                had.append(stored[row["id"]])
            elif not mine:
                clean.append(stored[row["id"]])
        chosen = [{**w, "had": True} for w in spread(had, HAD, rng)] + [{**w, "had": False} for w in spread(clean, CLEAN, rng)]
        rng.shuffle(chosen)
        path = HERE / "lists" / f"{change}.json"
        path.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in chosen) + "\n]\n", encoding="utf-8")
        print(f"{path.name}: {sum(w['had'] for w in chosen)} had it (of {len(had)}), "
              f"{sum(not w['had'] for w in chosen)} did not (of {len(clean)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
