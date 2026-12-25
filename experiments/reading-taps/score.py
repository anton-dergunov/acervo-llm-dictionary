"""Score the browsers' cuts and the look-up's words against `words.json`, and write `report.md`. Free.

    .venv/bin/python experiments/reading-taps/score.py [RUN ...]

A cut is **exact**, a **part** of the labelled word, **wider** than it, **across** its edge, a **neighbour**
(the tapped character is not in it at all), or **nothing**. A cut that is not exact and is itself a
starter headword is counted apart: the application answers it from the owner's own words and never asks.
"""

from __future__ import annotations

import collections
import json
import re
import statistics
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KINDS = ("exact", "part", "wider", "across", "neighbour", "nothing")
FOLDERS = {"zh": "zh-CN", "ja": "ja-JP"}


def read(name: str):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def fold(text: str | None) -> str:
    return re.sub(r"[\s〜～~…、。・]", "", unicodedata.normalize("NFKC", text or "")).lower()


def headwords(language: str) -> set[str]:
    found: set[str] = set()
    for path in (ROOT / "vocabularies" / FOLDERS[language] / language).glob("*.yaml"):
        found.update(fold(text.strip("'\"")) for text in
                     re.findall(r"^(?:headword|lemma): (.+)$", path.read_text(encoding="utf-8"), re.M))
    return found


def kind(cut, word, at: int) -> str:
    if cut is None:
        return "nothing"
    start, end = cut
    if not start <= at < end:
        return "neighbour"
    if (start, end) == (word["start"], word["end"]):
        return "exact"
    if start >= word["start"] and end <= word["end"]:
        return "part"
    return "wider" if start <= word["start"] and end >= word["end"] else "across"


def cuts(name: str, words: dict, sentences: dict, held: dict) -> list[str]:
    lines = [f"| {'Browser':8} | Language | " + " | ".join(KINDS) + " | wrong but held |", "| --- " * 9 + "|"]
    for browser, run in read(name).items():
        for language in ("zh", "ja"):
            taps = [tap for tap in run["taps"] if words[tap["word"]]["language"] == language]
            counts, wrong = collections.Counter(), 0
            for tap in taps:
                word = words[tap["word"]]
                what = kind(tap["cut"], word, tap["at"])
                counts[what] += 1
                if tap["cut"] and what != "exact":
                    text = sentences[word["sentence"]]["text"][slice(*tap["cut"])]
                    wrong += fold(text) in held[language] and fold(text) not in map(fold, word["accept"])
            share = lambda n: f"{100 * n / len(taps):.0f}%"  # noqa: E731
            lines.append(f"| {browser} | {language} | " + " | ".join(share(counts[k]) for k in KINDS) + f" | {share(wrong)} |")
    return lines


def looked_up(run: str, words: dict, sentences: dict) -> list[str]:
    rows = [json.loads(line) for line in (HERE / "runs" / f"{run}.jsonl").read_text(encoding="utf-8").splitlines()]
    answers = {(row["sentence"], *row["cut"]): row for row in rows}
    lines, misses = ["| Browser | Language | Sentences | taps | right | verbatim | median s |", "| --- " * 7 + "|"], []
    seen = set()
    for browser, measured in read("cuts-after.json").items():
        at = {(tap["word"], tap["at"]): tap["cut"] for tap in measured["taps"]}
        for language in ("zh", "ja"):
            for half in ("tune", "judge", "all"):
                taps = [word for word in words.values() if "tap" in word and word["language"] == language
                        and (half == "all" or (int(word["sentence"][2:]) % 2 == 1) == (half == "tune"))]
                right = verbatim = 0
                seconds = []
                asked = 0
                for word in taps:
                    row = answers.get((word["sentence"], *(at[word["id"], word["tap"]] or [-1, -1])))
                    if row is None:
                        continue
                    asked += 1
                    seconds.append(row["seconds"])
                    answer = row["answer"] or {}
                    good = bool({fold(answer.get("lemma")), fold(answer.get("headword"))} & set(map(fold, word["accept"])))
                    right += good
                    verbatim += [s["text"] for s in answer.get("sentences") or []] == [sentences[word["sentence"]]["text"]]
                    if not good and (word["id"], *row["cut"]) not in seen:
                        seen.add((word["id"], *row["cut"]))
                        text = sentences[word["sentence"]]["text"]
                        a, b = row["cut"]
                        misses.append(f"- {word['id']} `{text[:a]}*{text[a:b]}*{text[b:]}` → **{answer.get('headword') or row.get('error')}**"
                                      f" ({answer.get('gloss')}); wanted {word['accept'][0]}")
                if asked:
                    lines.append(f"| {browser} | {language} | {half} | {asked} of {len(taps)} | {right} ({100 * right / asked:.0f}%) | "
                                 f"{100 * verbatim / asked:.0f}% | {statistics.median(seconds):.2f} |")
    return [*lines, "", f"Misses ({len(misses)}):", "", *misses]


def main() -> None:
    words = {word["id"]: word for word in read("words.json")}
    sentences = {row["id"]: row for row in read("sentences.json")}
    held = {language: headwords(language) for language in FOLDERS}
    report = ["# Reading taps, scored", "", "Written by `score.py`.", ""]
    for title, name in (("before the hit-test fix", "cuts-before.json"), ("after it", "cuts-after.json")):
        report += [f"## What a tap selects, {title}", "", *cuts(name, words, sentences, held), ""]
    for run in sys.argv[1:]:
        report += [f"## The look-up's word: `{run}`", "", *looked_up(run, words, sentences), ""]
    (HERE / "report.md").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
