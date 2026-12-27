"""How Chinese and Japanese characters are written: the pinned stroke data, read by character.

Reference data, consulted and never replicated — like a dictionary, and for the same reason it is
not in the database: it is somebody else's, it is the same for every owner, and it is rebuilt from a
pin rather than backed up (`docs/features/writing.md`). A folder for each language, because the same
character can be written in another order or shape in the other, and one file per character, so a
lookup is a file read and the directory is exactly what `deploy/acervo/strokes/fetch.py` wrote;
nothing here understands the strokes, which are the interface's to draw and check.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MANIFEST = "dataset.json"
# The languages there is a dataset for, each the name of its folder.
LANGUAGES = ("zh", "ja")
# Below this every code point is Latin, Greek, punctuation and the like: nothing with strokes in a
# dataset, and nothing a file name should be built from.
FIRST_WRITTEN = 0x2E80


def dataset(directory: Path) -> str | None:
    """The dataset the directory holds, as `package@version`, or None when it holds none."""
    try:
        manifest = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    name = manifest.get("dataset")
    return name if isinstance(name, str) and name else None


def may_have_strokes(character: str) -> bool:
    return len(character) == 1 and ord(character) >= FIRST_WRITTEN


def file_name(character: str) -> str:
    """The same rule as `deploy/acervo/strokes/fetch.py`'s, which writes them."""
    return f"{ord(character):x}.json"


def read(directory: Path, characters: list[str]) -> tuple[dict[str, Any], list[str]]:
    """The stroke data for each character the dataset has, and the characters it has not.

    Only `strokes`, `medians`, `ends` and `radStrokes` are passed on: what the interface draws with, and
    nothing a later version of the dataset might add that it would then come to rely on unpinned.
    The Japanese data has centre lines and how each ends, and no `strokes`.
    """
    found: dict[str, Any] = {}
    missing: list[str] = []
    for character in characters:
        try:
            raw = json.loads((directory / file_name(character)).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            missing.append(character)
            continue
        found[character] = {key: raw[key] for key in ("strokes", "medians", "ends", "radStrokes") if raw.get(key)}
    return found, missing
