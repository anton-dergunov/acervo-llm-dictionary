"""Score the shipped reading of every photo: characters, the tap's word, its sentence. Free: recorded answers only.

    .venv/bin/python experiments/photo-capture-cjk/score.py RUN [--hints own|mixed] [--layout OTHER.py]

A tap is one character of the labelled word, drawn by seed, at the middle of Vision's outline of that character. The
character is found by aligning the words around it with everything Vision read, so its place does not depend on the
layout being measured. Where Vision did not read it, `marks.json` beside the photos holds the point, marked by eye.

What the tap selects is **exact**, a **part** of the word, **wider**, **across** its edge, a **neighbour**, or
**nothing**. A sentence is **right** when at most a tenth of its characters differ from the true one, the Spanish
spike's rule. Spaces, widths and quote shapes are set aside, and spaces are counted apart.

Writes `private/scores/RUN.json`, one row a tap, which `look_up.py` reads.
"""

from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import random
import subprocess
from pathlib import Path

from rapidfuzz import fuzz
from rapidfuzz.distance import Levenshtein

from acervo.ocr import layout, segment
from common import HERE, PRIVATE, SHARED, Photo, answer, folded, photos, words

KINDS = ("exact", "part", "wider", "across", "neighbour", "nothing")
CONTEXTS = ((8, 8), (4, 4), (10, 0), (0, 10), (2, 2), (0, 0))


def symbols(photo: Photo, hints: str) -> list[tuple[str, tuple[float, float], int, int]]:
    """Every character Vision read: itself, its middle (0–1), its word's number and its place in that word."""
    found, number = [], 0
    page = answer(photo, hints)["fullTextAnnotation"]["pages"][0]
    for block in page["blocks"]:
        for paragraph in block["paragraphs"]:
            for word in paragraph["words"]:
                at = 0
                for symbol in word["symbols"]:
                    corners = symbol["boundingBox"]["vertices"]
                    x = sum(corner.get("x", 0) for corner in corners) / len(corners) / page["width"]
                    y = sum(corner.get("y", 0) for corner in corners) / len(corners) / page["height"]
                    found.append((symbol["text"], (x, y), number, at))
                    at += len(symbol["text"])
                number += 1
    return found


def place(photo: Photo, tap, at: int, read) -> int | None:
    """Which of Vision's characters is the `at`-th of the tap's sentence."""
    sentence = photo.sentences[tap.sentence].text
    text, owner = "", []
    for index, symbol in enumerate(read):
        piece = folded(symbol[0])
        text += piece
        owner += [index] * len(piece)
    for before, after in CONTEXTS:  # the most text around it first: the same word may be on the page twice
        first = max(0, tap.start - before)
        around = folded(sentence[first:tap.end + after])
        want = len(folded(sentence[first:at]))
        match = fuzz.partial_ratio_alignment(around, text)
        if match is None or match.score < 75:
            continue
        for tag, a, b, c, d in Levenshtein.opcodes(around, text[match.dest_start:match.dest_end]):
            if a <= want < b and (tag == "equal" or (tag == "replace" and b - a == d - c)):
                return owner[match.dest_start + c + want - a]
    return None


def cer(truth: str, got: str) -> float:
    return Levenshtein.distance(folded(truth), folded(got)) / max(1, len(folded(truth)))


def nearest(truth: str, text: str) -> float:
    """How much of a true sentence was misread, wherever it is on the page."""
    want, have = folded(truth), folded(text)
    match = fuzz.partial_ratio_alignment(want, have)
    if match is None:
        return 1.0
    return min(Levenshtein.distance(want, have[max(0, match.dest_start + a):match.dest_end + b]) / len(want)
               for a in range(-4, 5) for b in range(-4, 5))


