"""The dictionaries' transcriptions in compose's request (`services/capture/evidence.py`).

The wording and the order are the ones measured in `experiments/dictionary-evidence/` (arm 3), so the
block's text is held exactly, and so is the prompt's paragraph.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from acervo.services.capture import compose as compose_module
from acervo.services.capture.compose import build_user_message, compose_parts
from acervo.services.capture.evidence import HEADING, block
from acervo.services.dictionaries.lookup import Found
from acervo.services.prompts import prompt_text

REPO_ROOT = Path(__file__).resolve().parents[3]
PROMPTS = REPO_ROOT / "prompts"
VOCABULARY = {"language": "es", "definitionLang": "en", "glossLangs": ["en"], "level": "A2"}
RESOLUTION = {"language": "es", "headword": "la banda", "lemma": "banda", "pos": "noun", "sentences": []}


def entry(headword="banda", pos="noun", definition="A group of musicians.", **fields):
    return {"headword": headword, "pos": pos, "senses": [{"definition": definition}], **fields}


def test_a_word_with_two_entries_is_one_line_each() -> None:
    found = [Found("kaikki-es-en", "banda", [
        entry(ipas=["/ˈbanda/", "/ˈbãnda/"]),
        entry(pos="verb", definition="  to band\ntogether ", ipa="/banˈdar/"),
    ])]
    assert block(found, "es") == (
        f"{HEADING}\n- banda (noun: A group of musicians.): /ˈbanda/, /ˈbãnda/\n- banda (verb: to band together): /banˈdar/")


def test_a_long_definition_is_cut_to_sixty_characters() -> None:
    found = [Found("d", "banda", [entry(definition="word " * 20, ipa="/ˈbanda/")])]
    line = block(found, "es").splitlines()[1]
    gloss = line[line.index(": ") + 2:line.index("): ")]
    assert len(gloss) == 60 and gloss.endswith("…")


def test_the_key_stands_in_for_a_missing_headword_and_a_missing_label_is_left_out() -> None:
    found = [Found("d", "banda", [{"ipa": "/ˈbanda/"}])]
    assert block(found, "es") == f"{HEADING}\n- banda: /ˈbanda/"


def test_the_same_entry_from_two_dictionaries_is_listed_once() -> None:
    articles = [entry(ipa="/ˈbanda/")]
    assert block([Found("a", "banda", articles), Found("b", "banda", articles)], "es").count("\n") == 1


@pytest.mark.parametrize("found", [[], [Found("d", "banda", [entry()])], [Found("d", "banda", [{"ipa": ""}])]])
def test_no_transcription_no_block(found) -> None:
    assert block(found, "es") == ""


@pytest.mark.parametrize("language", ["zh", "zh-Hans", "cmn"])
def test_mandarin_is_shown_nothing(language) -> None:
    assert block([Found("d", "银行", [entry(ipa="/in˧˥ xaŋ˧˥/")])], language) == ""


def test_a_cantonese_word_is_shown_its_entries() -> None:
    assert block([Found("d", "银行", [entry(ipa="/ŋan⁴ hɔŋ⁴/")])], "zh-yue").startswith(HEADING)


def test_the_request_ends_with_the_block_and_is_otherwise_unchanged(monkeypatch, tmp_path) -> None:
    found = [Found("kaikki-es-en", "banda", [entry(ipa="/ˈbanda/")])]
    monkeypatch.setattr(compose_module, "articles_for", lambda directory, language, words: found)
    _, user, _ = compose_parts(PROMPTS, tmp_path, RESOLUTION, {}, VOCABULARY, [])
    assert user == build_user_message(RESOLUTION, {}, VOCABULARY, []) + "\n\n" + block(found, "es")


def test_without_a_dictionary_the_request_is_the_plain_one(tmp_path) -> None:
    _, user, _ = compose_parts(PROMPTS, tmp_path, RESOLUTION, {}, VOCABULARY, [])
    assert user == build_user_message(RESOLUTION, {}, VOCABULARY, [])


def test_the_block_is_sent_with_checks_off_and_the_check_still_passes_a_plain_answer(monkeypatch, tmp_path) -> None:
    found = [Found("kaikki-es-en", "banda", [entry(ipa="/ˈbanda/")])]
    monkeypatch.setattr(compose_module, "articles_for", lambda directory, language, words: found)
    _, user, check = compose_parts(PROMPTS, tmp_path, RESOLUTION, {}, VOCABULARY, [], checking=False)
    assert user.endswith(block(found, "es"))
    answer = {"headword": "la banda", "ipa": "/zzz/", "senses": [{"definition": "x", "glosses": []}]}
    assert check(answer).answer == answer


def test_the_prompt_carries_the_measured_paragraph_word_for_word() -> None:
    measured = (REPO_ROOT / "experiments" / "dictionary-evidence" / "arms" / "3" / "acervo_compose.md").read_text()
    assert prompt_text(PROMPTS, "acervo_compose") == measured.strip()
