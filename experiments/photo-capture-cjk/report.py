"""Write what may be published from the private runs: `report.md`, scores only, and `shared-look-ups.jsonl`.

    .venv/bin/python experiments/photo-capture-cjk/report.py

Reads the runs named below from `private/`. No text of a private photo is written, not a word of it: its rows are
counted into its group and its own line of numbers. The look-ups' replies are kept for the shared photos alone.
"""

from __future__ import annotations

import collections
import json

from common import HERE, PRIVATE, photos
from look_up import key, right
from score import KINDS, share

SCORES = {"before": "Before, asked in the page's own language", "after_own": "After, asked in the page's own language",
          "after_mixed": "After, asked in five languages at once"}
LOOK_UPS = {"before_a": "before", "after_a": "after_own", "after_b": "after_own"}


def main() -> None:
    shared = {photo.name for photo in photos() if photo.shared}
    scores = {run: json.loads((PRIVATE / "scores" / f"{run}.json").read_text(encoding="utf-8")) for run in SCORES}
    replies = {run: {one["key"]: one for one in map(json.loads, (PRIVATE / "look-ups" / f"{run}.jsonl")
                                                    .read_text(encoding="utf-8").splitlines())} for run in LOOK_UPS}
    lines = ["# Photos of Chinese, Japanese and Korean: the scores", "", "Written by `report.py`. The method is in "
             "[`README.md`](README.md).", "", "## The tap's word and its sentence", ""]
    for run, title in SCORES.items():
        for per in ("group", "photo"):
            lines += [f"### {title}, by {per}", "",
                      f"| {per} | taps | " + " | ".join(KINDS) + " | sentence right |",
                      "| --- |" + " ---: |" * (len(KINDS) + 2)]
            for name, rows in grouped(scores[run], per).items():
                cuts = collections.Counter(row["cut"] for row in rows)
                whole = [row["right"] for row in rows if row["whole"]]
                lines.append(f"| {name} | {len(rows)} | " + " | ".join(str(cuts[kind]) for kind in KINDS)
                             + f" | {share(whole)} of {len(whole)} |")
            lines.append("")
    lines += ["## The quick look-up answers with the right word", "",
              "| group | taps | " + " | ".join(LOOK_UPS) + " |", "| --- |" + " ---: |" * (len(LOOK_UPS) + 1)]
    for name, rows in grouped(scores["after_own"], "group").items():
        cells = [share([right(row, replies[run]) for row in grouped(scores[scored], "group")[name]])
                 for run, scored in LOOK_UPS.items()]
        lines.append(f"| {name} | {len(rows)} | " + " | ".join(cells) + " |")
    (HERE / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    with (HERE / "shared-look-ups.jsonl").open("w", encoding="utf-8") as file:
        for run, scored in LOOK_UPS.items():
            for row in scores[scored]:
                if row["photo"] in shared and row["selection"]:
                    answer = (replies[run].get(key(row)) or {}).get("answer") or {}
                    file.write(json.dumps({"run": run, "tap": row["id"], "accept": row["accept"], "selected": row["selected"],
                                           "headword": answer.get("headword"), "lemma": answer.get("lemma"),
                                           "gloss": answer.get("gloss"), "right": right(row, replies[run])},
                                          ensure_ascii=False) + "\n")


def grouped(rows: list[dict], per: str) -> dict[str, list[dict]]:
    found = collections.defaultdict(list)
    for row in rows:
        found[row["photo"] if per == "photo" else f"{row['language']} {row['kind']}"].append(row)
    return found


if __name__ == "__main__":
    main()
