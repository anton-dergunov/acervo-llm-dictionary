"""A Cantonese reading's IPA, derived by table: `hok6 saang1` → `/hɔːk̚˨ saːŋ˥/`.

Jyutping is phonemic, as Pinyin is, so a transcription derived from a checked reading is as right as
the reading and always in one notation. Compose writes this instead of asking a model
(`docs/features/articles.md`, "Readings").

The values are the ones Wiktionary's Cantonese transcriptions give each syllable (Hong Kong and
Guangzhou), written in `mandarin_ipa.py`'s notation:

- Syllables are separated by spaces, and a syllable's tone letters follow it: 1 `˥`, 2 `˧˥`, 3 `˧`,
  4 `˨˩`, 5 `˩˧`, 6 `˨`. A level tone is one letter, on a syllable ending in a stop too.
- A non-syllabic vowel is marked with `̯`, and affricates have no tie bar (`ts`, `tsʰ`).
- Vowel length is written, because it separates words: 三 `saːm˥`, 心 `sɐm˥`. Final stops are unreleased.

`None` for a reading that is not Jyutping: the field is left empty, never guessed. Imports only
`acervo.jyutping`.
"""

from __future__ import annotations

from acervo.jyutping import Syllable, jyutping_syllables

TONE_LETTERS = {1: "˥", 2: "˧˥", 3: "˧", 4: "˨˩", 5: "˩˧", 6: "˨"}

INITIALS = {
    "": "",
    "b": "p", "p": "pʰ", "m": "m", "f": "f",
    "d": "t", "t": "tʰ", "n": "n", "l": "l",
    "g": "k", "k": "kʰ", "ng": "ŋ", "h": "h",
    "gw": "kʷ", "kw": "kʷʰ", "w": "w",
    "z": "ts", "c": "tsʰ", "s": "s", "j": "j",
}

CODAS = {
    "": "", "i": "i̯", "u": "u̯", "y": "y̯", "m": "m", "n": "n", "ng": "ŋ",
    "p": "p\u031a", "t": "t\u031a", "k": "k\u031a",
}

# Each final as (vowel, coda). `ei`, `ou`, `ing`, `ik`, `ung`, `uk` and the `eo` finals have another vowel
# than their letter has elsewhere, and a short one.
FINALS: dict[str, tuple[str, str]] = {
    **{f"aa{coda}": ("aː", coda) for coda in ("", "i", "u", "m", "n", "ng", "p", "t", "k")},
    **{f"a{coda}": ("ɐ", coda) for coda in ("", "i", "u", "m", "n", "ng", "p", "t", "k")},
    **{f"e{coda}": ("ɛː", coda) for coda in ("", "u", "m", "n", "ng", "p", "t", "k")},
    **{f"i{coda}": ("iː", coda) for coda in ("", "u", "m", "n", "p", "t")},
    **{f"o{coda}": ("ɔː", coda) for coda in ("", "i", "m", "n", "ng", "p", "t", "k")},
    **{f"u{coda}": ("uː", coda) for coda in ("", "i", "m", "n", "p", "t")},
    **{f"oe{coda}": ("œː", coda) for coda in ("", "n", "ng", "t", "k")},
    **{f"yu{coda}": ("yː", coda) for coda in ("", "n", "t")},
    "ei": ("e", "i"), "ou": ("o", "u"),
    "ing": ("ɪ", "ng"), "ik": ("ɪ", "k"), "ung": ("ʊ", "ng"), "uk": ("ʊ", "k"),
    "eoi": ("ɵ", "y"), "eon": ("ɵ", "n"), "eot": ("ɵ", "t"),
    "m": ("m̩", ""), "ng": ("ŋ̩", ""),
}


def syllable_ipa(syllable: Syllable) -> str:
    """One syllable's broad IPA with its tone letters: `sik6` → `sɪk̚˨`."""
    vowel, coda = FINALS[syllable.final]
    return INITIALS[syllable.initial] + vowel + CODAS[coda] + TONE_LETTERS[syllable.tone]


def cantonese_ipa(reading: str) -> str | None:
    """The broad IPA of a Jyutping reading; `None` when it is not one."""
    syllables = jyutping_syllables(reading)
    if syllables is None:
        return None
    return "/" + " ".join(syllable_ipa(syllable) for syllable in syllables) + "/"
