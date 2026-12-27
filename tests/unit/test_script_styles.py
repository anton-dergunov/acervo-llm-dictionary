"""How a script that is not Latin is set rests on ``lang`` and on one group of rules, which the app, its
prototype and the Anki cards each carry (``docs/features/articles.md``, "Other scripts")."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SHEETS = ["web/src/styles.css", "design/ui-prototype/acervo.css", "templates/anki/cards.css"]
RULES = ["direction: rtl", "letter-spacing: normal", "font-style: normal"]


def languages_of(sheet: str, declaration: str) -> list[str]:
    """The languages of the rule on ``[lang]`` in ``sheet`` that makes ``declaration``."""
    for rule in (ROOT / sheet).read_text(encoding="utf-8").split("}"):
        selector, _, body = rule.rpartition("{")
        if "[lang]:is(" in selector and declaration in body:
            return re.findall(r":lang\((\w+)\)", selector)
    return []


@pytest.mark.parametrize("sheet", SHEETS)
def test_right_to_left_text_runs_right_to_left(sheet: str) -> None:
    assert {"ar", "fa", "he", "ur"} <= set(languages_of(sheet, "direction: rtl"))


@pytest.mark.parametrize("declaration", RULES)
def test_the_three_stylesheets_name_the_same_languages(declaration: str) -> None:
    app, *others = (languages_of(sheet, declaration) for sheet in SHEETS)
    assert app
    assert all(other == app for other in others)


def test_a_card_says_the_language_of_every_word_and_sentence() -> None:
    shown = re.compile(r'<(?:p class="ctx[^>]*|h1 class="hw"><span[^>]*|b\b[^>]*|i\b[^>]*)>(?=[^<]*\{\{)')
    tags = [(face.name, tag) for face in sorted((ROOT / "templates/anki").glob("*.html"))
            for tag in shown.findall(face.read_text(encoding="utf-8"))]
    assert len(tags) == 9
    assert [one for one in tags if 'lang="{{Language}}"' not in one[1]] == []
