"""From an engine's words to a page: what `web/src/photoText.ts` hit-tests against.

Ported from the spike's own tests (`experiments/photo-capture/test_spike.py`) where the behaviour is
the same, and extended where the shipped shape says more — lines, sentence word ids, offsets.
"""

from __future__ import annotations

import re

from acervo.models.results import OcrWord
from acervo.ocr import layout
from acervo.ocr.segment import spans_of

WIDTH, HEIGHT = 1000, 500


def words(*lines: list[tuple[str, str | None]], paragraph_of=None) -> list[OcrWord]:
    """Words laid out one printed line after another, 100 px wide each, 40 px a line."""
    found = []
    for number, line in enumerate(lines):
        for column, (text, after) in enumerate(line):
            x, y = 10 + column * 110, 10 + number * 40
            found.append(OcrWord(
                text=text,
                polygon=((x, y), (x + 100, y), (x + 100, y + 30), (x, y + 30)),
                confidence=0.9 if text != "borroso" else 0.3,
                break_after=after,
                block=0,
                paragraph=paragraph_of(number) if paragraph_of else 0,
            ))
    return found


def full_stop(text: str) -> list[tuple[int, int]]:
    """A stand-in for SaT: a sentence ends at terminal punctuation followed by a space."""
    return spans_of(text, re.split(r"(?<=[.!?])\s+", text))


def test_a_word_hyphenated_across_a_line_break_is_one_word_with_two_polygons():
    page = layout.page(words(
        [("La", "space"), ("pala-", "eol")],
        [("bra", "space"), ("dicha.", "eol")],
    ), WIDTH, HEIGHT, full_stop)
    assert page["text"] == "La palabra dicha."
    joined = next(word for word in page["words"] if word["text"] == "palabra")
    assert len(joined["polygons"]) == 2
    assert page["text"][joined["start"]:joined["end"]] == "palabra"
    assert [line["wordIds"] for line in page["lines"]] == [
        ["w0", joined["id"]], [joined["id"], "w2"]
    ], "tapping either half finds it, on either line"


def test_vision_marking_the_hyphen_as_a_break_joins_it_too():
    page = layout.page(words(
        [("mun", "hyphen")],
        [("do.", "eol")],
    ), WIDTH, HEIGHT, full_stop)
    assert page["text"] == "mundo."


def test_a_hyphen_before_a_capital_is_a_name_not_a_broken_word():
    page = layout.page(words(
        [("Atelman-", "eol")],
        [("Fourcade", "space"), ("dijo.", "eol")],
    ), WIDTH, HEIGHT, full_stop)
    assert page["text"] == "Atelman- Fourcade dijo."


def test_punctuation_vision_reports_as_a_word_is_glued_to_the_word_before():
    page = layout.page(words([("Baile", None), (",", "space"), ("tango", None), (".", "eol")]),
                       WIDTH, HEIGHT, full_stop)
    assert page["text"] == "Baile, tango."
    assert [word["text"] for word in page["words"]] == ["Baile", ",", "tango", "."]


def test_a_paragraph_ends_a_line_whatever_break_the_engine_reported():
    page = layout.page(words(
        [("Capítulo", "space"), ("3", None)],
        [("Era", "space"), ("tarde.", "eol")],
        paragraph_of=lambda number: number,
    ), WIDTH, HEIGHT, full_stop)
    assert page["text"] == "Capítulo 3 Era tarde."
    assert len(page["lines"]) == 2


def test_sentences_name_their_words_and_their_offsets():
    page = layout.page(words(
        [("Se", "space"), ("fue.", "space"), ("Volvió", "space"), ("tarde.", "eol")],
    ), WIDTH, HEIGHT, full_stop)
    first, second = page["sentences"]
    assert (first["text"], first["wordIds"]) == ("Se fue.", ["w0", "w1"])
    assert (second["text"], second["wordIds"]) == ("Volvió tarde.", ["w2", "w3"])
    assert page["text"][second["start"]:second["end"]] == "Volvió tarde."


