"""Vietnamese tones read from the spelling and from a transcription (`acervo/vietnamese_tones.py`)."""

from __future__ import annotations

import pytest

from acervo.vietnamese_tones import spelled, syllables, tone_of, verdict


def test_the_spelling_names_every_syllables_tone():
    assert spelled("ma mà má mả mã mạ") == ["ngang", "huyền", "sắc", "hỏi", "ngã", "nặng"]
    assert spelled("Hà Nội") == ["huyền", "nặng"]


def test_a_letter_with_its_own_mark_keeps_its_tone():
    """`ơ`, `ư`, `â` carry a mark of their own that is not a tone."""
    assert spelled("người ở ân") == ["huyền", "hỏi", "ngang"]


def test_a_transcription_is_cut_after_each_run_of_tone_letters():
    assert syllables("/ɓo˧˥ mɛ˧˨ʔ/") == ["ɓo˧˥", "mɛ˧˨ʔ"]
    assert syllables("[ɓo˧˥mɛ˧˨ʔ]") == ["ɓo˧˥", "mɛ˧˨ʔ"]
    assert syllables("/ŋaː˦ˀ˥/") == ["ŋaː˦ˀ˥"]
    assert syllables("/hwaː.kwaː/") == ["hwaː", "kwaː"]


@pytest.mark.parametrize("syllable, tone", [
    ("maː˧˧", "ngang"), ("maː˧", "ngang"),
    ("maː˨˩", "huyền"),
    ("maː˧˥", "sắc"), ("maː˨˦", "sắc"),
    ("maː˧˩˧", "hỏi"), ("maː˨˩˦", "hỏi"),
    ("maː˦ˀ˥", "ngã"), ("maː˧ˀ˥", "ngã"),
    ("maː˧˨ʔ", "nặng"), ("maː˨˩ˀ", "nặng"), ("mḛt˨˩", "nặng"),
    ("hɔp˨˩", "nặng"),          # a stop-closed syllable takes only sắc or nặng
    ("ɗawk͡p˨˩", "nặng"),
    ("ʔan˧˧", "ngang"),         # a glottal stop opening the syllable is a consonant
    ("ˀbiəŋ˧˥", "sắc"),         # and so is a preglottalised b
    ("maː", None), ("maː˥˩˥", None),
])
def test_chao_letters_name_a_tone(syllable, tone):
    assert tone_of(syllable) == tone


@pytest.mark.parametrize("headword, ipa, kind", [
    ("bố mẹ", "/ɓo˧˥ mɛ˧˨ʔ/", "match"),
    ("cuộc họp", "/kuək˨˩ hɔp˨˩/", "match"),       # was doubted by the experiment's first reader
    ("bố mẹ", "/bo˧˥ mɛ˧˥/", "differ"),
    ("đám cưới", "/dâːm kɯjˀ˦/", "differ"),         # one wrong outweighs one missing
    ("vườn", "/vɨə̀n/", "missing"),                  # an accent over the vowel is not read
    ("bố mẹ", "/ɓo˧˥ mɛ/", "missing"),
    ("cơn đau", "/ɗaw˧˧/", "uncounted"),
    ("taxi", "/tak̚˧˦ si˧˧/", "uncounted"),
    ("bố mẹ", None, "none"),
    ("bố mẹ", "  ", "none"),
])
def test_a_transcription_against_the_spelling(headword, ipa, kind):
    assert verdict(headword, ipa).kind == kind
