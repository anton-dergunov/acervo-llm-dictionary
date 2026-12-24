"""The rules that stand between a model's correction and the owner's words. No model is called."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import own_words as own  # noqa: E402

VOCABULARY = {"id": "v", "language": "es", "definitionLang": "es", "glossLangs": ["en"], "region": "AR"}


def lexeme(headword="picar", **fields):
    return {"id": "l", "language": "es", "headword": headword, "lemma": headword, "pos": "verb", "gender": None,
            "ipa": None, "notes": ["First.", "Second."], "shortGloss": "to chop", "primaryGloss": "chop", **fields}


def word(**fields):
    def sense(n, context):
        return {"record": {"id": f"s{n}", "definition": f"Definición {n}.", "glosses": [{"lang": "en", "terms": ["chop"]}]},
                "examples": [{"id": f"e{n}", "text": "Voy a picar.", "translation": "I'll chop.", "matchedForm": "picar",
                              "matchedTranslationForm": "chop", "emotion": "calm"}], "context": context}
    return {"lexeme": lexeme(**fields), "vocabulary": VOCABULARY, "senses": [sense(0, [{"text": "mine"}]), sense(1, [])]}


@pytest.mark.parametrize("fields, fixes", [
    ({"headword": "abrumado", "pos": "adj", "gender": "masculine"}, {"gender": ("masculine", None)}),
    ({"headword": "medio cerebro", "pos": "phrase", "gender": "masculine"}, {}),
    ({"headword": "los apuntes", "lemma": "apunte", "pos": "noun", "ipa": "/los aˈpũtes/"}, {"ipa": ("/los aˈpũtes/", "/aˈpũtes/")}),
    ({"headword": "la cocina exquisita", "pos": "phrase", "ipa": "/la koˈθina ekskiˈsita/"},
     {"ipa": ("/la koˈθina ekskiˈsita/", "/koˈsina ekskiˈsita/")}),
    ({"headword": "un fuego", "lemma": "fuego", "pos": "idiom", "ipa": "/un ˈfwe.ɣo/"}, {}),
    ({"headword": "yo en la vida", "lemma": "en la vida", "ipa": "/ˈʝo en la ˈbiða/"}, {}),
    ({"headword": "ladrar", "ipa": "/laˈdɾaɾ/"}, {}),
    ({"headword": "el pincel", "pos": "noun", "ipa": "/pinˈθel/"}, {"ipa": ("/pinˈθel/", "/pinˈsel/")}),   # by hand: θ only
    ({"headword": "tierno", "pos": "adj", "gender": "masculine"}, {}),
])
def test_free_fixes(fields, fixes):
    assert own.free_fixes(lexeme(**fields)) == fixes


def test_the_english_theta_stays():
    assert own.free_fixes(lexeme("thick", language="en", ipa="/θɪk/")) == {}


def test_edits_land_on_the_part_they_name_even_after_a_removal():
    held = word()
    before = copy.deepcopy(held)
    after, edits = own.corrected(held, [{"verdict": "right", "edits": [
        {"path": "notes[0]", "new": None}, {"path": "notes[1]", "new": "Better."},
        {"path": "senses[1].examples[0]", "new": {"text": "Pica la cebolla.", "translation": "Chop the onion.",
                                                 "matchedForm": "Pica", "matchedTranslationForm": "Chop"}}]},
        {"verdict": "rejected", "edits": [{"path": "shortGloss", "new": "no"}]}])
    assert held == before
    settled = own.settled(after)
    assert settled["lexeme"]["notes"] == ["Better."] and settled["lexeme"]["shortGloss"] == "to chop"
    example = settled["senses"][1]["examples"][0]
    assert (example["id"], example["emotion"], example["text"]) == ("e1", "calm", "Pica la cebolla.")
    assert [e["path"] for e in edits] == ["notes[0]", "notes[1]", "senses[1].examples[0]"]


@pytest.mark.parametrize("path, new", [
    ("notes[5]", "x"), ("senses[7].definition", "x"), ("attestations[0]", "x"), ("gender", "male"), ("shortGloss", ""),
    ("shortGloss", "рубить"), ("senses[0]", None), ("senses[1]", "text"), ("senses[0].glosses", []),
    ("senses[0].examples[0]", {"text": "Pica.", "translation": "Chop.", "matchedForm": "picar"}),
    ("senses[0].examples[0]", {"text": "Pica."}), ("senses[+]", {"definition": "x"}),
])
def test_an_edit_that_does_not_fit_is_refused(path, new):
    with pytest.raises(own.Refused):
        own.apply_edit(word(), path, new)


def test_a_false_sense_goes_only_when_nothing_of_the_owners_is_under_it():
    held = word()
    own.apply_edit(held, "senses[1]", None)
    assert [s["record"]["id"] for s in own.settled(held)["senses"]] == ["s0"]
    held = word()
    held["senses"][0]["context"] = []
    own.apply_edit(held, "senses[1]", None)
    with pytest.raises(own.Refused):   # the last one stays
        own.apply_edit(held, "senses[0]", None)


def test_only_the_three_vocabularies_and_live_records_are_read():
    def row(ident, **fields):
        return {"id": ident, "deleted": False, "order": 0, "createdAt": "", **fields}
    changes = {"vocabularies": [row("es", language="es"), row("ja", language="ja")],
               "lexemes": [row("a", vocabularyId="es"), row("b", vocabularyId="ja"), {**row("c", vocabularyId="es"), "deleted": True}],
               "senses": [row("s", lexemeId="a"), row("t", lexemeId="b")],
               "examples": [row("x", senseId="s", origin="llm"), row("y", senseId="s", origin="attestation")]}
    held = own.words(changes)
    assert list(held) == ["a"]
    assert [e["id"] for e in held["a"]["senses"][0]["examples"]] == ["x"]
    assert [e["id"] for e in held["a"]["senses"][0]["context"]] == ["y"]