def test_the_first_sentence_is_cut_off_when_it_opens_in_lower_case_and_the_last_when_unterminated():
    page = layout.page(words(
        [("y", "space"), ("se", "space"), ("fue.", "space"), ("Luego", "space"), ("volvió", "eol")],
    ), WIDTH, HEIGHT, full_stop)
    first, last = page["sentences"]
    assert (first["truncatedStart"], first["truncatedEnd"]) == (True, False)
    assert (last["truncatedStart"], last["truncatedEnd"]) == (False, True)


def test_an_opening_mark_is_not_a_cut():
    page = layout.page(words([("¿Qué", "space"), ("hora", "space"), ("es?", "eol")]),
                       WIDTH, HEIGHT, full_stop)
    assert page["sentences"][0]["truncatedStart"] is False
    assert page["sentences"][0]["truncatedEnd"] is False


def test_coordinates_are_normalised_to_the_image_and_lines_are_outlined():
    page = layout.page(words([("Hola", "space"), ("mundo.", "eol")]), WIDTH, HEIGHT, full_stop)
    assert page["words"][0]["polygons"] == [[[0.01, 0.02], [0.11, 0.02], [0.11, 0.08], [0.01, 0.08]]]
    assert page["lines"][0]["polygon"] == [[0.01, 0.02], [0.22, 0.02], [0.22, 0.08], [0.01, 0.08]]


def test_a_low_confidence_word_is_kept_and_says_so():
    page = layout.page(words([("un", "space"), ("borroso", "eol")]), WIDTH, HEIGHT, full_stop)
    assert page["words"][1]["confidence"] == 0.3


def test_a_page_with_no_text_is_an_empty_page():
    assert layout.page([], WIDTH, HEIGHT, full_stop) == {"text": "", "words": [], "lines": [], "sentences": []}


def test_spans_are_found_in_order_and_trimmed():
    text = "Uno. Uno. Dos."
    assert spans_of(text, ["Uno. ", "Uno. ", "Dos."]) == [(0, 4), (5, 9), (10, 14)]


# ── Chinese and Japanese, which put no space between words ──────────────────


def whole(text: str) -> list[tuple[int, int]]:
    return [(0, len(text))]


def at(text, x, y, wide, high, after=None, paragraph=0) -> OcrWord:
    return OcrWord(text=text, polygon=((x, y), (x + wide, y), (x + wide, y + high), (x, y + high)), confidence=0.9,
                   break_after=after, block=0, paragraph=paragraph)


def text_of(*lines, paragraph_of=None) -> str:
    return layout.page(words(*lines, paragraph_of=paragraph_of), WIDTH, HEIGHT, whole)["text"]


def test_a_chinese_or_japanese_line_ends_without_a_space():
    assert text_of([("我们", None), ("在", "eol")], [("学校", None), ("。", "eol")]) == "我们在学校。"
    assert text_of([("昨日", None), ("は", "eol")], [("テー", "eol")], [("ブル", "eol")]) == "昨日はテーブル"
    assert text_of([("第", "eol")], [("27", None), ("孔", "eol")]) == "第27孔", "a figure starts the next line"


def test_a_sentence_runs_on_between_two_of_the_engines_paragraphs():
    assert text_of([("他们", "eol")], [("走了", "eol")], paragraph_of=lambda line: line) == "他们走了"


def test_a_space_inside_a_chinese_line_is_not_kept_but_one_beside_a_latin_word_is():
    assert text_of([("他", "space"), ("喜欢", "space"), ("Anna", "space"), (",", "space"), ("对", "eol")]) == "他喜欢 Anna ,对"
    assert text_of([("好", None), (",", "space"), ("走", None), ("!", "space"), ("吧", "eol")]) == "好,走!吧"


def test_korean_and_spanish_keep_the_space_at_a_line_end():
    assert text_of([("기둥돌", "eol")], [("등을", "eol")]) == "기둥돌 등을"
    assert text_of([("화사석", "eol")], [("火舍石", "space"), ("등을", "eol")]) == "화사석 火舍石 등을"
    assert text_of([("una", "eol")], [("casa", "eol")]) == "una casa"


def test_a_chinese_sentence_ends_at_its_stop_whatever_the_splitter_says():
    page = layout.page(words([("好", None), ("。", None), ("”", None), ("走", None), ("吧", None), ("!", None)]),
                       WIDTH, HEIGHT, whole)
    assert [one["text"] for one in page["sentences"]] == ["好。”", "走吧!"]


