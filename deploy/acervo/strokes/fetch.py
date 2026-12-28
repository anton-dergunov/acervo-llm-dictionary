"""Fetch the pinned stroke data into a directory, a folder for each language it is written in (`zh`,
`ja`): one file per character, the licence, and `dataset.json` naming what it is.

The same file runs in two places, so there is one implementation of it: the server image's build,
which writes `/app/strokes` in a layer above Acervo's own code (a deploy never fetches it again),
and a laptop, which writes the ignored `vendor/strokes/` for a local server to read through
`ACERVO_STROKES_PATH`.

    python3 deploy/acervo/strokes/fetch.py                 # into vendor/strokes/
    python3 deploy/acervo/strokes/fetch.py /app/strokes    # what the Dockerfile runs
    python3 deploy/acervo/strokes/fetch.py --check         # verify what is there; no network

A character's file is named by its code point (`98df.json` for 食), never by the character: a Mac's own
unzipper rewrites が as か and a mark, and a renamed file breaks the signature of the app that carries it.

The Chinese files are copied as they come. KanjiVG draws each stroke as an SVG curve in one large XML
file, which is turned here into the points the interface matches against. A device keeps what it was
given under the dataset's name, so a change to that conversion must come with a change of name.

Only the standard library: the image runs this before anything is installed, and the laptop's
system Python has nothing else. Each download is verified against the pin's digest before a single
file is written, and a folder is written beside its final name and renamed into place, so a
half-finished run never looks like a finished one.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import io
import json
import math
import re
import shutil
import sys
import tarfile
import unicodedata
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = HERE / "pin.json"
MANIFEST = "dataset.json"
#: Below this is Latin, digits and punctuation, which KanjiVG draws too and nobody practises here.
FIRST_WRITTEN = 0x2E80
#: With the waits below, a host has 75 seconds to answer.
ATTEMPTS = 5


def laptop_destination() -> Path:
    """`vendor/strokes/` in the checkout this script sits in. Only asked for when no destination is
    given: in the image the script is two directories from the root, and there is no checkout."""
    return HERE.parents[2] / "vendor" / "strokes"


def dataset_name(pin: dict) -> str:
    return f"{pin['package']}@{pin['version']}"


def file_name(character: str) -> str:
    """The same rule as `acervo.services.strokes.file_name`, which reads them; a test holds the two equal."""
    return f"{ord(character):x}.json"


def wanted(member: tarfile.TarInfo, licence: str) -> str | None:
    """The file name to write a tarball member under, or None to skip it.

    Only `package/<one character>.json` and the licence at the package root. Everything is written
    by this name and never by the member's own path, so nothing in the archive chooses where a file
    lands.
    """
    if not member.isfile():
        return None
    parts = member.name.split("/")
    if len(parts) != 2 or parts[0] != "package":
        return None
    name = parts[1]
    if name == licence:
        return name
    stem, dot, suffix = name.rpartition(".")
    if dot and suffix == "json" and len(stem) == 1 and ord(stem) >= FIRST_WRITTEN:
        return file_name(stem)
    return None


# ── KanjiVG: centre lines, drawn as SVG curves, into the points the interface matches against ──

KANJIVG_BOX = 109
#: The interface's box: 1024 units wide, y pointing up from a baseline, its top at 900
#: (`web/src/writing/strokeData.ts`).
BOX, TOP = 1024, 900
#: How far apart the points of a centre line are, in that box: close enough that a curve stays one.
SPACING = 24
KVG = "{http://kanjivg.tagaini.net}"
#: Which of KanjiVG's radicals to colour: the one most dictionaries use, or the traditional one.
RADICALS = ("general", "tradit")

Pair = tuple[float, float]


def curves(path: str) -> tuple[Pair, list[tuple[Pair, Pair, Pair, Pair]]]:
    """An SVG path's start and its Bézier curves, all absolute. KanjiVG uses only M, C and S."""
    tokens = re.findall(r"[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)", path)
    start: Pair | None = None
    here: Pair = (0.0, 0.0)
    found: list[tuple[Pair, Pair, Pair, Pair]] = []
    at, command = 0, ""

    def pair(relative: bool) -> Pair:
        nonlocal at
        x, y = float(tokens[at]), float(tokens[at + 1])
        at += 2
        return (here[0] + x, here[1] + y) if relative else (x, y)

    while at < len(tokens):
        if tokens[at].isalpha():
            command = tokens[at]
            at += 1
        relative = command.islower()
        if command in "Mm" and start is None:
            start = here = pair(relative)
        elif command in "Cc" and start is not None:
            one, two, end = pair(relative), pair(relative), pair(relative)
            found.append((here, one, two, end))
            here = end
        elif command in "Ss" and start is not None:
            # The first handle mirrors the last curve's second one.
            last = found[-1] if found else None
            one = (2 * here[0] - last[2][0], 2 * here[1] - last[2][1]) if last else here
            two, end = pair(relative), pair(relative)
            found.append((here, one, two, end))
            here = end
        else:
            raise ValueError(f"unexpected {command!r} in the path {path!r}")
    if start is None or not found:
        raise ValueError(f"no stroke in the path {path!r}")
    return start, found


