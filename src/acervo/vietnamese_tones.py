"""Vietnamese tones, read twice: from the spelling and from a transcription, so the two can be compared.

Vietnamese spelling says exactly which of the six tones each syllable has (`mà` falling, `má` rising, no
mark level), so it is the reference a transcription is held to. A transcription writes the tone in
Chao letters after the syllable (`/maː˨˩/`), with a glottal mark for the two broken tones. What maps
to no tone here — accents over the vowel, a contour no Vietnamese tone has — is unreadable, never a guess.

Thai has no counterpart on purpose: its spelling does not state the tone by itself, and a mid-tone
syllable is right with no tone letter in one notation, so there is nothing exact to compare with
(`experiments/readings-and-tones/`). Imports nothing of Acervo's.
"""

from __future__ import annotations

import re
import unicodedata
from typing import NamedTuple

# The tone each combining mark spells; a syllable with none of them is level (`ngang`).
SPELLED = {"\u0300": "huyền", "\u0301": "sắc", "\u0309": "hỏi", "\u0303": "ngã", "\u0323": "nặng"}

_LEVEL = {"˥": "5", "˦": "4", "˧": "3", "˨": "2", "˩": "1"}

# Chao contours as the drafts and Wiktionary write them, Hanoi and Saigon both. A glottal mark
# separates the broken tones (`ngã`, `nặng`) from the contours they share with the others.
_CONTOUR = {
    "3": "ngang", "33": "ngang", "44": "ngang",
    "21": "huyền", "22": "huyền", "32": "huyền", "11": "huyền",
    "35": "sắc", "45": "sắc", "24": "sắc", "34": "sắc",
    "31": "hỏi", "313": "hỏi", "312": "hỏi", "323": "hỏi", "214": "hỏi",
}

# A run of tone letters ends a syllable, unless a glottal mark or another tone letter follows.
_AFTER_TONE = re.compile(r"([˥-˩]+)(?=[^\s˥-˩ˀʔ.])")
_GAP = re.compile(r"[\s.‿]+")
_CREAKY = "\u0330"
# What follows a syllable's last sound: tone letters, glottal marks and diacritics such as `̚`.
_TONE_MARKS = re.compile(r"[˥-˩ˀʔ\u0300-\u036f]")
_CHECKED = re.compile(r"[ptkc]$")


class Verdict(NamedTuple):
    kind: str
    """`match`, `differ` (a syllable's tone is not the spelled one), `missing` (no `differ`, and some
    syllable has no tone this can read), `uncounted` (not as many syllables as the spelling) or `none`
    (no transcription)."""
    want: list[str]
    got: list[str | None]


def spelled(word: str) -> list[str]:
    """The tone of each space-separated syllable of `word`, from its marks."""
    return [next((SPELLED[mark] for mark in unicodedata.normalize("NFD", syllable) if mark in SPELLED), "ngang")
            for syllable in word.split()]


def syllables(ipa: str) -> list[str]:
    """A transcription's syllables, cut at spaces and dots and after a run of tone letters."""
    text = ipa.strip().strip("/[]")
    return [part for part in _GAP.split(_AFTER_TONE.sub(r"\1 ", text)) if part]


def tone_of(syllable: str) -> str | None:
    """The tone a transcribed syllable's Chao letters say, or `None` when they say none."""
    contour = "".join(_LEVEL[letter] for letter in syllable if letter in _LEVEL)
    if not contour:
        return None
    # A glottal mark *opening* a syllable is a consonant, not a tone: a glottal stop (`ʔan˧`) or a
    # preglottalised `b` or `d` (`ˀbiəŋ˧˥`). A creaky vowel (`mḛt`) is the nặng tone's other notation.
    body = unicodedata.normalize("NFD", syllable.lstrip("ˈˌ"))
    glottal = "ˀ" in body[1:] or "ʔ" in body[1:] or _CREAKY in body
    if glottal:
        if contour[-1] in "45":
            return "ngã"
        if contour in ("312", "313", "323"):
            return "hỏi"
        return "nặng" if contour[-1] in "12" or contour == "3" else None
    # A syllable closed by a stop takes only sắc or nặng, so a low fall there is nặng, glottal mark
    # or not (`họp` /hɔp˨˩/).
    if contour[-1] in "12" and _CHECKED.search(_TONE_MARKS.sub("", body)):
        return "nặng"
    return _CONTOUR.get(contour)


def verdict(headword: str, ipa: str | None) -> Verdict:
    """How a transcription's tones stand against the headword's spelling."""
    want = spelled(headword)
    if not (ipa or "").strip():
        return Verdict("none", want, [])
    got = [tone_of(syllable) for syllable in syllables(ipa or "")]
    if len(got) != len(want):
        return Verdict("uncounted", want, got)
    if any(have is not None and have != wanted for have, wanted in zip(got, want)):
        return Verdict("differ", want, got)
    return Verdict("missing" if None in got else "match", want, got)