def test_the_splitter_is_shown_where_paragraphs_meet_and_the_text_is_not_changed():
    seen = []

    def split(text):
        seen.append(text)
        return [(0, 3), (3, 6)]

    page = layout.page(words([("题目", "eol")], [("他", None), ("走", None), ("了", "eol")],
                             paragraph_of=lambda line: line), WIDTH, HEIGHT, split)
    assert seen == ["题目 他走了"]
    assert page["text"] == "题目他走了"
    assert [(one["text"], one["wordIds"]) for one in page["sentences"]] == [("题目", ["w0"]), ("他走了", ["w1", "w2", "w3"])]


def test_furigana_and_pinyin_over_a_line_are_left_out():
    japanese = [at("その", 0, 100, 40, 20), at("晩", 40, 100, 20, 20, "eol"), at("ばん", 40, 88, 20, 9, "eol", 1),
                at("も", 0, 140, 20, 20, "eol", 2)]
    assert layout.page(japanese, WIDTH, HEIGHT, whole)["text"] == "その晩も"
    pinyin = [at("shuō", 0, 87, 22, 10, "space"), at("de", 24, 87, 16, 10, "eol"),
              at("说", 0, 100, 20, 20), at("的", 20, 100, 20, 20, "eol")]
    assert layout.page(pinyin, WIDTH, HEIGHT, whole)["text"] == "shuō de说的", "one tone mark in two is not enough"
    assert layout.page([at("shuō", 0, 87, 22, 10, "eol"), *pinyin[2:]], WIDTH, HEIGHT, whole)["text"] == "说的"


def test_small_text_that_is_not_a_reading_stays():
    under = [at("入口", 0, 100, 60, 30, "eol")]
    assert "Entrance" in layout.page([at("Entrance", 0, 86, 60, 12, "eol"), *under], WIDTH, HEIGHT, whole)["text"]
    far = [at("いりぐち", 0, 60, 60, 12, "eol"), *under]
    assert layout.page(far, WIDTH, HEIGHT, whole)["text"].startswith("いりぐち"), "a line of its own, not over the word"
    same = [at("まいにち", 0, 68, 90, 28, "eol"), *under]
    assert layout.page(same, WIDTH, HEIGHT, whole)["text"].startswith("まいにち"), "as large as the line under it"


def test_labels_beside_the_text_do_not_cut_a_sentence_in_two():
    def spread(last="去了"):
        return [at("我们", 500, 100, 20, 20), at(last, 520, 100, 180, 20, "eol"),
                at("Beijing", 100, 90, 60, 10, "eol", 1), at("Shanghai", 200, 180, 60, 10, "eol", 2),
                at("很多", 500, 126, 20, 20, None, 3), at("地方", 520, 126, 20, 20, "eol", 3)]

    assert layout.page(spread(), WIDTH, HEIGHT, whole)["text"] == "我们去了很多地方 Beijing Shanghai"
    assert layout.page(spread("走了。"), WIDTH, HEIGHT, whole)["text"].startswith("我们走了。Beijing"), "it had ended"


def test_a_short_line_is_not_taken_for_an_interrupted_one():
    clock = [at("12:30", 10, 10, 50, 20, "eol"), at("5G", 900, 10, 20, 20, "eol", 1),
             at("Una", 10, 40, 100, 20, "space", 2), at("noticia", 120, 40, 700, 20, "eol", 2)]
    assert layout.page(clock, WIDTH, HEIGHT, whole)["text"] == "12:30 5G Una noticia"


def test_vertical_columns_are_read_from_the_right_and_outlined_downwards():
    right = [at("入口", 200, 10, 20, 40), at("は", 200, 50, 20, 20, "eol")]
    left = [at("大き", 170, 10, 20, 40), at("い", 170, 50, 20, 20, "eol")]
    for order in ([*right, *left], [*left, *right]):
        page = layout.page(order, WIDTH, HEIGHT, whole)
        assert page["text"] == "入口は大きい"
        assert page["lines"][0]["polygon"] == [[0.2, 0.02], [0.22, 0.02], [0.22, 0.14], [0.2, 0.14]]
