"""The starters' meanings, as the application would embed them: `meaning/text.sense_text`, unchanged."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from acervo.meaning.text import sense_text

ROOT = Path(__file__).resolve().parents[2]
STARTERS = ("es-ES", "en-US", "zh-CN", "ru", "ja-JP", "ar")


@dataclass(frozen=True)
class Meaning:
    word: str
    headword: str
    text: str
    topics: frozenset[str]


def starter(name: str) -> list[Meaning]:
    folder = ROOT / "vocabularies" / name
    out = []
    for path in sorted(folder.glob("*/*.yaml")):
        if path.parent.name in ("loops", "stories"):
            continue
        word = yaml.safe_load(path.read_text(encoding="utf-8"))
        if word.get("status") == "aside":
            continue
        for sense in sorted(word.get("senses") or [], key=lambda one: one.get("order", 0)):
            out.append(Meaning(path.stem, word["headword"], sense_text(
                word["headword"], word.get("pos") or "", sense.get("definition") or "", sense.get("glosses") or []),
                frozenset(word.get("topics") or [])))
    return out