def run(hints: str, laid) -> tuple[list[dict], dict[str, dict]]:
    split = segment.shared().split
    asked, rows, pages = {}, [], {}
    for photo in photos():
        read = symbols(photo, hints)
        engine, width, height, languages = words(photo, hints)
        page = laid.page(engine, width, height, split)
        root = SHARED if photo.shared else PRIVATE
        marks = json.loads((root / "marks.json").read_text()) if (root / "marks.json").exists() else {}
        points = []
        for tap in photo.taps:
            at = random.Random(tap.id).randrange(tap.start, tap.end)
            symbol = place(photo, tap, at, read)
            point = read[symbol][1] if symbol is not None else marks.get(tap.id)
            truth = photo.sentences[tap.sentence]
            rows.append({"id": tap.id, "photo": photo.name, "language": tap.language, "kind": tap.kind, "at": at,
                         "word": [tap.start, tap.end], "accept": tap.accept, "truth": truth.text, "whole": truth.whole,
                         "heading": truth.heading, "read": symbol is not None, "point": point,
                         "symbol": list(read[symbol][:1] + read[symbol][2:]) if symbol is not None else None})
            if point:
                points.append({"id": tap.id, "point": point})
        reading = {"width": width, "height": height, "language": next(iter(languages), None), **page}
        asked[photo.name] = {"reading": reading, "taps": points}
        pages[photo.name] = {"page": page, "languages": languages,
                             "cers": [nearest(s.text, page["text"]) for s in photo.sentences]}
    scores = PRIVATE / "scores"
    scores.mkdir(parents=True, exist_ok=True)
    (scores / "asked.json").write_text(json.dumps(asked, ensure_ascii=False))
    subprocess.run(["node", str(HERE / "hit.mjs"), str(scores / "asked.json"), str(scores / "hits.json")], check=True)
    hits = json.loads((scores / "hits.json").read_text())
    for row in rows:
        judge(row, hits.get(row["id"]) or {}, pages[row["photo"]]["page"])
    return rows, pages


def judge(row: dict, hit: dict, page: dict) -> None:
    word = next((one for one in page["words"] if one["id"] == hit.get("word")), None)
    row |= {"cut": "nothing", "selected": None, "sentence": None, "selection": None, "cer": None, "right": False}
    if word is None:
        return
    row["selected"] = word["text"]
    start, end = row["word"]
    # Which character of the selected word is the tapped one: the one with its text nearest where it should be.
    tapped = folded(row["truth"][row["at"]])
    text = word["text"]
    places = [i for i, letter in enumerate(text) if folded(letter) == tapped]
    offsets = [row["at"] - i for i in places]
    if not offsets:
        row["cut"] = "neighbour"
    else:
        true = row["truth"]
        first = min(offsets, key=lambda o: Levenshtein.distance(true[max(0, o):o + len(text)], text))
        last = first + len(text)
        row["cut"] = ("exact" if (first, last) == (start, end) else "part" if first >= start and last <= end
                      else "wider" if first <= start and last >= end else "across")
    sentence = next((one for one in page["sentences"] if one["id"] == hit["sentence"]), None)
    if sentence:
        row |= {"sentence": sentence["text"], "selection": hit["selection"], "cer": round(cer(row["truth"], sentence["text"]), 3)}
        row["right"] = row["cer"] <= 0.1


def share(values: list) -> str:
    return f"{100 * sum(map(bool, values)) / len(values):.0f}%" if values else "—"


def table(rows: list[dict], pages: dict[str, dict], per: str) -> list[str]:
    lines = [f"| {per} | taps | characters misread | read | " + " | ".join(KINDS) + " | sentence right |", "| --- " * 11 + "|"]
    grouped = collections.defaultdict(list)
    for row in rows:
        grouped[row["photo"] if per == "photo" else f"{row['language']} {row['kind']}"].append(row)
    for name, group in grouped.items():
        cuts = collections.Counter(row["cut"] for row in group)
        names = {row["photo"] for row in group}
        cers = [value for one in names for value in pages[one]["cers"]]
        whole = [row["right"] for row in group if row["whole"]]
        lines.append(f"| {name} | {len(group)} | {100 * sum(cers) / len(cers):.1f}% | {share([r['read'] for r in group])} | "
                     + " | ".join(str(cuts[kind]) for kind in KINDS) + f" | {share(whole)} of {len(whole)} |")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--hints", default="own")
    parser.add_argument("--layout", type=Path)
    parser.add_argument("--misses", action="store_true")
    args = parser.parse_args()
    laid = layout
    if args.layout:
        spec = importlib.util.spec_from_file_location("other_layout", args.layout)
        laid = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(laid)
    rows, pages = run(args.hints, laid)
    (PRIVATE / "scores" / f"{args.run}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print("\n".join(table(rows, pages, "group") + [""] + table(rows, pages, "photo")))
    lost = [row["id"] + " " + row["truth"][slice(*row["word"])] for row in rows if not row["point"]]
    print("\nno point:", ", ".join(lost) or "none")
    if args.misses:
        for row in rows:
            if row["cut"] in ("neighbour", "nothing", "across") or (row["whole"] and not row["right"]):
                print(f"- {row['id']} {row['truth'][slice(*row['word'])]} → {row['selected']} ({row['cut']}) | {row['truth']} | {row['sentence']} | {row['cer']}")


if __name__ == "__main__":
    main()
