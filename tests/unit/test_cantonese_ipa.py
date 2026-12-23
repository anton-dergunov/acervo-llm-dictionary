"""Jyutping cut into syllables, and its IPA by table (`docs/features/articles.md`, "Readings")."""

from __future__ import annotations

import pytest

from acervo import cantonese_ipa as table
from acervo.cantonese_ipa import cantonese_ipa
from acervo.jyutping import FINALS, INITIALS, is_cantonese, jyutping_syllables, spaced_jyutping


def test_cantonese_is_its_own_tag_and_not_the_other_chinese_ones():
    assert is_cantonese("yue") and is_cantonese("yue-Hant") and is_cantonese("zh-yue")
    assert not is_cantonese("zh") and not is_cantonese("zh-Hant-TW") and not is_cantonese("cmn")


@pytest.mark.parametrize(("reading", "cut"), [
    ("gwai3", ("gw", "ai", 3)),
    ("ngo5", ("ng", "o", 5)),
    ("ng5", ("", "ng", 5)),          # a syllable by itself, not an initial with nothing after it
    ("m4", ("", "m", 4)),
    ("jyu5", ("j", "yu", 5)),
    ("oi3", ("", "oi", 3)),
])
def test_a_syllable_is_an_initial_a_final_and_a_tone(reading, cut):
    assert jyutping_syllables(reading) == [cut]


def test_a_reading_is_stored_lower_case_and_spaced():
    assert spaced_jyutping("Hok6saang1") == "hok6 saang1"
    assert spaced_jyutping("jat1 bat1 zou6, ji6 bat1 jau1") == "jat1 bat1 zou6 ji6 bat1 jau1"


@pytest.mark.parametrize("reading", ["", "xue2 sheng5", "hok saang", "hok6 saang", "hok6 saang7", "hohk6", "學生"])
def test_anything_else_is_not_jyutping(reading):
    assert jyutping_syllables(reading) is None and cantonese_ipa(reading) is None


def test_every_initial_and_final_has_its_ipa():
    assert set(table.INITIALS) == {"", *INITIALS}
    assert set(table.FINALS) == FINALS


# Wiktionary's transcriptions (`Sinological-IPA`, Hong Kong and Guangzhou), in this notation.
@pytest.mark.parametrize(("reading", "ipa"), [
    ("hok6 saang1", "/hɔːk̚˨ saːŋ˥/"),
    ("din6 waa2", "/tiːn˨ waː˧˥/"),
    ("sik6 faan6", "/sɪk̚˨ faːn˨/"),
    ("m4 goi1", "/m̩˨˩ kɔːi̯˥/"),
    ("ng5", "/ŋ̩˩˧/"),
    ("gwong2 dung1", "/kʷɔːŋ˧˥ tʊŋ˥/"),
    ("jyut6 jyu5", "/jyːt̚˨ jyː˩˧/"),
    ("heoi3", "/hɵy̯˧/"),
    ("sam1", "/sɐm˥/"),
    ("saam1", "/saːm˥/"),
    ("coeng4", "/tsʰœːŋ˨˩/"),
    ("sei3", "/sei̯˧/"),
    ("hou2", "/hou̯˧˥/"),
])
def test_derives_the_broad_transcription(reading, ipa):
    assert cantonese_ipa(reading) == ipa
