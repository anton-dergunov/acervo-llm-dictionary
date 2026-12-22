"""Where a story word's form is in a text, folded the way the reader (`storySpans`) folds it.

Two things make the same word look different in two strings, and neither should cost its mark:

- **Case and accents.** A word starting a sentence is capitalised, and `panaderia` is `panadería`
  typed without its accent. A letter that decomposes into a base and its marks is compared as the base.
- **Optional vowel marks.** Arabic and Hebrew are written with or without their short vowels, so the
  writer may report `عَطْشَان` for a text saying `عطشان`, or the reverse. Those marks, and the
  tatweel that stretches an Arabic word, are left out of the comparison. Only those: a Thai vowel or
  a Devanagari matra is part of the spelling, and dropping it would match another word.

Both are dropped from a folded copy that remembers where each of its characters came from, so a match
is cut from the original text exactly as it is written there.

Whole words are the reader's rule, and the reader finds words with the browser's word segmenter,
which Python does not have. `marks` approximates it from the scripts around a match: a letter
beside it blocks the mark only in a script written with spaces between words, so in Thai, Chinese or
Japanese running text a form is found wherever it is, a Korean form may be followed by its particle
(`고양이가`), and an Arabic or Hebrew one preceded by its prefixes, marked with them (`الكلب`). It
accepts slightly more than the reader marks there; elsewhere it is the same.
"""

from __future__ import annotations

import re
import unicodedata

TATWEEL = "ـ"
# The vowel points and cantillation of Hebrew, and the harakat, Quranic marks and extended vowel
# signs of Arabic: written or left out at will, so never what tells two words apart.
OPTIONAL_MARKS = (
    (0x0591, 0x05C7), (0x0610, 0x061A), (0x064B, 0x065F), (0x0670, 0x0670),
    (0x06D6, 0x06ED), (0x08D3, 0x08FF),
)
# Scripts written without spaces between words (Han, kana, Thai, Lao, Khmer, Myanmar), and Hangul,
# whose particles and endings are written onto the word before them.
UNSPACED = (
    (0x0E00, 0x0EFF), (0x1000, 0x109F), (0x1780, 0x17FF), (0x3040, 0x30FF), (0x31F0, 0x31FF),
    (0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF), (0xFF66, 0xFF9F), (0x20000, 0x3FFFF),
)
HANGUL = ((0x1100, 0x11FF), (0x3130, 0x318F), (0xAC00, 0xD7AF))
# What Arabic and Hebrew write onto the front of a word: Arabic's "and"/"so" (و ف), "with", "like",
# "to" (ب ك ل), the future's س and the article ال, with ل + ال written لل; Hebrew's ו ה ב כ ל מ ש, up
# to three. Compared folded. The reader's `PROCLITIC` in `selectors.ts` is the same.
PROCLITIC = re.compile("(?:[\u0648\u0641]?(?:[\u0628\u0643\u0644]?\u0627\u0644|\u0644\u0644|[\u0628\u0643\u0644\u0633])?"
                       "|[\u05D5\u05D4\u05D1\u05DB\u05DC\u05DE\u05E9]{1,3})")


def _within(character: str, ranges: tuple[tuple[int, int], ...]) -> bool:
    point = ord(character)
    return any(low <= point <= high for low, high in ranges)


def _optional(character: str) -> bool:
    return character == TATWEEL or (
        unicodedata.category(character) == "Mn" and _within(character, OPTIONAL_MARKS))


def fold(value: str) -> tuple[str, list[int]]:
    """`value` lowercased, without accents or optional vowel marks, and for each folded character the
    index in `value` it came from (one more entry, `len(value)`, closes the last)."""
    flat: list[str] = []
    at: list[int] = []
    for index, character in enumerate(value):
        if _optional(character):
            continue
        bare = "".join(one for one in unicodedata.normalize("NFD", character)
                       if unicodedata.category(one) != "Mn")
        # A letter that is not one base and its marks is left as it is.
        bare = (bare if len(bare) == 1 else character).lower()
        flat.append(bare)
        at.extend([index] * len(bare))
    at.append(len(value))
    return "".join(flat), at


def _wordish(character: str) -> bool:
    return character.isalnum() or unicodedata.category(character).startswith("M")


def _blocks(neighbour: str, *, after: bool, last: str) -> bool:
    """Whether this character beside a match makes it part of a longer word."""
    if not _wordish(neighbour) or _within(neighbour, UNSPACED):
        return False
    # A Korean word is followed by its particle with no space.
    return not (after and _within(neighbour, HANGUL) and _within(last, HANGUL))


def _prefixed_from(text: str, begin: int) -> int | None:
    """Where the word holding `begin` starts, when its letters before `begin` are only its prefixes.
    The reader marks that whole written word (`الكلب`), so a bold run never splits an Arabic word."""
    start = begin
    while start and _wordish(text[start - 1]):
        start -= 1
    prefix, _ = fold(text[start:begin])
    return start if prefix and PROCLITIC.fullmatch(prefix) else None


def found(form: str, text: str) -> list[tuple[int, int]]:
    """Every place in `text` the reader would mark `form`, as [start, end) offsets into `text`."""
    needle, _ = fold(form.strip())
    flat, at = fold(text)
    if not needle:
        return []
    spans: list[tuple[int, int]] = []
    start = flat.find(needle)
    while start >= 0:
        begin, end = at[start], at[start + len(needle)]
        before = text[begin - 1] if begin else ""
        after = text[end] if end < len(text) else ""
        opens: int | None = begin
        if before and _blocks(before, after=False, last=""):
            opens = _prefixed_from(text, begin)
        if opens is not None and not (after and _blocks(after, after=True, last=text[end - 1])):
            spans.append((opens, end))
        start = flat.find(needle, start + 1)
    return spans


def marks(form: str, text: str) -> bool:
    """Whether the reader would mark `form` somewhere in `text`."""
    return bool(found(form, text))


def spelled(form: str, text: str) -> str | None:
    """`form` as `text` spells it, where it is in it at all (whole word or not), or None.

    A writer reporting `عَائِلَة` for a text saying `عائلة` used the word; what is stored is the text's
    spelling, so the form is always verbatim in the text it marks."""
    needle, _ = fold(form.strip())
    flat, at = fold(text)
    start = flat.find(needle) if needle else -1
    if start < 0:
        return None
    return text[at[start]:at[start + len(needle)]]
