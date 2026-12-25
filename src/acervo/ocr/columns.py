"""The two ways an engine's reading order goes wrong on a page, put right. Everywhere else its order is kept.

**A sentence another column interrupts.** Where a map, a picture's labels or a second page stands beside the text, some
of them can be read between two lines of one sentence: *我们去了* / *Beijing* / *Shanghai* / *很多地方*. Tapping
that sentence then selects half of it, with the labels in. It is repaired only where the page leaves no doubt: the
paragraph stops at the full width of its column without ending a sentence, everything read next lies wholly beside it
and not on its last line, and after that comes text of the same size right under it. That text is joined to the
paragraph, and what stood between them follows it.

**Columns read from the left.** Vertical Chinese and Japanese runs from right to left, always. Asked about several
languages at once, Vision can read the columns the other way round, with every character right and every sentence
wrong. A run of columns side by side, each to the right of the one before, is turned round.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, replace
from itertools import groupby
from typing import Callable, Sequence

from acervo.models.results import OcrWord

# How far under a paragraph its next line may start, and how much their sizes may differ, in heights of its text.
BELOW = 1.6
SIZE = 0.25


@dataclass
class _Paragraph:
    words: list[OcrWord]
    left: float
    top: float
    right: float
    bottom: float
    size: float


def rejoined(words: Sequence[OcrWord], ends: Callable[[str], bool]) -> list[OcrWord]:
    """The words with interrupted paragraphs joined. `ends` says whether a text ends a sentence."""
    paragraphs = [_paragraph(list(group)) for _, group in groupby(words, key=lambda word: word.paragraph)]
    if any(paragraph is None for paragraph in paragraphs):
        return list(words)
    at = 0
    while at < len(paragraphs):
        here = paragraphs[at]
        tail = "".join(word.text for word in here.words[-4:])  # a stop and the quotes closing after it
        further = None if ends(tail) else _continuation(here, paragraphs[at + 1:])
        if further is None:
            at += 1
            continue
        paragraphs[at] = _joined(here, paragraphs.pop(at + 1 + further))
    return [word for paragraph in paragraphs for word in paragraph.words]


def right_to_left(words: Sequence[OcrWord]) -> list[OcrWord]:
    """The words with every run of vertical columns that was read from the left turned round."""
    ordered: list[OcrWord] = []
    run: list[list[OcrWord]] = []
    for line in [*printed_lines(words), []]:
        if run and not (line and _column(line) and _next_on_the_right(run[-1], line)):
            ordered += _turned(run)
            run = []
        run.append(line)
    return ordered + [word for line in run for word in line]


def printed_lines(words: Sequence[OcrWord]) -> list[list[OcrWord]]:
    """The words, a printed line at a time."""
    lines: list[list[OcrWord]] = []
    ended = True
    for word in words:
        if ended or word.paragraph != lines[-1][-1].paragraph:
            lines.append([])
        lines[-1].append(word)
        ended = word.break_after in ("eol", "hyphen")
    return lines


def downwards(first: Sequence[tuple[float, float]], last: Sequence[tuple[float, float]]) -> bool:
    """Whether a line runs down its page: its last word is further below its first than beside it, in the first
    word's own frame, so a photo taken sideways is no different."""
    x = sum(corner[0] for corner in last) / 4 - sum(corner[0] for corner in first) / 4
    y = sum(corner[1] for corner in last) / 4 - sum(corner[1] for corner in first) / 4

    def towards(corner: tuple[float, float]) -> float:
        dx, dy = corner[0] - first[0][0], corner[1] - first[0][1]
        return abs(x * dx + y * dy) / (math.hypot(dx, dy) or 1.0)

    return towards(first[3]) > towards(first[1])


def _column(line: list[OcrWord]) -> bool:
    if len(line) < 2 or any(len(word.polygon) != 4 for word in line):
        return False
    return downwards(line[0].polygon, line[-1].polygon)


def _next_on_the_right(line: list[OcrWord], other: list[OcrWord]) -> bool:
    """Whether `other` is the column just right of `line`, beside it rather than above or below."""
    if not _column(line):
        return False
    width = max(math.dist(word.polygon[0], word.polygon[1]) for word in line)
    (left, top, right, bottom), (start, over, _, under) = _box(line), _box(other)
    shared = min(bottom, under) - max(top, over)
    return left < start <= right + 1.5 * width and shared >= 0.5 * min(bottom - top, under - over)


def _turned(run: list[list[OcrWord]]) -> list[OcrWord]:
    """The run from its last column to its first, as one paragraph: which columns share one is part of what was read
    the wrong way round."""
    if len(run) < 2:
        return [word for line in run for word in line]
    paragraph = run[0][0].paragraph
    turned: list[OcrWord] = []
    for line in reversed(run):
        turned += [replace(word, paragraph=paragraph) for word in line[:-1]]
        turned.append(replace(line[-1], paragraph=paragraph, break_after="eol"))
    return turned


def _box(words: Sequence[OcrWord]) -> tuple[float, float, float, float]:
    xs = [x for word in words for x, _ in word.polygon]
    ys = [y for word in words for _, y in word.polygon]
    return min(xs), min(ys), max(xs), max(ys)


def _continuation(here: _Paragraph, later: list[_Paragraph]) -> int | None:
    """Which later paragraph goes on where `here` stops, when at least one that does not was read before it."""
    for number, other in enumerate(later):
        beside = other.left >= here.right or other.right <= here.left
        if beside:
            middle = (other.top + other.bottom) / 2
            if here.bottom - here.size <= middle <= here.bottom and 0 <= other.left - here.right <= 2 * here.size:
                return None  # the same line, read as two paragraphs
            continue
        gap = other.top - here.bottom
        shared = min(here.right, other.right) - max(here.left, other.left)
        under = -0.5 * here.size <= gap <= BELOW * here.size
        alike = abs(other.size - here.size) <= SIZE * here.size
        aligned = shared >= 0.5 * min(here.right - here.left, other.right - other.left)
        full = here.right >= other.right - here.size
        return number if number and under and alike and aligned and full else None
    return None


def _joined(here: _Paragraph, further: _Paragraph) -> _Paragraph:
    last = here.words[-1]
    paragraph = last.paragraph
    words = [*here.words[:-1], last if last.break_after == "hyphen" else replace(last, break_after="eol")]
    words += [replace(word, paragraph=paragraph) for word in further.words]
    return _Paragraph(words, min(here.left, further.left), here.top, max(here.right, further.right),
                      further.bottom, here.size)


def _paragraph(words: list[OcrWord]) -> _Paragraph | None:
    if any(len(word.polygon) != 4 for word in words):
        return None
    size = statistics.median(math.dist(word.polygon[0], word.polygon[3]) for word in words)
    return _Paragraph(words, *_box(words), size)
