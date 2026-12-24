"""Where a Japanese word's pitch falls: the pinned accents, read by word and reading.

Reference data like the stroke data (`services/strokes.py`): somebody else's, the same for every owner,
in the image and never in the database. The directory is what `deploy/acervo/accents/fetch.py` wrote.
An accent is a number, as Japanese dictionaries print it: 0 does not fall, *n* falls after mora *n*.

**A word it cannot be sure of has none** (`docs/features/articles.md`, "Readings"):

1. The word with its own reading. The first of several accents is the one given; accents listed by
   part of speech give the word's own, or none.
2. A word written in hiragana is mostly filed under its kanji (りんご is 林檎), so it takes the accent of
   the words said that way, when they all have the same one. いる is 居る, 要る and 射る, and has none. A
   katakana word is mostly borrowed, and what sounds like it is another word (イラン, 要らん).
3. A noun with する is said with the noun's accent (勉強する).
"""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

MANIFEST = "dataset.json"
TABLE = "accents.sqlite"

#: The source's own labels for a part of speech. One it does not name matches nothing.
_LABELS = {"名": "noun", "代": "pron", "副": "adv", "形動": "adj", "感": "expression"}
_PART = re.compile(r"\(([^)]*)\)|(\d+)")
_KANA = re.compile(r"[ぁ-ゖゝゞァ-ヺーヽヾ]+")
_HIRAGANA = re.compile(r"[ぁ-ゖゝゞー]+")


@dataclass(frozen=True)
class Word:
    headword: str
    reading: str | None = None
    pos: str | None = None


def dataset(directory: Path) -> str | None:
    """The dataset the directory holds, as `package@version`, or None when it holds none."""
    try:
        manifest = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    name = manifest.get("dataset")
    return name if isinstance(name, str) and name and (directory / TABLE).is_file() else None


def hiragana(text: str) -> str:
    return "".join(chr(ord(letter) - 0x60) if "ァ" <= letter <= "ヶ" else letter for letter in text)


def accent_in(listed: str, pos: str | None) -> int | None:
    """The accent to draw out of `0`, `1,0` or `(副)0,(名)3`. A label holds until the next one."""
    if "(" not in listed:
        found = re.search(r"\d+", listed)
        return int(found.group()) if found else None
    labels: list[str] = []
    for label, number in _PART.findall(listed):
        if number:
            if pos and any(_LABELS.get(one) == pos for one in labels):
                return int(number)
        else:
            labels = label.split(";")
    return None


def _listed(database: sqlite3.Connection, word: str, kana: str, pos: str | None) -> int | None:
    row = database.execute("SELECT accents FROM accents WHERE word = ? AND kana = ?", (word, kana)).fetchone()
    return accent_in(row[0], pos) if row else None


def _said(database: sqlite3.Connection, kana: str, pos: str | None) -> int | None:
    """The accent every word said as `kana` has, or None when they differ or one is not certain."""
    found = {accent_in(row[0], pos) for row in database.execute("SELECT accents FROM accents WHERE kana = ?", (kana,))}
    return found.pop() if len(found) == 1 else None


def accent_of(database: sqlite3.Connection, word: Word) -> int | None:
    headword = "".join(word.headword.split())
    kana = hiragana("".join((word.reading or headword).split()))
    if not headword or not _KANA.fullmatch(kana):
        return None
    if database.execute("SELECT 1 FROM accents WHERE word = ? AND kana = ?", (headword, kana)).fetchone():
        return _listed(database, headword, kana, word.pos)
    stem = headword.removesuffix("する")
    if stem != headword and len(stem) > 1 and kana.endswith("する"):
        return _listed(database, stem, kana.removesuffix("する"), "noun")
    return _said(database, kana, word.pos) if _HIRAGANA.fullmatch(headword) else None


def read(directory: Path, words: list[Word]) -> list[int | None]:
    """Each word's accent, in the order asked, None for one that has none here."""
    with closing(sqlite3.connect(f"file:{directory / TABLE}?mode=ro&immutable=1", uri=True)) as database:
        return [accent_of(database, word) for word in words]
