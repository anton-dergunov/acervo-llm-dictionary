"""Keep what the English Wiktionary says about every starter word, from the cached kaikki sources.

    nice -n 15 .venv/bin/python experiments/starter-wiktionary/extract.py [--only ar,vi-VN]

Streams each `data/dictionaries/src/kaikki.org-dictionary-<Language>.jsonl` once and writes
`results/records/<Language>.jsonl`: one trimmed record per (word, etymology, part of speech) of every
key a starter word is looked up under. A record there says which variety a transcription is for and
which etymology it belongs to, which the compiled artifacts leave out.

The text is Wiktionary's, CC BY-SA 4.0.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import time

from common import RECORDS, SOURCES, VOCABULARIES, drafts
from acervo.services.capture.dictionary_check import keys_for

# A line's first `"word"` may belong to a derived term, so any of them may be the key.
_WORDS = re.compile(r'"word": "((?:[^"\\]|\\.)*)"')
_KEPT_FORM_TAGS = {"canonical", "romanization"}


def trimmed(record: dict) -> dict:
    sounds = [{key: sound[key] for key in ("ipa", "zh_pron", "tags", "note", "raw_tags") if sound.get(key)}
              for sound in record.get("sounds") or [] if sound.get("ipa") or sound.get("zh_pron")]
    senses = record.get("senses") or []
    return {
        "word": record["word"], "pos": record.get("pos"), "etymology": record.get("etymology_number"),
        "tags": record.get("tags") or [],
        "senseTags": [tag for sense in senses for tag in sense.get("tags") or []],
        # Senses kept minimally so `_genders_of` can read them; glosses are for reading a sample.
        "glosses": [sense["glosses"][0] for sense in senses if sense.get("glosses")][:4],
        "head_templates": [{"expansion": item["expansion"]} for item in record.get("head_templates") or []
                           if item.get("expansion")],
        "forms": [form["form"] for form in record.get("forms") or []
                  if _KEPT_FORM_TAGS & set(form.get("tags") or []) and form.get("form")][:6],
        "sounds": sounds,
    }


def extract(language: str, keys: set[str]) -> dict:
    path = SOURCES / f"kaikki.org-dictionary-{language}.jsonl"
    found: dict[str, list[dict]] = collections.defaultdict(list)
    contiguous_breaks, last, done = 0, None, set()
    started = time.time()
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not any(word in keys for word in _WORDS.findall(line)):
                last = None
                continue
            record = json.loads(line)
            word = record.get("word")
            if word not in keys:
                last = None
                continue
            if word != last and word in done:
                contiguous_breaks += 1
            last = word
            done.add(word)
            found[word].append(trimmed(record))
    RECORDS.mkdir(parents=True, exist_ok=True)
    with open(RECORDS / f"{language}.jsonl", "w", encoding="utf-8") as out:
        for word in sorted(found):
            for record in found[word]:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"keys": len(keys), "found": len(found), "records": sum(map(len, found.values())),
            "contiguousBreaks": contiguous_breaks, "seconds": round(time.time() - started)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="vocabularies, comma-separated")
    args = parser.parse_args()
    wanted = set(args.only.split(",")) if args.only else set(VOCABULARIES)
    by_source: dict[str, set[str]] = collections.defaultdict(set)
    for vocabulary, language in VOCABULARIES.items():
        for word in drafts(vocabulary):
            by_source[language].update(keys_for(word["draft"]["headword"], word["draft"]["lemma"] or ""))
    for language, keys in by_source.items():
        if any(VOCABULARIES[v] == language for v in wanted):
            print(language, extract(language, keys), flush=True)


if __name__ == "__main__":
    main()
