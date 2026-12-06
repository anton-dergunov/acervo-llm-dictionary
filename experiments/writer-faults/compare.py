"""Faults per output, by arm, against the baseline: the headline of a round.

    .venv/bin/python experiments/writer-faults/compare.py dev-pro --run dev [--against baseline]

Reads one judgment (`judged/<name>/faults.jsonl`) and the generation records under `runs/<run>/`. For
each arm it reports, per writer: usable replies, outputs judged, faults per output (all, severity 3),
and the difference from the baseline with a 95% paired bootstrap interval over the inputs both arms
answered (each input's faults averaged over its samples). The noise floor is the same difference
between the baseline's own two samples (s0 against s1): a difference inside it is not a result.
Faults per category follow, per arm and writer. `--out` writes the report as JSON.
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import RUNS, family, jsonl  # noqa: E402

JUDGED = HERE / "judged"


def records(run: str) -> list[dict]:
    out = []
    for path in sorted((RUNS / run).rglob("*--s*.json")):
        rec = json.loads(path.read_text())
        arm, model = rec["arm"], rec["model"]
        key = f"{run}/{arm}/{model}/{rec['input']}--s{rec['sample']}"   # as judge.py keys it
        out.append({"key": key, "arm": arm, "model": model, "input": rec["input"], "writer": rec["writer"],
                    "split": rec["split"],
                    "sample": rec["sample"], "usable": rec["check"]["usable"]})
    return out


def bootstrap(pairs: list[tuple[float, float]], n: int = 4000, seed: int = 0) -> tuple[float, float, float]:
    """Mean of (b - a) over inputs, with a 95% interval by resampling inputs."""
    if not pairs:
        return (float("nan"),) * 3
    diffs = [b - a for a, b in pairs]
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(n))
    return sum(diffs) / len(diffs), means[int(0.025 * n)], means[int(0.975 * n)]


def per_input(rows: list[dict], faults: dict[str, list], severe: bool = False) -> dict[str, float]:
    """Each input's faults per output, averaged over its judged samples."""
    acc: dict[str, list[int]] = collections.defaultdict(list)
    for r in rows:
        if r["key"] in faults:
            fs = faults[r["key"]]
            acc[r["input"]].append(sum(1 for f in fs if not severe or f["severity"] >= 3))
    return {k: sum(v) / len(v) for k, v in acc.items()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--run", required=True)
    parser.add_argument("--against", default="baseline")
    parser.add_argument("--model", help="only this generation model")
    parser.add_argument("--split", action="append", help="only these splits")
    parser.add_argument("--sample", type=int, action="append", help="only these samples (the noise floor needs 0 and 1)")
    parser.add_argument("--out")
    args = parser.parse_args()
    answers = jsonl(JUDGED / args.name / "faults.jsonl")
    faults = {r["key"]: r["faults"] for r in answers}
    stories = {r["key"]: r.get("is_story") for r in answers}
    recs = [r for r in records(args.run) if (not args.model or r["model"] == args.model)
            and (not args.split or r["split"] in args.split) and (args.sample is None or r["sample"] in args.sample)]
    arms = sorted({r["arm"] for r in recs}, key=lambda a: (a != args.against, a))
    report: dict = {"judgment": args.name, "run": args.run, "arms": {}}
    print(f"judgment {args.name}, run {args.run}: faults per output (sev3 in brackets); "
          f"Δ against {args.against}, 95% paired bootstrap over inputs\n")
    for writer in ("story", "loop"):
        base_rows = [r for r in recs if r["arm"] == args.against and r["writer"] == writer]
        base = per_input(base_rows, faults)
        # Noise floor: the baseline's sample 0 against its sample 1.
        s0 = per_input([r for r in base_rows if r["sample"] == 0], faults)
        s1 = per_input([r for r in base_rows if r["sample"] == 1], faults)
        noise = bootstrap([(s0[k], s1[k]) for k in s0 if k in s1])
        print(f"== {writer}  (noise floor, {args.against} s1 − s0: {noise[0]:+.2f} [{noise[1]:+.2f}, {noise[2]:+.2f}])")
        for arm in arms:
            rows = [r for r in recs if r["arm"] == arm and r["writer"] == writer]
            if not rows:
                continue
            judged = [r for r in rows if r["key"] in faults]
            total = sum(len(faults[r["key"]]) for r in judged)
            sev3 = sum(1 for r in judged for f in faults[r["key"]] if f["severity"] >= 3)
            mine = per_input(rows, faults)
            delta = bootstrap([(base[k], mine[k]) for k in mine if k in base]) if arm != args.against else None
            usable = sum(r["usable"] for r in rows)
            line = (f"  {arm:12} usable {usable}/{len(rows)}  judged {len(judged):3}  "
                    f"faults/output {total / max(1, len(judged)):.2f} [{sev3 / max(1, len(judged)):.2f}]")
            if delta:
                line += f"  Δ {delta[0]:+.2f} [{delta[1]:+.2f}, {delta[2]:+.2f}]"
            n = max(1, len(judged))
            language = sum(family(f["category"]) == "language" for r in judged for f in faults[r["key"]])
            clean = sum(not any(family(f["category"]) == "language" for f in faults[r["key"]]) for r in judged)
            line += f"\n  {'':12} language {language / n:.2f}  craft {(total - language) / n:.2f}  " \
                    f"no language fault {clean}/{len(judged)}"
            told = [stories.get(r["key"]) for r in judged if stories.get(r["key"]) is not None]
            if writer == "loop" and told:
                line += f"  is a story {sum(told)}/{len(told)}"
            print(line)
            cats = collections.Counter(f["category"] for r in judged for f in faults[r["key"]])
            report["arms"].setdefault(arm, {})[writer] = {
                "usable": usable, "outputs": len(rows), "judged": len(judged),
                "faults_per_output": round(total / max(1, len(judged)), 3),
                "language_per_output": round(language / n, 3), "craft_per_output": round((total - language) / n, 3),
                "no_language_fault": clean, "is_story": [sum(told), len(told)] if writer == "loop" and told else None,
                "sev3_per_output": round(sev3 / max(1, len(judged)), 3),
                "delta": None if not delta else [round(x, 3) for x in delta],
                "categories": dict(cats.most_common())}
        report.setdefault("noise", {})[writer] = [round(x, 3) for x in noise]
        print()
    print("== faults by category (per output); language faults first")
    cats = sorted({c for a in report["arms"].values() for w in a.values() for c in w["categories"]})
    for writer in ("story", "loop"):
        present = [a for a in arms if writer in report["arms"].get(a, {})]
        print(f"  {writer:18}" + "".join(f"{a:>12}" for a in present))
        for c in sorted(cats, key=lambda c: (family(c) != "language", c)):
            vals = [report["arms"][a][writer]["categories"].get(c, 0) / max(1, report["arms"][a][writer]["judged"])
                    for a in present]
            if any(vals):
                print(f"  {c:18}" + "".join(f"{v:12.2f}" for v in vals))
        print()
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
