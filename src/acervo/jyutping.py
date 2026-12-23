"""Jyutping as the server reads it: a Cantonese reading cut into syllables, each an initial, a final and a tone.

Jyutping writes the tone as a digit after the letters (`hok6 saang1`) and has no marked form, so
nothing here converts. What it does settle is whether a reading *is* Jyutping: every syllable must be
an initial and a final the romanisation has, with a tone from 1 to 6. That keeps out Pinyin with
digits (`xue2 sheng5`), Yale (`hohk saang`) and a syllable whose tone was left off.

`web/src/jyutping.ts` reads the same shape for display, without the tables: what is stored has been
through here or was typed by its owner. Imports nothing of Acervo's.
"""

from __future__ import annotations

import re
from typing import NamedTuple

# Two-letter initials first, so `gwai` is `gw` + `ai` and `ngo` is `ng` + `o`.
INITIALS = ("ng", "gw", "kw", "b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h", "w", "z", "c", "s", "j")

# The finals of the Linguistic Society of Hong Kong's scheme, with the ones only colloquial words
# use (`em`, `up`, `oet`). `m` and `ng` are syllables by themselves (唔 `m4`, 五 `ng5`).
FINALS = frozenset((
    "aa aai aau aam aan aang aap aat aak "
    "a ai au am an ang ap at ak "
    "e ei eu em en eng ep et ek "
    "i iu im in ing ip it ik "
    "o oi ou om on ong op ot ok "
    "u ui um un ung up ut uk "
    "oe oen oeng oet oek eoi eon eot "
    "yu yun yut m ng"
).split(" "))

_SYLLABLE = re.compile(r"([a-z]+)([1-6])")
# A phrase's comma and the spaces round it separate syllables and are no part of the reading.
_GAP = re.compile(r"[\s,，、]+")


class Syllable(NamedTuple):
    initial: str
    """Empty where the syllable opens with its vowel (`oi3`) or is `m` or `ng` alone."""
    final: str
    tone: int

    @property
    def text(self) -> str:
        return f"{self.initial}{self.final}{self.tone}"


def is_cantonese(language: str) -> bool:
    lower = language.lower()
    return bool(re.match(r"^(yue|zh-yue)\b", lower))


def _cut(letters: str) -> tuple[str, str] | None:
    if letters in FINALS:
        return "", letters
    for initial in INITIALS:
        if letters.startswith(initial) and letters[len(initial):] in FINALS:
            return initial, letters[len(initial):]
    return None


def jyutping_syllables(reading: str) -> list[Syllable] | None:
    """A Cantonese reading as syllables, spaced or run together (`hok6saang1`), or `None` when any part
    of it is not Jyutping."""
    joined = _GAP.sub("", reading).lower()
    if not joined or not re.fullmatch(rf"(?:{_SYLLABLE.pattern})+", joined):
        return None
    syllables: list[Syllable] = []
    for letters, tone in _SYLLABLE.findall(joined):
        cut = _cut(letters)
        if cut is None:
            return None
        syllables.append(Syllable(*cut, int(tone)))
    return syllables


def spaced_jyutping(reading: str) -> str | None:
    """The reading as it is stored: lower case, one space between syllables. `None` when not Jyutping."""
    syllables = jyutping_syllables(reading)
    return " ".join(syllable.text for syllable in syllables) if syllables else None
