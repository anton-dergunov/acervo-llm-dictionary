"""What the arms chose, against what the judge says of it.

    P=.venv/bin/python; D=experiments/clip-selection
    $P $D/report.py                     # the working words, every arm that was run
    $P $D/report.py --test shipped new  # the test words: opened once, for these arms
    $P $D/report.py --show new gemini-3.8-flash [--against shipped]     # the clips themselves
    $P $D/report.py --save              # writes results.json

A meaning earns points by `config.json`: a good clip 1, a usable one 0.25, nothing 0, and anything else
(bad, or another meaning) -1. The word is the unit: the points of its meanings are averaged,
over the repeats too, and differences are paired by word with a 95% bootstrap interval. No model is asked.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from statistics import mean, median
from typing import Any

import judge
from common import CANDIDATES, HERE, RUNS, WORDS, clips_of, config, lines, read, save

MODELS = ("gemini-3.8-flash", "gemini-3.5-flash-lite")
RESULTS = HERE / "results.json"
#: Whether a clip in broken language counts as wrong. Planned so, and given up when the judge and the owner
#: did not agree on what is broken (README, "The language question").
GATE = config()["language_decides"]
TESTED = (("Spanish", ("test",), ("es",)), ("English", ("test",), ("en",)), ("Chinese", ("test",), ("zh",)),
          ("16 others", ("few",), None))


def value(found: Mapping[str, Any] | None, meaning: int, points: Mapping[str, float], gate: bool | None = None) -> str:
    """Which row of the points table a chosen clip falls in."""
    if found is None:
        raise SystemExit("a chosen clip was not judged: run judge.py first")
    gate = GATE if gate is None else gate
    if found["meaning"] != meaning or found["counts_as"] == "bad" or (gate and found["language"] == "broken"):
        return "other"
    return found["counts_as"]


class Test:
    def __init__(self, splits: Sequence[str], languages: Sequence[str] | None = None) -> None:
        self.points = config()["points"]
        self.words = {word["key"]: word for word in read(WORDS)["words"]
                      if word["split"] in splits and (not languages or word["language"] in languages)}
        self.clips = {key: rows for key, rows in clips_of(lines(CANDIDATES)).items() if key in self.words}
        self.judged = judge.verdicts()

    def runs(self, arm: str, model: str) -> list[dict[str, Any]]:
        return [row for row in lines(RUNS / arm / f"{model}.jsonl") if row["word"] in self.words]

    def has_good(self, key: str, meaning: int, first: int) -> bool:
        return any(value(self.judged[clip["id"]], meaning, self.points) == "good"
                   for clip in self.clips.get(key, [])[:first] if clip["id"] in self.judged)

    def by_word(self, arm: str, model: str, gate: bool | None = None,
                points: Mapping[str, float] | None = None) -> dict[str, float]:
        points, found = points or self.points, {}
        for row in self.runs(arm, model):
            took = {one["meaning"]: one["id"] for one in row["chosen"]}
            each = [points[value(self.judged.get(took[n]), n, points, gate)] if n in took else points["none"]
                    for n in (sense["number"] for sense in self.words[row["word"]]["article"]["senses"])]
            found.setdefault(row["word"], []).append(mean(each))
        return {key: mean(rows) for key, rows in found.items()}

    def summary(self, arm: str, model: str, first: int = 20) -> dict[str, Any] | None:
        rows = self.runs(arm, model)
        if not rows:
            return None
        kinds, shows, language, asked, possible, missed = Counter(), Counter(), Counter(), 0, 0, 0
        few = all(self.words[row["word"]]["split"] == "few" for row in rows)
        for row in rows:
            took = {one["meaning"]: one["id"] for one in row["chosen"]}
            for sense in self.words[row["word"]]["article"]["senses"]:
                number, asked = sense["number"], asked + 1
                kind = "none"
                if number in took:
                    found = self.judged.get(took[number])
                    kind = value(found, number, self.points)
                    shows[found["word"]] += 1
                    language[found["language"]] += 1
                kinds[kind] += 1
                if not few and self.has_good(row["word"], number, first):
                    possible += 1
                    missed += kind != "good"
        chosen = asked - kinds["none"]
        points = self.by_word(arm, model)
        return {
            "words": len(points), "meanings asked": asked, "points": round(mean(points.values()), 3),
            "chosen": chosen, "chosen share": round(chosen / asked, 3),
            "good of chosen": round(kinds["good"] / chosen, 3) if chosen else None,
            "usable of chosen": round(kinds["usable"] / chosen, 3) if chosen else None,
            "wrong of chosen": round(kinds["other"] / chosen, 3) if chosen else None,
            "broken language of chosen": round(language["broken"] / chosen, 3) if chosen else None,
            "word shown of chosen": round(shows["shown"] / chosen, 3) if chosen else None,
            "word barely there of chosen": round(shows["barely"] / chosen, 3) if chosen else None,
            "a good one was there and missed": round(missed / possible, 3) if possible else None,
            "unusable replies": sum(bool(row["unusable"]) for row in rows), "ids invented": sum(row["dropped"] for row in rows),
            "median seconds": median(row["seconds"] for row in rows),
            "tokens in": round(mean(row["in"] for row in rows)), "tokens out": round(mean(row["out"] for row in rows)),
            "usd a word": round(mean(row["usd"] for row in rows), 5),
        }

    def difference(self, arm: str, base: str, model: str, **how: Any) -> dict[str, Any] | None:
        one, other = self.by_word(arm, model, **how), self.by_word(base, model, **how)
        both = sorted(set(one) & set(other))
        if not both:
            return None
        gaps, rng = [one[key] - other[key] for key in both], random.Random(28)
        spread = sorted(mean(rng.choices(gaps, k=len(gaps))) for _ in range(5000))
        return {"words": len(both), "difference": round(mean(gaps), 3), "low": round(spread[125], 3),
                "high": round(spread[4874], 3)}


def compare(test: Test, arms: Sequence[str], base: str) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for model in MODELS:
        for arm in arms:
            found = test.summary(arm, model)
            if found:
                result.setdefault(model, {})[arm] = {
                    **found, f"against {base}": test.difference(arm, base, model) if arm != base else None}
    return result


def table(result: Mapping[str, Any], base: str) -> None:
    for model, arms in result.items():
        print(f"\n{model}\n{'arm':<22}{'points':>7}{'  difference (95%)':<27}{'chosen':>7}{'good':>6}{'usable':>7}"
              f"{'wrong':>7}{'broken':>7}{'shown':>7}{'barely':>7}{'missed':>7}{'unus.':>6}{'s':>6}{'in':>7}{'out':>6}{'$':>8}")
        for arm, row in arms.items():
            gap = row[f"against {base}"]
            told = f"  {gap['difference']:+.3f} ({gap['low']:+.3f} {gap['high']:+.3f})" if gap else ""
            pct = lambda name: "–" if row[name] is None else f"{row[name]:.0%}"      # noqa: E731
            print(f"{arm:<22}{row['points']:>7.3f}{told:<27}{pct('chosen share'):>7}{pct('good of chosen'):>6}"
                  f"{pct('usable of chosen'):>7}{pct('wrong of chosen'):>7}{pct('broken language of chosen'):>7}"
                  f"{pct('word shown of chosen'):>7}{pct('word barely there of chosen'):>7}"
                  f"{pct('a good one was there and missed'):>7}{row['unusable replies']:>6}{row['median seconds']:>6.1f}"
                  f"{row['tokens in']:>7}{row['tokens out']:>6}{row['usd a word']:>8.4f}")


def show(test: Test, arm: str, model: str, against: str | None) -> None:
    text = {clip["id"]: clip["candidate"]["sentence"] for rows in test.clips.values() for clip in rows}
    held = {(row["word"], row["repeat"], one["meaning"]): one["id"] for row in test.runs(against, model)
            for one in row["chosen"]} if against else {}
    for row in sorted(test.runs(arm, model), key=lambda row: (row["word"], row["repeat"])):
        took = {one["meaning"]: one["id"] for one in row["chosen"]}
        for sense in test.words[row["word"]]["article"]["senses"]:
            now, before = took.get(sense["number"]), held.get((row["word"], row["repeat"], sense["number"]))
            if against and now == before:
                continue
            print(f"\n{row['word']} {sense['number']} r{row['repeat']}: {sense['definition'][:90]}")
            for name, clip in ((arm, now), *(((against, before),) if against else ())):
                if clip:
                    v = test.judged[clip]
                    print(f"  {name:<10} {value(v, sense['number'], test.points):<7}{v['language']:<8}{v['word']:<7}"
                          f"{text[clip][:230]}")
                else:
                    there = test.has_good(row["word"], sense["number"], 20)
                    print(f"  {name:<10} nothing" + (" (a good one was there)" if there else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="shipped")
    parser.add_argument("--language", action="append")
    parser.add_argument("--test", nargs="+", metavar="ARM")
    parser.add_argument("--show", nargs=2, metavar=("ARM", "MODEL"))
    parser.add_argument("--against")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.show:
        show(Test(("work",), args.language), *args.show, args.against)
        return
    order = list(json.loads((HERE / "arms.json").read_text(encoding="utf-8")))
    if args.test:
        for title, splits, languages in TESTED:
            print(f"\n=== {title}, test words")
            table(compare(Test(splits, languages), args.test, args.base), args.base)
        return
    result = compare(Test(("work",), args.language), order, args.base)
    table(result, args.base)
    if args.save:
        tested = {title: compare(Test(splits, languages), ("shipped", "final"), "shipped")
                  for title, splits, languages in TESTED}
        unseen = Test(("test", "few"))
        save(RESULTS, {
            "work": result, "test": tested,
            "all unseen words": {model: unseen.difference("final", "shipped", model) for model in MODELS},
            "if broken language counted as wrong": {
                name: {model: Test(splits).difference("final", "shipped", model, gate=True) for model in MODELS}
                for name, splits in (("work", ("work",)), ("all unseen words", ("test", "few")))}})


if __name__ == "__main__":
    main()
