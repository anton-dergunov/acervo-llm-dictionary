"""The owner's clips for the two added questions, as a Goldset task; and what the labels say.

    P=.venv/bin/python; D=experiments/clip-selection
    $P $D/owner_task.py build                    # needs the local corpus and every Spanish clip judged
    <goldset>/bin/goldset push experiments/clip-selection/data/labelling/clip-language
    <goldset>/bin/goldset pull clip-language --to experiments/clip-selection/data/labels
    $P $D/owner_task.py report experiments/clip-selection/data/labels/clip-language.latest.json

40 Spanish clips that the judge calls good or usable, half of them `broken` to it, because the question
decides only there. The page says nothing of the judge's answers; `key.json` stays outside the task.
"""

from __future__ import annotations

import json
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import httpx

import judge
from common import (CANDIDATES, CLIPS_V1, CORPUS_URL, DATA, HERE, OWNER, WORDS, config, digest, lines, read,
                    save, save_lines, shuffled)
from prepare import variety

TASK = "clip-language"
FOLDER = DATA / "labelling" / TASK
KEY = DATA / "labelling" / "key.json"
PLAYER = CLIPS_V1.parents[1] / "data/evaluation/clips-v1/labelling/judged-clips/ui"


def draw() -> dict[str, str]:
    """Clip ids, with the half of them that measures. The other half may reword the question if it fails."""
    judged, seed, count = judge.verdicts(), config()["seed"], config()["owner"]["clips"]
    seen = {row["id"] for row in lines(CLIPS_V1 / "labels.jsonl") if row["owner"]}
    pool = [row["id"] for row in lines(CANDIDATES) if row["word"].startswith("es:") and row["id"] in judged
            and row["id"] not in seen and judged[row["id"]]["counts_as"] != "bad"]
    drawn = {}
    for broken in (True, False):
        group = [name for name in sorted(pool) if (judged[name]["language"] == "broken") == broken]
        for place, name in enumerate(shuffled(group, seed, "owner", broken)[:count // 2]):
            drawn[name] = "a" if place % 2 else "b"
    return drawn


def build() -> None:
    drawn = {row["clip"]: row["half"] for row in read(KEY).values()} if KEY.exists() else draw()
    words = {word["key"]: word for word in read(WORDS)["words"]}
    rows = {row["id"]: row for row in lines(CANDIDATES) if row["id"] in drawn}
    items, key = [], {}
    for name in shuffled(sorted(drawn), config()["seed"], "screens"):
        row, word = rows[name], words[rows[name]["word"]]
        found = httpx.get(f"{CORPUS_URL}/search", timeout=30, params={
            "language": word["language"], "q": word["article"]["lemma"], "match_mode": "auto", "order": "ranked",
            "limit": 50, **({"variety": variety(word)} if variety(word) else {})}).json()["results"]
        clip = next(one for one in found if one["segment_id"] == row["candidate"]["segment_id"])
        screen = digest("screen", name)[:14]
        shown = ("source_language", "sentence", "match", "sentence_start", "sentence_end", "clip_start", "clip_end",
                 "segments", "video")
        items.append({"id": screen, "word": word["article"]["headword"],
                      "meanings": [sense["definition"] for sense in word["article"]["senses"]],
                      "clip": {"segment_id": screen, **{field: clip[field] for field in shown}}})
        key[screen] = {"clip": name, "half": drawn[name]}
    shutil.rmtree(FOLDER, ignore_errors=True)
    (FOLDER / "ui").mkdir(parents=True)
    shutil.copy(HERE / "goldset_ui/index.html", FOLDER / "ui")
    for name in ("player.js", "player.css"):
        shutil.copy(PLAYER / name, FOLDER / "ui")
    save(FOLDER / "task.json", {
        "id": TASK, "title": "Is this correct Spanish?", "source_repo": "acervo-llm-dictionary", "state": "active",
        "description": "Hear a short Spanish clip and say whether its language is right, and what it does for the word.",
        "order": "file", "created": "2026-12-29"})
    save_lines(FOLDER / "items.jsonl", items)
    save(KEY, key)
    print(f"{len(items)} screens in {FOLDER}")


def report(path: Path) -> None:
    key = read(KEY)
    found: dict[str, Any] = {}
    for screen, event in read(path).items():
        told = event.get("value") or {}
        if screen in key and event.get("status") == "done" and not told.get("broken"):
            found[key[screen]["clip"]] = {"half": key[screen]["half"], "language": told["language"],
                                          "word": told["word"], "note": told.get("note")}
    save(OWNER, found)
    judged = judge.verdicts()
    for title, names in (("all", list(found)), *((half, [n for n in found if found[n]["half"] == half]) for half in "ab")):
        for field, value in (("language", "broken"), ("word", "barely"), ("word", "shown")):
            pairs = [(found[n][field] == value, judged[n][field] == value) for n in names]
            print(f"{title:<4}{field} {value}: {len(pairs)} clips, same {sum(a == b for a, b in pairs) / len(pairs):.0%}, "
                  f"kappa {judge.kappa(pairs):.2f}")
    print("owner / judge:", dict(Counter(f"{found[n]['language']} / {judged[n]['language']}" for n in found)))
    print("owner / judge:", dict(Counter(f"{found[n]['word']} / {judged[n]['word']}" for n in found)))


if __name__ == "__main__":
    if sys.argv[1:] == ["build"]:
        build()
    elif len(sys.argv) == 3 and sys.argv[1] == "report":
        report(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