def centre_line(path: str) -> list[list[int]]:
    """A stroke's centre line as points in the interface's box, in the direction it is written."""
    scale = BOX / KANJIVG_BOX
    start, pieces = curves(path)
    points = [start]
    for a, b, c, d in pieces:
        reach = (math.dist(a, b) + math.dist(b, c) + math.dist(c, d)) * scale
        steps = max(1, math.ceil(reach / SPACING))
        for step in range(1, steps + 1):
            t = step / steps
            u = 1 - t
            points.append(tuple(u ** 3 * a[i] + 3 * u * u * t * b[i] + 3 * u * t * t * c[i] + t ** 3 * d[i]
                                for i in (0, 1)))
    line: list[list[int]] = []
    for x, y in points:
        point = [round(x * scale), round(TOP - y * scale)]
        if not line or line[-1] != point:
            line.append(point)
    return line


#: How a stroke leaves the paper, by the shape KanjiVG names it with: swept off it (払い), or flicked in
#: a hook (はね). Every other shape comes to a stop (止め).
SWEPT, FLICKED = "㇒㇏㇀㇓㇇㇋㇙㇊", "㇆㇚㇟㇖㇁㇂㇃㇈㇉㇡㇠㇌"
#: The same for kana, whose shapes KanjiVG does not name: a letter for each stroke, `s` swept, `h` flicked,
#: `.` stopped. Checked by eye against a textbook face. Voiced and small kana follow the plain one.
KANA_ENDS = dict(pair.split() for pair in """
あ ..s|い h.|う .s|え ..|お .s.|か hs.|き ..h.|く .|け h.s|こ h.|さ .h.|し s|す .s|せ .h.|そ .|た .s..|ち .s|つ s|て .|と ..
な .s..|に h..|ぬ ..|ね ..|の s|は h..|ひ .|ふ .h..|へ .|ほ h...|ま ...|み .s|む ...|め .s|も s..|や h..|ゆ .s|よ ..|ら .s
り hs|る .|れ .s|ろ s|わ .s|ゐ .|ゑ .|を ...|ん s|ゝ .|ア ss|イ s.|ウ ..s|エ ...|オ .hs|カ hs|キ ...|ク ss|ケ s.s|コ ..|サ ..s
シ ..s|ス s.|セ h.|ソ .s|タ ss.|チ s.s|ツ ..s|テ ..s|ト ..|ナ .s|ニ ..|ヌ s.|ネ .s..|ノ s|ハ s.|ヒ ..|フ s|ヘ .|ホ .h..|マ s.
ミ ...|ム ..|メ s.|モ ...|ヤ h.|ユ ..|ヨ ...|ラ .s|リ .s|ル ss|レ s|ロ ...|ワ .s|ヰ ....|ヱ ...|ヲ ..s|ン .s|ヽ .
""".replace("\n", "|").strip("|").split("|"))
SMALL = dict(zip("ぁぃぅぇぉっゃゅょゎゕゖァィゥェォッャュョヮヵヶ", "あいうえおつやゆよわかけアイウエオツヤユヨワカケ"))


def ends_of(character: str, shapes: list[str | None]) -> str:
    """How each stroke ends: `s` swept, `h` flicked, `.` stopped."""
    base = SMALL.get(character, unicodedata.normalize("NFD", character)[0])
    if base in KANA_ENDS:
        # What a voiced kana has beyond the plain one is its marks, which stop.
        return KANA_ENDS[base].ljust(len(shapes), ".")
    return "".join("." if not shape else "s" if shape[0] in SWEPT else "h" if shape[0] in FLICKED else "."
                   for shape in shapes)


