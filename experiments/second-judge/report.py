"""Summarise the second judge's verdicts: counts per verdict, category and vocabulary, and every disagreement.

    cd experiments/second-judge
    ../../.venv/bin/python report.py            # summary and one line per disagreement
    ../../.venv/bin/python report.py --full     # the disagreements with their original and corrected parts

Each vocabulary contributed 10 claims however many it has, so the overall rate is also given
weighted by each vocabulary's share of the 2,565 non-IPA severity-3 claims.
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import sample

HERE = Path(__file__).resolve().parent
ORDER = ["right", "not_true", "fixed_wrongly", "unsure"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    packets = {json.loads(l)["id"]: json.loads(l) for l in (HERE / "packets.jsonl").open()}
    verdicts = [json.loads(l) for l in (HERE / "verdicts.jsonl").open()]

    results = json.loads(sample.RESULTS.read_text())
    population = collections.Counter(
        key.split("/")[0] for key, v in results.items() if v.get("corrected")
        for f in v.get("faults") or [] if f.get("severity") == 3 and not sample.is_ipa(f.get("category", "")))

    def row(name: str, counter: collections.Counter) -> str:
        n = sum(counter.values())
        off = n - counter["right"]
        return f"  {name:22} n={n:3}  " + "  ".join(f"{v}={counter[v]}" for v in ORDER) + f"  disagree={off / n:.0%}"

    every = collections.Counter(v["verdict"] for v in verdicts)
    print(row("all", every))
    by_vocab = collections.defaultdict(collections.Counter)
    by_category = collections.defaultdict(collections.Counter)
    for v in verdicts:
        p = packets[v["id"]]
        by_vocab[p["language"]][v["verdict"]] += 1
        by_category[p["category"]][v["verdict"]] += 1
    total = sum(population.values())
    for verdict in ORDER[1:]:
        weighted = sum(population[l] / total * c[verdict] / sum(c.values()) for l, c in by_vocab.items())
        print(f"  weighted {verdict}: {weighted:.1%} (~{weighted * total:.0f} of {total} claims)")
    print("\nby category")
    for category, c in sorted(by_category.items(), key=lambda kv: -sum(kv[1].values())):
        print(row(category, c))
    print("\nby vocabulary")
    for vocab, c in sorted(by_vocab.items()):
        print(row(vocab, c))
    print("\ndisagreements")
    for v in verdicts:
        if v["verdict"] == "right":
            continue
        p = packets[v["id"]]
        print(f"[{v['verdict']}] {p['id']} {p['headword']} {p['category']}\n  claim: {p['claim']}\n  J2: {v['reason']}"
              + (f"\n  fix: {v['fix']}" if v.get("fix") else ""))
        if args.full:
            print("  original:", json.dumps(p["original"], ensure_ascii=False)[:400])
            print("  corrected:", json.dumps(p["corrected"], ensure_ascii=False)[:400])


if __name__ == "__main__":
    main()
