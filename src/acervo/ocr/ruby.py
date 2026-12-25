"""Small readings printed over a line, left out of the page: furigana over Japanese, Pinyin over Chinese.

An engine reads them as lines of their own and puts them between the lines of the sentence, so the sentence is cut
where one falls: *昨日、友だちと* / *えいが* / *映画を見た*. They say how the line under them is read and are never part
of its text, so they are dropped before the text is built. A tap on one finds the word under
it, which is the nearest one left (`web/src/photoText.ts`).

Three things make a line a reading, and all three are asked for:

- **what it is written in:** hiragana, or Latin letters most of whose words carry a tone mark. A subtitle in English
  over a Chinese sign is as small and as near, and stays;
- **its size:** at most `SMALL` of the line under it;
- **its place:** right above that line, no further off than `NEAR` of its height.

Half of the line's words have to pass, since one word's outline may be drawn too large. The two numbers come from
`experiments/photo-capture-cjk/`: readings were 0.23–0.70 of the line under them, nearly all below 0.65, and at most 0.41
from it; the nearest English over Chinese was 0.52 away. Only text that runs across is looked at. Furigana beside a
column is not found: the one page that had it was not read well enough to have anything to keep.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Sequence

from acervo.models.results import OcrWord
from acervo.ocr.columns import printed_lines

SMALL = 0.65
NEAR = 0.45

HAN = re.compile(r"[々〇\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")
_HIRAGANA = re.compile(r"[\u3041-\u309fー]+")
_LETTER = re.compile(r"\w")


def without_readings(words: Sequence[OcrWord]) -> list[OcrWord]:
    """The words of the page itself, in the order they came."""
    lines = printed_lines(words)
    bases = [word for word in words if HAN.search(word.text) and _quad(word)]
    if not bases:
        return list(words)
    return [word for line in lines if not _reading(line, bases) for word in line]


def _reading(line: list[OcrWord], bases: list[OcrWord]) -> bool:
    spoken = [word for word in line if _LETTER.search(word.text)]
    if not spoken or not all(_quad(word) for word in spoken):
        return False
    if not all(_HIRAGANA.fullmatch(word.text) for word in spoken):
        toned = sum(1 for word in spoken if word.text.isalpha() and _latin(word.text) and _marked(word.text))
        if 2 * toned <= len(spoken) or HAN.search("".join(word.text for word in spoken)):
            return False
    over = sum(1 for word in spoken if any(_over(word, base) for base in bases if base not in line))
    return 2 * over >= len(spoken)


def _latin(text: str) -> bool:
    return unicodedata.name(text[0], "").startswith("LATIN")


def _marked(text: str) -> bool:
    return any(unicodedata.combining(letter) for letter in unicodedata.normalize("NFD", text))


def _quad(word: OcrWord) -> bool:
    return len(word.polygon) == 4 and _across(word) > 0 and _down(word) > 0


def _across(word: OcrWord) -> float:
    return math.dist(word.polygon[0], word.polygon[1])


def _down(word: OcrWord) -> float:
    return math.dist(word.polygon[0], word.polygon[3])


def _over(small: OcrWord, base: OcrWord) -> bool:
    """Whether `small` is a small line's word right above `base`, in the base's own frame, so a tilted page is no
    different. A column's word is taller than it is wide, and is nobody's base."""
    width, height = _across(base), _down(base)
    if height > 1.3 * width and len(base.text) > 1:
        return False
    if _down(small) > SMALL * height:
        return False
    origin, right, _, under = base.polygon
    x = sum(corner[0] for corner in small.polygon) / 4 - origin[0]
    y = sum(corner[1] for corner in small.polygon) / 4 - origin[1]
    along = (x * (right[0] - origin[0]) + y * (right[1] - origin[1])) / width
    below = (x * (under[0] - origin[0]) + y * (under[1] - origin[1])) / height
    gap = -below - _down(small) / 2
    return below < 0 and gap <= NEAR * height and -0.3 * height <= along <= width + 0.3 * height