def kanji_strokes(character: str, kanji: ElementTree.Element) -> dict:
    """One KanjiVG character: its centre lines in writing order, how each ends, and which are the radical."""
    paths = list(kanji.iter("path"))
    entry: dict = {"medians": [centre_line(path.attrib["d"]) for path in paths],
                   "ends": ends_of(character, [path.get(f"{KVG}type") for path in paths])}
    order = {path.attrib["id"]: index for index, path in enumerate(paths)}
    for kind in RADICALS:
        radical = sorted({order[path.attrib["id"]] for group in kanji.iter("g")
                          if group.get(f"{KVG}radical") == kind for path in group.iter("path")})
        if radical:
            entry["radStrokes"] = radical
            break
    return entry


def write_hanzi(payload: bytes, folder: Path, pin: dict) -> int:
    characters = 0
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        for member in archive:
            name = wanted(member, pin["licenceFile"])
            source = archive.extractfile(member) if name else None
            if name is None or source is None:
                continue
            (folder / name).write_bytes(source.read())
            characters += name.endswith(".json")
    if not (folder / pin["licenceFile"]).is_file():
        raise SystemExit(f"{pin['url']} carries no {pin['licenceFile']}; refusing to ship it without its licence")
    return characters


def write_kanjivg(payload: bytes, folder: Path, pin: dict) -> int:
    """KanjiVG's licence is a comment in its file, so its credit is written out from the pin."""
    characters = 0
    for kanji in ElementTree.fromstring(gzip.decompress(payload)).iter("kanji"):
        character = chr(int(kanji.attrib["id"].rsplit("_", 1)[1], 16))
        # A compatibility duplicate (U+F9A8 for 令) is not a character of its own.
        if ord(character) < FIRST_WRITTEN or unicodedata.normalize("NFC", character) != character:
            continue
        (folder / file_name(character)).write_text(
            json.dumps(kanji_strokes(character, kanji), separators=(",", ":")), encoding="utf-8")
        characters += 1
    (folder / pin["licenceFile"]).write_text(pin["credit"] + "\n", encoding="utf-8")
    return characters


WRITERS = {"zh": write_hanzi, "ja": write_kanjivg}


def check(folder: Path, pin: dict) -> str | None:
    """Why the folder is not the pinned dataset, or None when it is."""
    manifest = folder / MANIFEST
    if not manifest.is_file():
        return f"{folder} holds no stroke data"
    found = json.loads(manifest.read_text(encoding="utf-8")).get("dataset")
    if found != dataset_name(pin):
        return f"{folder} holds {found}, the pin names {dataset_name(pin)}"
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


def fetch(folder: Path, language: str, pin: dict) -> int:
    print(f"fetch    {pin['url']}")
    payload = read(pin["url"])
    digest = hashlib.sha256(payload).hexdigest()
    if digest != pin["sha256"]:
        raise SystemExit(f"MISMATCH {pin['url']}\n         expected {pin['sha256']}\n         found    {digest}")

    partial = folder.with_name(folder.name + ".part")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    characters = WRITERS[language](payload, partial, pin)
    (partial / MANIFEST).write_text(json.dumps({
        "dataset": dataset_name(pin), "licence": pin["licence"], "characters": characters,
    }, ensure_ascii=False) + "\n", encoding="utf-8")

    shutil.rmtree(folder, ignore_errors=True)
    partial.rename(folder)
    print(f"verified {dataset_name(pin)}: {characters} characters in {folder}")
    return characters


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("destination", nargs="?", type=Path, help="default: vendor/strokes in this checkout")
    parser.add_argument("--pin", type=Path, default=PIN)
    parser.add_argument("--check", action="store_true", help="verify only; never touch the network")
    parser.add_argument("--force", action="store_true", help="fetch even when the directory verifies")
    arguments = parser.parse_args(argv)

    destination = arguments.destination or laptop_destination()
    failed = False
    for language, pin in json.loads(arguments.pin.read_text(encoding="utf-8"))["datasets"].items():
        folder = destination / language
        problem = check(folder, pin)
        if problem is None and not arguments.force:
            print(f"ok       {dataset_name(pin)} in {folder}")
        elif arguments.check:
            if problem:
                print(problem, file=sys.stderr)
                failed = True
        else:
            fetch(folder, language, pin)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
