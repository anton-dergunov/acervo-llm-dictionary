#!/usr/bin/env python3
"""Pack the compiled dictionaries for a GitHub release, and write `dictionaries/release.json`.

    .venv/bin/python scripts/release_dictionaries.py --tag dictionaries-2026.12.1

Reads what `scripts/build_dictionary.py` compiled into `data/dictionaries/out/`. Each dictionary becomes one
zip in `build/dictionaries/`, holding its three files and a `LICENCE.txt`. The same files give the same bytes,
whatever the tag. Nothing is published: it ends by printing the command that does.

**What may be given away is decided here** (`docs/features/dictionaries.md`, "Installing one"): the sources under
Creative Commons Attribution-ShareAlike, which allows a converted copy under the same licence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from acervo.dictionaries.catalogue import CatalogueEntry, load_catalogue  # noqa: E402
from acervo.dictionaries.release import RELEASE_PATH  # noqa: E402

COMPILED = ROOT / "data" / "dictionaries" / "out"
PACKED = ROOT / "build" / "dictionaries"
REPOSITORY = "https://github.com/anton-dergunov/acervo-llm-dictionary"
TAG = re.compile(r"dictionaries-\d{4}\.\d{2}\.\d+")

LICENCES = {
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
}
#: The same Wiktionary data as the `kaikki-*` rows, in a layout Acervo can check nothing against.
REPEATS = "wty-"

NOTE = ("The compiled dictionaries a server can install from Settings, each a zip on the GitHub release `tag`, at "
        "<repository>/releases/download/<tag>/<file>. Written by scripts/release_dictionaries.py; see "
        "docs/features/dictionaries.md, \"Installing one\".")

#: What the publisher of JMdict asks of whoever passes it on (https://www.edrdg.org/edrdg/licence.html).
EDRDG = """
This publication has included material from the JMdict (EDICT, etc.) dictionary files in accordance with the
licence provisions of the Electronic Dictionaries Research Group. See http://www.edrdg.org/
"""


def may_be_published(row: CatalogueEntry) -> bool:
    return row.kind == "offline" and row.licence in LICENCES and not row.id.startswith(REPEATS)


def licence_text(row: CatalogueEntry, metadata: dict) -> str:
    return f"""{row.name}

{row.attribution}
Source: {metadata["sourceUrl"]}
Read from it on: {metadata["sourceDate"]}

Licence: {row.licence}, {LICENCES[row.licence]}
This file is under the same licence.

Changed from the source: Acervo ({REPOSITORY})
converted it to its own format and left out parts that it does not show.
{EDRDG if row.format == "jmdict" else ""}"""


def pack(row: CatalogueEntry) -> dict | None:
    """One dictionary's zip, and its row in `release.json`. None for one that came out empty."""
    metadata = json.loads((COMPILED / f"{row.id}.json").read_text(encoding="utf-8"))
    if not metadata["entryCount"]:
        return None
    for name, digest in metadata["checksums"].items():
        if hashlib.sha256((COMPILED / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name} is not the file its metadata describes. Compile {row.id} again.")
    # What the catalogue says now, since a row's wording may be newer than the build.
    described = {**metadata, "name": row.name, "licence": row.licence, "attribution": row.attribution}
    # Says that Settings put it on a server, and may take it away (`services/dictionaries/install.py`).
    # Without the tag, so that a new release does not change the bytes of a dictionary that did not change.
    described["fromRelease"] = True
    texts = {
        f"{row.id}.json": json.dumps(described, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        "LICENCE.txt": licence_text(row, metadata),
    }
    target = PACKED / f"acervo-dictionary-{row.id}.zip"
    size = sum(len(text.encode()) for name, text in texts.items() if name != "LICENCE.txt")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in (f"{row.id}.dict", f"{row.id}.idx", *texts):
            # A fixed date, or the same files would give another digest tomorrow.
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            body = texts[name].encode() if name in texts else (COMPILED / name).read_bytes()
            size += 0 if name in texts else len(body)
            archive.writestr(entry, body)
    packed = target.read_bytes()
    return {"id": row.id, "file": target.name, "bytes": len(packed), "sha256": hashlib.sha256(packed).hexdigest(),
            "installedBytes": size, "entryCount": metadata["entryCount"], "builtAt": metadata["builtAt"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tag", required=True, help="the release, dictionaries-YYYY.MM.N")
    tag = parser.parse_args().tag
    if not TAG.fullmatch(tag):
        parser.error("a tag is dictionaries-YYYY.MM.N")
    PACKED.mkdir(parents=True, exist_ok=True)
    for old in PACKED.glob("*"):
        old.unlink()
    rows = []
    for row in filter(may_be_published, load_catalogue()):
        if not (COMPILED / f"{row.id}.json").is_file():
            print(f"{row.id:20} not compiled, left out")
            continue
        packed = pack(row)
        print(f"{row.id:20} " + (f"{packed['bytes'] / 1e6:6.1f} MB" if packed else "has no entries, left out"), flush=True)
        if packed:
            rows.append(packed)
    RELEASE_PATH.write_text(json.dumps(
        {"note": NOTE, "repository": REPOSITORY, "tag": tag, "dictionaries": rows}, indent=2) + "\n", encoding="utf-8")
    (PACKED / "SHA256SUMS").write_text("".join(f"{row['sha256']}  {row['file']}\n" for row in rows), encoding="utf-8")
    notes = PACKED / "notes.md"
    notes.write_text(
        "Dictionaries that Acervo installs from **Settings ▸ Dictionaries**. There is nothing to download by hand.\n\n"
        "Each is converted from the source named in the `LICENCE.txt` inside it, and is under the same licence as "
        "that source.\n", encoding="utf-8")
    where = PACKED.relative_to(ROOT)
    print(f"\n{len(rows)} dictionaries, {sum(row['bytes'] for row in rows) / 1e6:.0f} MB, in {where}/. To publish them:\n")
    # GitHub's "latest" release stays the starter vocabularies.
    print(f"  gh release create {tag} --latest=false --title \"Dictionaries {tag.removeprefix('dictionaries-')}\" \\")
    print(f"    --notes-file {where}/notes.md {where}/*.zip {where}/SHA256SUMS")


if __name__ == "__main__":
    main()
