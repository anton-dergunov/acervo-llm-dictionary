"""Paths, the vocabularies and their sources, and the drafts."""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results"
RECORDS = RESULTS / "records"
SOURCES = ROOT / "data" / "dictionaries" / "src"
STARTERS = ROOT / "data" / "starter"
SERVED = ROOT / "data" / "dictionaries" / "out"
JUDGE = ROOT / "data" / "dictionaries" / "judge"

#: vocabulary -> the English Wiktionary's file for its language.
VOCABULARIES = {
    "ar": "Arabic", "de-DE": "German", "el-GR": "Greek", "en-US": "English", "es-ES": "Spanish",
    "es-MX": "Spanish", "fr-FR": "French", "hi-IN": "Hindi", "id-ID": "Indonesian", "it-IT": "Italian",
    "ja-JP": "Japanese", "ko-KR": "Korean", "nl-NL": "Dutch", "pl-PL": "Polish", "pt-BR": "Portuguese",
    "ru": "Russian", "th-TH": "Thai", "tr-TR": "Turkish", "vi-VN": "Vietnamese", "zh-CN": "Chinese",
}


def drafts(vocabulary: str) -> list[dict]:
    """The corrected starter articles, with the compose file's key."""
    out = []
    for path in sorted((STARTERS / vocabulary / "compose").glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        if document.get("draft"):
            out.append({"key": path.stem, **document})
    return out
