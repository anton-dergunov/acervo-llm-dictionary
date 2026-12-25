"""Recorded answers of Google Vision for photos of Chinese, Japanese and Korean pages, through the page's layout.

Each case is one way these pages went wrong (`experiments/photo-capture-cjk/README.md`). The sentence splitter stands
aside here: it hands the text back whole, and the full-width stops do the cutting.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from acervo.models.google_vision import parse
from acervo.ocr import layout

VISION = Path(__file__).resolve().parents[2] / "fixtures" / "photo-capture-cjk" / "vision"


def sentences(name: str) -> list[str]:
    words, width, height, _ = parse(json.loads((VISION / f"{name}.json").read_text(encoding="utf-8")))
    page = layout.page(words, width, height, lambda text: [(0, len(text))])
    for word in page["words"]:
        assert page["text"][word["start"]:word["end"]] == word["text"]
    return [one["text"] for one in page["sentences"]]


@pytest.mark.parametrize("hints", ["own", "mixed"])
def test_a_vertical_board_reads_the_same_whatever_the_owner_learns(hints):
    found = "".join(sentences(f"ja-vertical-board.{hints}"))
    assert "トンネルというものは入口は大きいが出口は小さいものぢゃのう」と言った人がある" in found


def test_no_line_of_a_chinese_board_ends_in_a_space():
    text = "".join(sentences("zh-board.own"))
    assert not [at for at in range(1, len(text) - 1) if text[at] == " " and "\u4e00" <= text[at - 1] <= "\u9fff"
                and "\u4e00" <= text[at + 1] <= "\u9fff"]


def test_furigana_is_not_in_a_japanese_plaque():
    text = "".join(sentences("ja-plaque.own"))
    assert "母家は故人の眠る多摩霊園へ移築されていた" in text and "こうえん" not in text


def test_a_korean_board_keeps_its_spaces():
    assert "화사석을 받쳐주는 위 받침돌" in " ".join(sentences("ko-board.own"))
