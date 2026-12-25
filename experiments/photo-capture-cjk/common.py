"""Where the photos, the true text and Vision's recorded answers are, for every script here.

A photo comes from one of two places: `tests/fixtures/photo-capture-cjk/` holds the ones that may be shared, and
`private/`, which is ignored, holds the rest. Each place has `truth.txt`, its photos, and `vision/` with one recorded
answer per photo and set of hints. The Spanish photos of the first spike are read too, to show that a change made for
these languages leaves them alone.

`truth.txt`: `== photo | language | kind`, then one sentence a line, as printed.

    [word]            a tap, and the word a learner meant by it
    [word=a|b]        the same, where the dictionary form differs or several answers are as good
    ~ at the start    the photo's edge cuts this sentence: its characters count, its boundaries do not
    # at the start    a heading, a sign or a menu line, not a sentence: only its taps count
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from acervo.models.google_vision import parse
from acervo.models.results import OcrWord

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SHARED = ROOT / "tests" / "fixtures" / "photo-capture-cjk"
PRIVATE = HERE / "private"
SPANISH = ROOT / "tests" / "fixtures" / "photo-capture"
SPACE = re.compile(r"\s+")


@dataclass
class Tap:
    id: str
    language: str
    kind: str
    sentence: int
    start: int  # where the word is in its sentence
    end: int
    accept: list[str]


@dataclass
class Sentence:
    text: str
    whole: bool  # neither cut by the frame nor a heading
    heading: bool


@dataclass
class Photo:
    name: str
    path: Path
    language: str
    kind: str
    shared: bool
    sentences: list[Sentence] = field(default_factory=list)
    taps: list[Tap] = field(default_factory=list)

    def recording(self, hints: str) -> Path:
        return (SHARED if self.shared else PRIVATE) / "vision" / f"{self.name}.{hints}.json"


def photos(kinds: set[str] | None = None) -> list[Photo]:
    found: list[Photo] = []
    for root in (SHARED, PRIVATE):
        truth = root / "truth.txt"
        if not truth.exists():
            continue
        for line in truth.read_text(encoding="utf-8").splitlines():
            if line.startswith("== "):
                name, language, kind = [part.strip() for part in line[3:].split("|")]
                path = root / name if root == SHARED else root / "photos" / name
                found.append(Photo(Path(name).stem, path, language, kind, root == SHARED))
            elif line.strip():
                _sentence(found[-1], line.strip())
    return [photo for photo in found if kinds is None or photo.kind in kinds]


def _sentence(photo: Photo, line: str) -> None:
    mark = line[0] if line[:2] in ("~ ", "# ") else ""
    body, text, at = line[2:] if mark else line, "", 0
    number = len(photo.sentences)
    for found in re.finditer(r"\[([^\]=]+)(?:=([^\]]+))?\]", body):
        text += body[at:found.start()]
        word = found[1]
        photo.taps.append(Tap(f"{photo.name}#{len(photo.taps)}", photo.language, photo.kind, number,
                              len(text), len(text) + len(word), (found[2] or word).split("|")))
        text += word
        at = found.end()
    photo.sentences.append(Sentence(text + body[at:], not mark, mark == "#"))


def spanish() -> list[Photo]:
    rows = json.loads((SPANISH / "manifest.json").read_text(encoding="utf-8"))["images"]
    return [Photo("es-" + Path(row["file"]).stem, SPANISH / row["file"], "es", row["kind"], False) for row in rows]


def answer(photo: Photo, hints: str = "own") -> dict:
    return json.loads(photo.recording(hints).read_text(encoding="utf-8"))


def words(photo: Photo, hints: str = "own") -> tuple[list[OcrWord], int, int, tuple[str, ...]]:
    return parse(answer(photo, hints))


_SAME = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "〜": "~", "～": "~", "・": "·", "，": ",", "。": ".",
                       "、": ",", "—": "-", "－": "-"})


def folded(text: str) -> str:
    """Text as it is compared: width, quote shape and spaces set aside, since the print varies in all three."""
    return SPACE.sub("", unicodedata.normalize("NFKC", text.translate(_SAME)).translate(_SAME))
