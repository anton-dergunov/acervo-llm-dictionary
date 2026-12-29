"""Draw the words, and take their candidates from the local copy of the corpus.

    P=.venv/bin/python; D=experiments/clip-selection
    $P $D/prepare.py words
    $P $D/prepare.py candidates --unwanted <private word list>

Both go through Acervo's own corpus client, against `speech-retrieval serve` over the copied index.
"""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any

import yaml

from common import (CANDIDATES, CLIPS_V1, CORPUS_URL, DATA, ROOT, WORDS, config, digest, read, save,
                    save_lines, screen, shuffled)

from acervo.clips.corpus import Corpus
from acervo.models import locales

VOCABULARIES = ROOT / "vocabularies"


def articles(vocabulary: str) -> list[dict[str, Any]]:
    """The words of one starter vocabulary. Two with one dictionary form get the same clips: left out."""
    about = yaml.safe_load((VOCABULARIES / vocabulary / "vocabularies.yaml").read_text(encoding="utf-8"))[0]
    rows = []
    for path in sorted((VOCABULARIES / vocabulary / about["directory"]).glob("*.yaml")):
        # BaseLoader reads everything as text: otherwise the Spanish word "no" becomes False.
        raw = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        if not raw.get("senses") or not raw.get("lemma"):
            continue
        rows.append({
            "key": f"{about['language']}:{raw['lemma']}", "language": about["language"], "region": about["region"],
            "glossLangs": about["glossLangs"], "file": path.name,
            "article": {
                "headword": raw["headword"], "lemma": raw["lemma"], "pos": raw.get("pos"),
                "register": raw.get("register"), "shortGloss": raw.get("shortGloss"),
                "senses": [{"number": number, "definition": sense["definition"],
                            "definitionLang": sense["definitionLang"], "domain": sense.get("domain"),
                            "glosses": sense.get("glosses", []),
                            "examples": [{"text": one["text"], "translation": one.get("translation"),
                                          "origin": one.get("origin")} for one in sense.get("examples", [])]}
                           for number, sense in enumerate(raw["senses"], 1)],
            },
        })
    times = Counter(row["key"] for row in rows)
    return [row for row in rows if times[row["key"]] == 1]


def variety(word: dict[str, Any]) -> str | None:
    region = str(word["region"] or "")
    return locales.with_region(word["language"], region) if region.isalpha() else None


def search(corpus: Corpus, word: dict[str, Any], limit: int) -> tuple:
    return corpus.search(word["language"], word["article"]["lemma"], limit=limit, variety=variety(word))


def draw(corpus: Corpus, rows: list[dict[str, Any]], count: int, settings: dict[str, Any], *seed: Any) -> list:
    """Words by a fixed seed, three in four with several meanings, each with a few passages at least."""
    several = round(count * settings["several_meanings"])
    chosen: list[dict[str, Any]] = []
    for many, wanted in ((True, several), (False, count - several)):
        group = [row for row in shuffled(rows, *seed, many) if (len(row["article"]["senses"]) > 1) == many]
        taken = 0
        for row in group:
            if taken == wanted:
                break
            if len(search(corpus, row, 50)) >= settings["least_passages"]:
                chosen.append(row)
                taken += 1
    return chosen


def stage_words() -> None:
    if WORDS.exists():
        raise SystemExit("words.json exists. The words are drawn once; delete it by hand to draw again")
    made = config()
    settings, seed, corpus = made["words"], made["seed"], Corpus(CORPUS_URL)
    words: list[dict[str, Any]] = []

    spanish = articles(settings["es"]["vocabulary"])
    judged = {row["word"]: row["split"] for row in read(CLIPS_V1 / "words.json")["words"]}
    words += [{**row, "split": judged[row["article"]["lemma"]], "from": "clips-v1"}
              for row in spanish if row["article"]["lemma"] in judged]
    fresh = [row for row in spanish if row["article"]["lemma"] not in judged]
    words += [{**row, "split": "test", "from": "new"}
              for row in draw(corpus, fresh, settings["es"]["test"], settings, seed, "es")]
    for language in ("en", "zh"):
        wanted = settings[language]
        drawn = shuffled(draw(corpus, articles(wanted["vocabulary"]), wanted["work"] + wanted["test"], settings,
                              seed, language), seed, language, "split")
        words += [{**row, "split": "work" if place < wanted["work"] else "test", "from": "new"}
                  for place, row in enumerate(drawn)]
    indexed = corpus.status()["indexedLanguages"]
    for folder in sorted(path.name for path in VOCABULARIES.iterdir() if (path / "vocabularies.yaml").exists()):
        rows = articles(folder)
        if rows[0]["language"] in ("es", "en", "zh") or rows[0]["language"] not in indexed:
            continue
        words += [{**row, "split": "few", "from": "new"}
                  for row in draw(corpus, rows, settings["others"]["test"], settings, seed, folder)]
    for row in words:
        if row["split"] == "aside":
            row["split"] = "test"
    status = corpus.status()
    save(WORDS, {"index": {"builtAt": status["builtAt"], "videos": status["videos"], "segments": status["segments"],
                           "languages": {one["language"]: one["videos"] for one in status["languages"]}},
                 "words": words})
    print(Counter((row["language"], row["split"]) for row in words))


def stage_candidates(unwanted: Any) -> None:
    kept, corpus = config()["candidates"]["kept"], Corpus(CORPUS_URL)
    words = read(WORDS)["words"]
    with ThreadPoolExecutor(6) as pool:
        found = list(pool.map(lambda word: search(corpus, word, kept), words))
    rows, dropped = [], 0
    for word, clips in zip(words, found, strict=True):
        place = 0
        for clip in clips:
            row = {"id": digest(word["article"]["lemma"], clip.segment_id)[:14], "word": word["key"],
                   "candidate": asdict(clip), "video": {"channel": clip.channel, "title": clip.video_title}}
            if unwanted(row):
                dropped += 1
                continue
            place += 1
            del row["video"]
            rows.append({**row, "place": place})
    save_lines(CANDIDATES, rows)
    print(f"{len(rows)} candidates, {dropped} left out for their content")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=("words", "candidates"))
    parser.add_argument("--unwanted", type=Path)
    args = parser.parse_args()
    if args.stage == "words":
        stage_words()
    else:
        stage_candidates(screen(args.unwanted))
