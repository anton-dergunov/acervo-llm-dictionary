"""Fetch the pinned pitch accents into a directory: `accents.sqlite`, the licence, and `dataset.json`
naming what it is.

The same file runs in two places, as the stroke data's does (`deploy/acervo/strokes/fetch.py`): the
server image's build, which writes `/app/accents` in a layer above Acervo's own code, and a laptop,
which writes the ignored `vendor/accents/` for a local server to read through `ACERVO_ACCENTS_PATH`.

    python3 deploy/acervo/accents/fetch.py                  # into vendor/accents/
    python3 deploy/acervo/accents/fetch.py /app/accents     # what the Dockerfile runs
    python3 deploy/acervo/accents/fetch.py --check          # verify what is there; no network

Only the standard library. Each file is verified against the pin's digest before anything is written,
and the directory is written beside its final name and renamed into place, so a half-finished run
never looks like a finished one.

The source is one line per word: the word, its kana (empty when the word is kana already) and its
accents, `0`, `1,0` or `(副)0,(名)3`. It becomes a small read-only SQLite file rather than a table in
memory, because it is asked for a few words after a sync and then not at all.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Iterator

HERE = Path(__file__).resolve().parent
PIN = HERE / "pin.json"
MANIFEST = "dataset.json"
TABLE = "accents.sqlite"
SOURCE = "accents.txt"
#: With the waits below, a host has 75 seconds to answer.
ATTEMPTS = 5


def laptop_destination() -> Path:
    """`vendor/accents/` in the checkout this script sits in. Only asked for when no destination is
    given: in the image the script is two directories from the root, and there is no checkout."""
    return HERE.parents[2] / "vendor" / "accents"


def dataset_name(pin: dict) -> str:
    return f"{pin['package']}@{pin['version']}"


def hiragana(text: str) -> str:
    """Katakana as hiragana, the form every kana is filed and asked for in. The long mark stays."""
    return "".join(chr(ord(letter) - 0x60) if "ァ" <= letter <= "ヶ" else letter for letter in text)


def rows(text: str) -> Iterator[tuple[str, str, str]]:
    """Each line as (word, its kana in hiragana, its accents as written)."""
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[0] and parts[2]:
            yield parts[0], hiragana(parts[1] or parts[0]), parts[2]


def write_table(path: Path, text: str) -> int:
    database = sqlite3.connect(path)
    try:
        database.execute("CREATE TABLE accents (word TEXT NOT NULL, kana TEXT NOT NULL, accents TEXT NOT NULL)")
        database.executemany("INSERT INTO accents VALUES (?, ?, ?)", rows(text))
        database.execute("CREATE INDEX by_word ON accents (word, kana)")
        database.execute("CREATE INDEX by_kana ON accents (kana)")
        database.commit()
        return database.execute("SELECT count(*) FROM accents").fetchone()[0]
    finally:
        database.close()


def check(destination: Path, pin: dict) -> str | None:
    """Why the directory is not the pinned dataset, or None when it is."""
    manifest = destination / MANIFEST
    if not manifest.is_file() or not (destination / TABLE).is_file():
        return f"{destination} holds no pitch accents"
    found = json.loads(manifest.read_text(encoding="utf-8")).get("dataset")
    if found != dataset_name(pin):
        return f"{destination} holds {found}, the pin names {dataset_name(pin)}"
    return None


def read(url: str) -> bytes:
    """What the address holds. A host that is busy or drops the connection is asked again: one bad
    minute there must not fail an image build."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(url, timeout=120) as answer:
                return answer.read()
        except (OSError, http.client.HTTPException) as error:
            refused = isinstance(error, urllib.error.HTTPError) and error.code < 500 and error.code != 429
            if refused or attempt == ATTEMPTS:
                raise
            wait = 5 * 2 ** (attempt - 1)
            print(f"attempt {attempt} failed: {error}; trying again in {wait} s", file=sys.stderr)
            time.sleep(wait)


def download(entry: dict) -> bytes:
    print(f"fetch    {entry['url']}")
    payload = read(entry["url"])
    digest = hashlib.sha256(payload).hexdigest()
    if digest != entry["sha256"]:
        raise SystemExit(f"MISMATCH {entry['url']}\n         expected {entry['sha256']}\n         found    {digest}")
    return payload


def fetch(destination: Path, pin: dict) -> int:
    files = {name: download(entry) for name, entry in pin["files"].items()}
    partial = destination.with_name(destination.name + ".part")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    words = write_table(partial / TABLE, files[SOURCE].decode("utf-8-sig"))
    (partial / pin["licenceFile"]).write_bytes(files[pin["licenceFile"]])
    (partial / MANIFEST).write_text(json.dumps({
        "dataset": dataset_name(pin), "licence": pin["licence"], "credit": pin["credit"], "words": words,
    }, ensure_ascii=False) + "\n", encoding="utf-8")

    shutil.rmtree(destination, ignore_errors=True)
    partial.rename(destination)
    print(f"verified {dataset_name(pin)}: {words} words in {destination}")
    return words


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("destination", nargs="?", type=Path, help="default: vendor/accents in this checkout")
    parser.add_argument("--pin", type=Path, default=PIN)
    parser.add_argument("--check", action="store_true", help="verify only; never touch the network")
    parser.add_argument("--force", action="store_true", help="fetch even when the directory verifies")
    arguments = parser.parse_args(argv)

    pin = json.loads(arguments.pin.read_text(encoding="utf-8"))
    arguments.destination = arguments.destination or laptop_destination()
    problem = check(arguments.destination, pin)
    if arguments.check:
        if problem:
            print(problem, file=sys.stderr)
            return 1
        print(f"ok       {dataset_name(pin)} in {arguments.destination}")
        return 0
    if problem is None and not arguments.force:
        print(f"ok       {dataset_name(pin)} in {arguments.destination}")
        return 0
    fetch(arguments.destination, pin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
