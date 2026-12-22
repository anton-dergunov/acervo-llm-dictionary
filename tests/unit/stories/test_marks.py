"""Where a story word's form is in a text: the server's half of the reader's rule (`storySpans`)."""

from __future__ import annotations

import pytest

from acervo.stories.marks import found, marks, spelled


@pytest.mark.parametrize("form, text, expected", [
    # A whole word in a script written with spaces, and never the middle of a longer one.
    ("pan", "Compró pan en la panadería.", True),
    ("pan", "Fue a la panadería.", False),
    # Case and accents, as the reader folds them.
    ("удивлённый", "Удивленный народ", True),
    # Arabic with and without its short vowels, either way round, and stretched by a tatweel.
    ("عَطْشَان", "الصغير عطشان جداً", True),
    ("عطشان", "الصغير عَطْشَان جداً", True),
    ("عطشان", "الصغير عطـشان جداً", True),
    # Scripts written without spaces between words are searched as running text.
    ("รัก", "ฉันรักหมาตัวนี้มาก", True),
    ("猫", "私は猫が好きです", True),
    ("喜欢", "我喜欢吃苹果", True),
    # A Korean word followed by its particle, but not a word inside a longer one before it.
    ("고양이", "고양이가 좋아요", True),
    ("양이", "고양이가 좋아요", False),
    # An Arabic or Hebrew word behind its article and other prefixes, vowelled or not, but not behind
    # a letter that is no prefix.
    ("كلب", "لم يكن الكلب ضيفاً", True),
    ("كلب", "ذهب وبالكلب", True),
    ("كلب", "ذهب للكلب", True),
    ("كلب", "رأيتُ الْكَلْبَ", True),
    ("ساعد", "يريد مساعدة", False),
    ("כלב", "ראיתי את הכלב", True),
    # A Thai vowel sign or a Devanagari matra after a match is part of the word, not its end.
    ("क", "काम करो", False),
])
def test_where_the_reader_would_mark_a_form(form, text, expected):
    assert marks(form, text) is expected


def test_a_match_is_cut_from_the_text_as_it_is_written():
    text = "الصغير عَطْشَانٌ جداً"
    [(start, end)] = found("عطشان", text)
    assert text[start:end] == "عَطْشَانٌ"


def test_a_form_behind_its_prefixes_marks_the_whole_written_word():
    assert found("كلب", "رأيت الكلب") == [(5, 10)]
    assert found("כלב", "את הכלב") == [(3, 7)]


def test_spelled_gives_the_texts_spelling_or_nothing():
    assert spelled("عَائِلَة", "تجتمع العائلة حول مائدة") == "عائلة"
    assert spelled("Asombroso", "Un perro asombroso.") == "asombroso"
    assert spelled("asombroso", "Un perro normal.") is None
