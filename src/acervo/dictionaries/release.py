"""The compiled dictionaries a server can install by itself (`docs/features/dictionaries.md`, "Installing one").

`dictionaries/release.json` is tracked beside the catalogue and written by `scripts/release_dictionaries.py`.
It names one GitHub release and the size and digest of every file on it. A server fetches only what it
lists, so a dictionary always fits the version that reads it, and nothing a client sends is ever an address.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

RELEASE_PATH = Path(__file__).resolve().parents[3] / "dictionaries" / "release.json"


@dataclass(frozen=True)
class Published:
    """One dictionary of the release."""

    id: str
    file: str
    bytes: int
    sha256: str
    #: The three files, unpacked.
    installedBytes: int
    entryCount: int
    builtAt: str
    #: The release it is on, and where.
    tag: str
    url: str


def published(identifier: str) -> Published | None:
    return load_release().get(identifier)


def load_release(path: Path | None = None) -> dict[str, Published]:
    """By id. Read each time: it is a few kilobytes, and asked for when somebody presses Install."""
    document = json.loads((path or RELEASE_PATH).read_text(encoding="utf-8"))
    base = f"{document['repository']}/releases/download/{document['tag']}"
    return {row["id"]: Published(**row, tag=document["tag"], url=f"{base}/{row['file']}")
            for row in document["dictionaries"]}
