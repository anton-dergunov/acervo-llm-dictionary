"""Compare the shipped pitch-accent lookup with Wiktionary's accent types.

    python3 deploy/acervo/accents/fetch.py
    .venv/bin/python experiments/pitch-accent/measure.py

Reads the pinned Kanjium accents (`vendor/accents/`), the Japanese starter and the kaikki.org dump in
`data/dictionaries/src/` (not committed), and writes `starter.json` (every starter word, its accent and
Wiktionary's type) and `report.md`. Wiktionary files a word under a type and not a number, so *nakadaka*
is right for any fall inside the word. The types are Wiktionary contributors', CC BY-SA 4.0, via kaikki.org.
"""

from __future__ import annotations

import collections
import json
import re
import sqlite3
from pathlib import Path

import yaml

from acervo.services.accents import TABLE, Word, accent_of, hiragana

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ACCENTS = ROOT / "vendor" / "accents"
DUMP = ROOT / "data" / "dictionaries" / "src" / "kaikki.org-dictionary-Japanese.jsonl"
CATEGORY = re.compile(r"Japanese terms with (Heiban|Atamadaka|Nakadaka|Odaka) pitch accent \(T")
SMALL = re.compile("[ゃゅょぁぃぅぇぉゎ]")
SHOWN = 60


def type_of(accent: int, kana: str) -> str:
    if accent < 2:
        return ("Heiban", "Atamadaka")[accent]
    return "Odaka" if accent == len(SMALL.sub("", kana)) else "Nakadaka"


def names(record: dict) -> list[str]:
    listed = list(record.get("categories") or [])
    for sense in record.get("senses") or []:
        listed += sense.get("categories") or []
    return [one if isinstance(one, str) else one.get("name", "") for one in listed]


def wiktionary() -> dict[tuple[str, str], dict]:
    held: dict[tuple[str, str], dict] = {}
    with DUMP.open(encoding="utf-8") as lines:
        for line in lines:
            if "pitch accent (T" not in line:
                continue
            record = json.loads(line)
            types = {found.group(1) for name in names(record) if (found := CATEGORY.match(name))}
            said = [sound["other"] for sound in record.get("sounds") or []
                    if sound.get("other") and not sound["other"].startswith("[")]
            for kana in said or [record["word"]]:
                entry = held.setdefault((record["word"], hiragana(kana)), {"types": set(), "pos": record.get("pos")})
                entry["types"] |= types
    return held


def rule_of(database: sqlite3.Connection, word: str, kana: str) -> str:
    if database.execute("SELECT 1 FROM accents WHERE word = ? AND kana = ?", (word, kana)).fetchone():
        return "listed"
    return "noun + する" if word.endswith("する") and len(word) > 3 else "said the same"


def starters() -> list[dict]:
    rows = []
    for path in sorted((ROOT / "vocabularies" / "ja-JP" / "ja").glob("*.yaml")):
        head = path.read_text(encoding="utf-8").split("\nnotes:", 1)[0].split("\nsenses:", 1)[0]
        article = yaml.safe_load(head)
        rows.append({"headword": article["headword"], "reading": article.get("reading"), "pos": article.get("pos")})
    return rows


def main() -> None:
    database = sqlite3.connect(ACCENTS / TABLE)
    held = wiktionary()

    counts: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    differ: dict[str, list[str]] = collections.defaultdict(list)
    for (word, kana), entry in held.items():
        accent = accent_of(database, Word(word, kana, entry["pos"]))
        rule = rule_of(database, word, kana)
        if accent is None:
            counts[rule]["none"] += 1
        elif type_of(accent, kana) in entry["types"]:
            counts[rule]["same"] += 1
        else:
            counts[rule]["differs"] += 1
            differ[rule].append(f"{word} ({kana}) {accent}, Wiktionary {'/'.join(sorted(entry['types']))}")

    rows, starter = starters(), collections.Counter()
    for row in rows:
        kana = hiragana(row["reading"] or row["headword"])
        row["accent"] = accent_of(database, Word(row["headword"], row["reading"], row["pos"]))
        row["rule"] = rule_of(database, row["headword"], kana) if row["accent"] is not None else None
        row["wiktionary"] = sorted(held.get((row["headword"], kana), {"types": ()})["types"])
        state = "nothing shown" if row["accent"] is None else "not in Wiktionary" if not row["wiktionary"] \
            else "same" if type_of(row["accent"], kana) in row["wiktionary"] else "differs"
        starter[state] += 1

    (HERE / "starter.json").write_text(
        "[\n" + ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n]\n", encoding="utf-8")
    out = ["# Pitch accents against Wiktionary", "", "Written by `measure.py`.", "",
           "## Every word Wiktionary gives a Tokyo accent for", "", "| rule | same | differs | nothing shown |",
           "| --- | ---: | ---: | ---: |"]
    out += [f"| {rule} | {c['same']:,} | {c['differs']:,} | {c['none']:,} |" for rule, c in counts.items()]
    out += ["", "## The Japanese starter", "", f"{len(rows)} words: " + ", ".join(f"{n} {k}" for k, n in starter.most_common()) + ".", ""]
    out += ["Differs: " + "; ".join(f"{r['headword']} {r['accent']} ({'/'.join(r['wiktionary'])})" for r in rows
            if r["accent"] is not None and r["wiktionary"] and type_of(r["accent"], hiragana(r["reading"] or r["headword"])) not in r["wiktionary"]) + ".", ""]
    out += ["Nothing shown: " + ", ".join(r["headword"] for r in rows if r["accent"] is None) + ".", ""]
    for rule, listed in differ.items():
        out += [f"## Differs, {rule}" + (f" (the first {SHOWN} of {len(listed)})" if len(listed) > SHOWN else ""), ""]
        out += [f"- {one}" for one in listed[:SHOWN]] + [""]
    (HERE / "report.md").write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
    print("\n".join(out[:26]))


if __name__ == "__main__":
    main()
