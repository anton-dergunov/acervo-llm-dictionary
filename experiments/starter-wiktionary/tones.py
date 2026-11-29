"""Tones apart from segments, for the two vocabularies whose transcription must carry them.

Vietnamese spelling says the tone of every syllable (`mà` falling), so it is the reference there; Thai
spelling does not say it by itself, so Wiktionary's transcription is. Both notations in the drafts (Chao
letters, diacritics) map to one tone name. Anything that maps to nothing is `unread`, never a guess.
"""

from __future__ import annotations

import re
import unicodedata

VI = {"̀": "huyền", "́": "sắc", "̉": "hỏi", "̃": "ngã", "̣": "nặng"}


def vi_spelled(word: str) -> list[str]:
    return [next((VI[c] for c in unicodedata.normalize("NFD", s) if c in VI), "ngang") for s in word.split()]


def syllables(ipa: str) -> list[str]:
    """Syllables by the spaces and dots a transcription carries; tone letters close one."""
    text = ipa.strip().strip("/[]")
    text = re.sub(r"([˥-˩]+)(?=[^\s˥-˩ˀʔ.])", r"\1 ", text)
    return [s for s in re.split(r"[\s.]+", text) if s]


_LEVEL = {"˥": 5, "˦": 4, "˧": 3, "˨": 2, "˩": 1}


def vi_tone(syllable: str) -> str | None:
    chao = "".join(str(_LEVEL[c]) for c in syllable if c in _LEVEL)
    glottal = "ˀ" in syllable or "ʔ" in syllable.rstrip("ʔ˥˦˧˨˩ˀ")[-1:] or "ʔ" in syllable[-3:]
    if not chao:
        return None
    if glottal:
        if chao[-1] in "45":
            return "ngã"
        return "hỏi" if chao in ("312", "313", "323") else "nặng" if chao[-1] in "12" or chao == "3" else None
    known = {"3": "ngang", "33": "ngang", "44": "ngang", "21": "huyền", "22": "huyền", "32": "huyền", "11": "huyền",
             "35": "sắc", "45": "sắc", "24": "sắc", "34": "sắc", "31": "hỏi", "313": "hỏi", "312": "hỏi", "323": "hỏi"}
    return known.get(chao)


TH_MARK = {"̀": "low", "̂": "falling", "́": "high", "̌": "rising"}
TH_CHAO = {"3": "mid", "33": "mid", "32": "mid", "21": "low", "22": "low", "11": "low", "20": "low", "51": "falling", "41": "falling", "42": "falling", "43": "falling",
           "44": "high", "45": "high", "55": "high", "343": "high", "24": "rising", "14": "rising", "214": "rising", "114": "rising", "15": "rising", "13": "rising", "213": "rising"}


def th_tone(syllable: str) -> str | None:
    chao = "".join(str(_LEVEL[c]) for c in syllable if c in _LEVEL)
    if chao:
        return TH_CHAO.get(chao)
    for c in unicodedata.normalize("NFD", syllable):
        if c in TH_MARK:
            return TH_MARK[c]
    return "unmarked"


def compare(vocabulary: str, headword: str, ipa: str, wiktionary: list[str]) -> dict:
    """`ok`, `missing`, `wrong`, `unread` or `uncounted`, per syllable counted up to the word."""
    if vocabulary == "vi-VN":
        want = vi_spelled(headword)
        got = [vi_tone(s) for s in syllables(ipa)]
        if len(got) != len(want):
            return {"tone": "syllables-differ", "want": want, "got": got}
        bare = [g is None for g in got]
        if all(bare):
            return {"tone": "missing", "want": want, "got": got}
        bad = [(w, g) for w, g in zip(want, got) if g is not None and g != w]
        return {"tone": "wrong" if bad else "missing-some" if any(bare) else "ok", "want": want, "got": got}
    want = [th_tone(s) for s in syllables(wiktionary[0])] if wiktionary else []
    got = [th_tone(s) for s in syllables(ipa)]
    if not want or len(got) != len(want):
        return {"tone": "syllables-differ" if want else "no-reference", "want": want, "got": got}
    if all(g == "unmarked" for g in got) and any(w != "mid" for w in want):
        return {"tone": "missing", "want": want, "got": got}
    parts = syllables(ipa)
    weak = [g == "unmarked" and w in ("low", "high") and re.fullmatch(r"[^aeiouɛɔɤɯəɨʉ]*[aeiouɯ]", unicodedata.normalize("NFD", p).strip("ˈˌ"))
            for g, w, p in zip(got, want, parts)]
    got = [w if weak_ else "mid" if g == "unmarked" else g for g, w, weak_ in zip(got, want, weak)]
    if any(weak) and all(g == w for g, w in zip(got, want)):
        return {"tone": "weak-unmarked", "want": want, "got": got}
    bad = [(w, g) for w, g in zip(want, got) if w and g and w != g]
    return {"tone": "wrong" if bad else "unread" if None in got else "ok", "want": want, "got": got}
