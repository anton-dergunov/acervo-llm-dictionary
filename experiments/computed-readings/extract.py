"""Take what Wiktionary says of the starter words' readings out of the kaikki.org dumps, once.

    .venv/bin/python experiments/computed-readings/extract.py

Reads `vocabularies/` and `data/dictionaries/src/` (not committed) and writes `wiktionary.json`: per
language, each starter word with its lemma, part of speech, transcription and Wiktionary's readings. It also
writes `korean.json`, every Korean word Wiktionary has a pronunciation for, and `fa.json` and `he.json`, every
Persian and Hebrew entry with both a transcription and a romanisation (none of the three is committed).
ripgrep keeps only the lines naming a starter word, so it takes seconds. The readings are Wiktionary
contributors', CC BY-SA 4.0, via kaikki.org.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import yaml

from acervo.dictionaries.converters import _iranian, _romanised, _transcriptions
from acervo.services.capture.dictionary_check import unvowelled

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LANGUAGES = {"ar": ("ar/ar", "Arabic"), "hi": ("hi-IN/hi", "Hindi"), "ko": ("ko-KR/ko", "Korean"),
             "th": ("th-TH/th", "Thai")}
FIELDS = ("headword", "lemma", "pos", "ipa", "reading")


def tagged(record: dict, tag: str) -> list[str]:
    return [form["form"] for form in record.get("forms") or [] if tag in (form.get("tags") or [])]


def readings(language: str, word: str, record: dict) -> list[str]:
    sounds = record.get("sounds") or []
    if language == "ko":
        # Vowel length is written `(ː)` and is not said by most speakers now.
        return [sound["hangeul"].replace("(ː)", "").replace("ː", "") for sound in sounds if sound.get("hangeul")]
    if language == "th":
        # A form ending in a hyphen is the one a compound begins with.
        return [sound["roman"] for sound in sounds
                if "Paiboon" in (sound.get("raw_tags") or []) and not sound["roman"].endswith("-")]
    if language == "ar" and word not in tagged(record, "canonical"):
        return []  # another word with the same letters
    return tagged(record, "romanization")[:2]


def starters(directory: Path) -> list[dict]:
    rows = []
    for path in sorted(directory.glob("*.yaml")):
        head = path.read_text(encoding="utf-8").split("\nnotes:", 1)[0].split("\nsenses:", 1)[0]
        article = yaml.safe_load(head)
        rows.append({field: article.get(field) for field in FIELDS if article.get(field)})
    return rows


def every_korean_word() -> None:
    dump = ROOT / "data" / "dictionaries" / "src" / "kaikki.org-dictionary-Korean.jsonl"
    found = subprocess.run(["rg", "-N", "-F", '"hangeul"', str(dump)], stdout=subprocess.PIPE, check=True).stdout
    held: dict[tuple[str, str], list[str]] = {}
    for line in found.splitlines():
        record = json.loads(line)
        if all("가" <= letter <= "힣" for letter in record["word"]):
            held.setdefault((record["word"], record.get("pos") or ""), []).extend(readings("ko", record["word"], record))
    rows = [json.dumps([word, pos, list(dict.fromkeys(said))], ensure_ascii=False) for (word, pos), said in held.items()]
    (HERE / "korean.json").write_text("[\n" + ",\n".join(rows) + "\n]\n", encoding="utf-8")
    print("Korean, every word:", len(rows))


def every_unpointed_word(language: str, name: str) -> None:
    """The transcription and the romanisation exactly as the dictionary's converter takes them."""
    dump = ROOT / "data" / "dictionaries" / "src" / f"kaikki.org-dictionary-{name}.jsonl"
    found = subprocess.run(["rg", "-N", "-F", '"ipa"', str(dump)], stdout=subprocess.PIPE, check=True).stdout
    rows = []
    for line in found.splitlines():
        record = json.loads(line)
        ipas, said = _transcriptions(record), (_iranian if language == "fa" else _romanised)(record)
        if ipas and said:
            rows.append(json.dumps([record["word"], record.get("pos") or "", ipas[0], said[0]], ensure_ascii=False))
    (HERE / f"{language}.json").write_text("[\n" + ",\n".join(rows) + "\n]\n", encoding="utf-8")
    print(f"{name}, every entry with both:", len(rows))


def main() -> None:
    every_korean_word()
    every_unpointed_word("fa", "Persian")
    every_unpointed_word("he", "Hebrew")
    out = {}
    for language, (directory, name) in LANGUAGES.items():
        rows = starters(ROOT / "vocabularies" / directory)
        keys = {row["headword"]: unvowelled(row["headword"]) for row in rows}
        patterns = "\n".join(f'"word": {json.dumps(key, ensure_ascii=False)}' for key in set(keys.values()))
        dump = ROOT / "data" / "dictionaries" / "src" / f"kaikki.org-dictionary-{name}.jsonl"
        found = subprocess.run(["rg", "-N", "-F", "-f", "-", str(dump)], input=patterns.encode(),
                               stdout=subprocess.PIPE, check=True).stdout
        held: dict[str, list[dict]] = {}
        for line in found.splitlines():
            record = json.loads(line)
            held.setdefault(record["word"], []).append(record)
        for row in rows:
            word = row["headword"]
            listed = [value for record in held.get(keys[word], []) for value in readings(language, word, record)]
            row["wiktionary"] = list(dict.fromkeys(listed))
        out[language] = rows
        print(name, len(rows), "words,", sum(bool(row["wiktionary"]) for row in rows), "with a reading")
    text = ",\n".join(f'"{language}": [\n' + ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n]"
                      for language, rows in out.items())
    (HERE / "wiktionary.json").write_text("{\n" + text + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
