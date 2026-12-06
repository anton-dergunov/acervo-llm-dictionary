"""Does the judge find what the review found? Recall of the review's corrections, and what it adds.

    .venv/bin/python experiments/writer-faults/calibrate.py cal-high [--extras 40] [--like other-judgment]

Only the outputs the judgment covers count. A correction (a `writer` line of `corrections.jsonl`) is
found when some fault's quote overlaps its faulty line: one contains the other, or they share a run of
at least half the shorter one's characters. A fault overlapping no correction is an *extra*: either a
fault the review missed or a false alarm, which only reading it decides; `--extras N` writes N of them,
drawn evenly, to `judged/<name>/extras.md` for that reading.

Recall is reported overall, by writer and by the correction's category (`corrections-labelled.json`).
Two kinds of correction are counted differently. One whose whole reason is "its translation" follows
a corrected line and is not a fault of its own, so it is left out. One of a whole text's faults
(`WHOLE`: story_shape, ending, narrator), where the review rewrote line after line, is found when the
judge names a fault of that kind anywhere in the output.
"""

from __future__ import annotations

import argparse
import collections
import difflib
import json
import random
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import EXP, jsonl  # noqa: E402

JUDGED = HERE / "judged"
# Faults of a whole text, matched by kind within the output rather than by quote.
WHOLE = {"story_shape", "ending", "narrator"}


def norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).casefold()
    return re.sub(r"[\s\"'«»“”„‘’`.,!?;:¡¿()\[\]—–\-…。，、！？：；「」『』]+", " ", text).strip()


def overlaps(quote: str, line: str) -> bool:
    a, b = norm(quote), norm(line)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    match = difflib.SequenceMatcher(None, a, b, autojunk=False).find_longest_match(0, len(a), 0, len(b))
    return match.size >= max(4, 0.5 * min(len(a), len(b)))


def score(name: str, extras: int = 0, like: str | None = None) -> dict:
    answers = {row["key"]: row for row in jsonl(JUDGED / name / "faults.jsonl")}
    if like:   # only the outputs another judgment holds, so two judges are scored on the same texts
        theirs = {row["key"] for row in jsonl(JUDGED / like / "faults.jsonl")}
        answers = {k: v for k, v in answers.items() if k in theirs}
    judged = {key.split(":", 1)[1] for key in answers if key.startswith("baseline:")}
    rows = jsonl(EXP / "corrections.jsonl")
    labels_path = EXP / "corrections-labelled.json"
    labels = json.loads(labels_path.read_text()) if labels_path.exists() else {}
    found = collections.Counter()
    total = collections.Counter()
    used_faults: set[tuple[str, int]] = set()
    for index, row in enumerate(rows):
        if row["where"] != "writer" or row["id"] not in judged:
            continue
        category = labels.get(str(index), "unlabelled")
        if row["why"].strip().lower() == "its translation":
            continue   # follows a corrected line; not a fault of its own
        faults = answers[f"baseline:{row['id']}"]["faults"]
        hit = [i for i, f in enumerate(faults) if overlaps(f["quote"], row["from"])]
        if not hit and category in WHOLE:
            # A fault of the whole text: the review rewrote each line, the judge names it once.
            hit = [i for i, f in enumerate(faults) if f["category"] in WHOLE]
        used_faults.update((row["id"], i) for i in hit)
        for group in ("all", f"writer:{row['writer']}", f"category:{category}"):
            total[group] += 1
            found[group] += bool(hit)
    all_faults = [(key.split(":", 1)[1], i, f) for key, row in answers.items() if key.startswith("baseline:")
                  for i, f in enumerate(row["faults"])]
    extra = [(oid, f) for oid, i, f in all_faults if (oid, i) not in used_faults]
    by_cat = collections.Counter(f["category"] for _, f in extra)
    result = {"outputs": len(judged), "corrections": total["all"], "found": found["all"],
              "recall": round(found["all"] / max(1, total["all"]), 3), "faults": len(all_faults),
              "extras": len(extra),
              "groups": {g: f"{found[g]}/{total[g]} = {found[g] / total[g]:.2f}" for g in sorted(total)},
              "extra_categories": dict(by_cat.most_common())}
    if extras:
        chosen = random.Random(name).sample(extra, min(extras, len(extra)))
        lines = [f"# Extras of {name}: faults the review did not correct\n",
                 "Mark each: real (an error the review missed) / not (not an error) / unsure.\n"]
        for n, (oid, f) in enumerate(sorted(chosen, key=lambda x: x[0]), 1):
            lines.append(f"{n}. **{oid}** `{f['category']}` sev {f['severity']}: «{f['quote']}» — {f['why']}"
                         + (f" → «{f['fix']}»" if f.get("fix") else "") + "\n")
        (JUDGED / name / "extras.md").write_text("\n".join(lines), encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--extras", type=int, default=0)
    parser.add_argument("--like", help="score only the outputs this other judgment holds")
    args = parser.parse_args()
    result = score(args.name, args.extras, args.like)
    if args.like:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0
    (JUDGED / args.name / "calibration.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
