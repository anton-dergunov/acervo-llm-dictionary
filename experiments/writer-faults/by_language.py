"""Faults per output, language by language, from judgments already made (no calls).

    .venv/bin/python experiments/writer-faults/by_language.py originals [--judgment cal-pro-high-r2]
    .venv/bin/python experiments/writer-faults/by_language.py run dev-pro --run dev [--model M] [--arm A ...]
    .venv/bin/python experiments/writer-faults/by_language.py run final-sonnet --run final --split heldout-b \
        --sample 0 --by model

`originals`: the outputs the starter review corrected (`baseline.jsonl`). For each language, the
review's corrections per output (lines the writer wrote; an "its translation" correction follows a
corrected line and is left out) beside the judge's faults per output on the same texts.

`run`: one judgment of one run. For each language and arm (or generation model, `--by model`, arms
pooled), the faults per judged output.

A cell reads `total (language / craft)` (`common.family`), then `n` = outputs it averages. With two
to five outputs a cell, one language's number is an anecdote; a column's mean is the measurement.
`--out` writes the table as markdown.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import EXP, family, jsonl  # noqa: E402
from compare import JUDGED, records  # noqa: E402

WRITERS = ("story", "loop")
MODEL_ORDER = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-3.1-pro-preview"]


def lang(output_id: str) -> str:
    return output_id.split("/", 1)[0]


def cell(faults: list[list[dict]]) -> str:
    """`total (language / craft)` per output over a list of outputs' faults; blank when there are none."""
    if not faults:
        return ""
    n = len(faults)
    language = sum(family(f["category"]) == "language" for fs in faults for f in fs) / n
    total = sum(len(fs) for fs in faults) / n
    return f"{total:.1f} ({language:.1f} / {total - language:.1f})"


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def originals(judgment: str) -> str:
    writers = {e["id"]: e["writer"] for e in jsonl(EXP / "inputs.jsonl")}
    writer_of = {r["id"]: writers[r["id"]] for r in jsonl(EXP / "baseline.jsonl")}
    review: dict[tuple[str, str], list[list[dict]]] = collections.defaultdict(list)
    labels = json.loads((EXP / "corrections-labelled.json").read_text())
    per_output: dict[str, list[dict]] = {oid: [] for oid in writer_of}
    for index, row in enumerate(jsonl(EXP / "corrections.jsonl")):
        if row["where"] != "writer" or row["why"].strip().lower() == "its translation":
            continue
        per_output[row["id"]].append({"category": labels.get(str(index), "other")})
    for oid, fs in per_output.items():
        review[(lang(oid), writer_of[oid])].append(fs)
    judged: dict[tuple[str, str], list[list[dict]]] = collections.defaultdict(list)
    for row in jsonl(JUDGED / judgment / "faults.jsonl"):
        if row["key"].startswith("baseline:"):
            oid = row["key"].split(":", 1)[1]
            judged[(lang(oid), writer_of[oid])].append(row["faults"])
    langs = sorted({lang(oid) for oid in writer_of})
    header = ["language"] + [f"{who} {w}" for w in WRITERS for who in ("review", "judge")] + ["n story/loop"]
    rows = []
    for one in langs + ["**all**"]:
        pick = (lambda d, w: d[(one, w)]) if one != "**all**" else \
            (lambda d, w: [fs for (_, ww), v in d.items() if ww == w for fs in v])
        rows.append([one] + [cell(pick(d, w)) for w in WRITERS for d in (review, judged)]
                    + [f"{len(pick(review, 'story'))}/{len(pick(review, 'loop'))}"])
    return (f"Originals (`baseline.jsonl`): review corrections against judge `{judgment}`, per output, "
            f"`total (language / craft)`\n\n" + table(header, rows))


def run(judgment: str, run_name: str, model: str | None, arms: list[str] | None, by: str = "arm",
        split: list[str] | None = None, sample: list[int] | None = None) -> str:
    faults = {r["key"]: r["faults"] for r in jsonl(JUDGED / judgment / "faults.jsonl")}
    recs = [r for r in records(run_name) if r["key"] in faults and (not model or r["model"] == model)
            and (not arms or r["arm"] in arms) and (not split or r["split"] in split)
            and (sample is None or r["sample"] in sample)]
    order = MODEL_ORDER if by == "model" else ["baseline"]
    arm_names = sorted({r[by] for r in recs}, key=lambda a: (order.index(a) if a in order else len(order), a))
    acc: dict[tuple[str, str, str], list[list[dict]]] = collections.defaultdict(list)
    for r in recs:
        acc[(lang(r["input"]), r[by], r["writer"])].append(faults[r["key"]])
    langs = sorted({lang(r["input"]) for r in recs})
    header = ["language"] + [f"{a} {w}" for w in WRITERS for a in arm_names]
    rows = []
    for one in langs + ["**all**"]:
        row = [one]
        for w in WRITERS:
            for a in arm_names:
                got = acc[(one, a, w)] if one != "**all**" else \
                    [fs for (_, aa, ww), v in acc.items() if aa == a and ww == w for fs in v]
                row.append(cell(got) + (f" n{len(got)}" if got else ""))
        rows.append(row)
    title = f"Judgment `{judgment}`, run `{run_name}`" + (f", {model}" if model else "")
    return f"{title}: faults per output, `total (language / craft)`, n outputs\n\n" + table(header, rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    o = sub.add_parser("originals")
    o.add_argument("--judgment", default="cal-pro-high-r2")
    r = sub.add_parser("run")
    r.add_argument("judgment")
    r.add_argument("--run", required=True)
    r.add_argument("--model")
    r.add_argument("--arm", action="append")
    r.add_argument("--by", choices=("arm", "model"), default="arm", help="one column per arm, or per model")
    r.add_argument("--split", action="append")
    r.add_argument("--sample", type=int, action="append")
    for p in (o, r):
        p.add_argument("--out")
    args = parser.parse_args()
    text = originals(args.judgment) if args.mode == "originals" else run(args.judgment, args.run, args.model, args.arm,
                                                                         args.by, args.split, args.sample)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
