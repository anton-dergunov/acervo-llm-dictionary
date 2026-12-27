"""The tables of forms, on the tags Wiktionary's English edition really gives.

Whether the labels are *right* is not something a unit test can say: that was measured against what
Wiktionary says of each form in its own entry (docs/features/dictionaries.md, "Word forms").
"""

from __future__ import annotations

from acervo.dictionaries.container import BuildReport
from acervo.dictionaries.forms import tables_for


def word(headword: str, pos: str, table: str = "", headline: str = "", **more) -> dict:
    """A record from `form=tag tag; form=tag`, the first list in its table and the second on its headword line."""
    def forms(listed: str, **source):
        return [{"form": form.strip(), "tags": tags.split(), **source}
                for form, tags in (item.split("=") for item in listed.split(";") if item.strip())]
    return {"word": headword, "pos": pos, "senses": [{"glosses": ["a meaning"]}],
            "forms": forms(headline) + forms(table, source="conjugation"), **more}


def shown(*records: dict, language: str) -> dict[str, list[list[str]]]:
    return {table.title: ([["", *table.columns]] if table.columns else []) + table.rows
            for table in tables_for(list(records), language)}


PERSONS = {"yo": "first-person singular", "tú": "second-person singular informal", "él": "singular third-person",
           "nosotros": "first-person plural", "vosotros": "plural second-person", "ellos": "plural third-person"}


def tense(tags: str, forms: str) -> str:
    return "; ".join(f"{form}={tags} {person}" for form, person in zip(forms.split(), PERSONS.values()))


def test_a_spanish_verb_has_a_vos_row_that_borrows_what_vos_does_not_have():
    tables = shown(word("picar", "verb", "; ".join([
        "x=table-tags", "picando=gerund",
        tense("indicative present", "pico picas pica picamos picáis pican"),
        "picás=indicative informal present second-person singular vos-form",
        tense("indicative preterite", "piqué picaste picó picamos picasteis picaron"),
        # The second table is of the verb with its pronouns, and must not answer for the first.
        "x=table-tags", tense("indicative present", "me-pico te-picas se-pica nos os se"),
        "picarme=combined-form infinitive", "haya picado=multiword-construction perfect"])), language="es")
    assert tables["Key forms"] == [["gerund", "picando"]]
    assert tables["Indicative"][:4] == [
        ["", "present", "preterite"], ["yo", "pico", "piqué"], ["tú", "picas", "picaste"], ["vos", "picás", "picaste"]]


def test_a_table_the_source_labels_wrongly_is_not_guessed_at():
    """Turkish *gelirim* is "I come", and Wiktionary's table tags it third person."""
    assert shown(word("gelmek", "verb", "x=table-tags; gelirim=aorist singular third-person; "
                                        "gelirsin=aorist first-person plural; gelir=aorist plural second-person"),
                 language="tr") == {}


def test_forms_out_of_use_and_romanisations_are_left_out():
    tables = shown(word("быть", "verb", "; ".join([
        "x=table-tags",
        *(f"{form}=future {person}" for form, person in zip(
            "бу́ду бу́дешь бу́дет бу́дем бу́дете бу́дут".split(),
            ["first-person singular", "second-person singular", "singular third-person",
             "first-person plural", "plural second-person", "plural third-person"])),
        "búdu=first-person future singular", "буду́чи=dated future first-person singular", "-=present first-person singular"])),
        language="ru")
    assert tables["Present and future"][:2] == [["", "future"], ["я", "бу́ду"]]


def test_a_polish_verbs_untagged_persons_are_told_apart_by_order():
    present = ("piszę=present singular; piszemy=plural present; piszesz=present singular; piszecie=plural present; "
               "pisze=present singular third-person; piszą=plural present third-person")
    assert shown(word("pisać", "verb", "x=table-tags; " + present), language="pl")["Present and future"][1:4] == [
        ["ja", "piszę"], ["ty", "piszesz"], ["on, ona", "pisze"]]
    # With a third form of the same tags the order says nothing, so nothing is claimed.
    table = shown(word("pisać", "verb", "x=table-tags; pisam=present singular; " + present), language="pl")
    assert "ja" not in [line[0] for line in table.get("Present and future", [])]


def test_an_italian_verb_is_written_as_italian_writes_it():
    forms = ["pàrlo pàrli pàrla parliàmo parlàte pàrlano", "parlerò parlerài parlerà parlerémo parleréte parlerànno",
             "è fù dà può sò sìa"]
    people = [tag.replace(" informal", "") for tag in PERSONS.values()]
    listed = [f"{form}={tense} {person}" for tense, line in zip(
        ("indicative present", "future indicative", "historic indicative past"), forms)
        for form, person in zip(line.split(), people)]
    rows = shown(word("parlare", "verb", "; ".join(["x=table-tags", *listed])), language="it")["Indicative"]
    assert [row[1] for row in rows[1:]] == ["parlo", "parli", "parla", "parliamo", "parlate", "parlano"]
    assert [row[2] for row in rows[1:]] == ["parlerò", "parlerai", "parlerà", "parleremo", "parlerete", "parleranno"]
    assert [row[3] for row in rows[1:]] == ["è", "fu", "dà", "può", "so", "sia"]


def test_a_german_noun_has_its_cases_and_not_the_old_dative():
    cases = "; ".join(f"{one}={case} singular; {many}={case} definite plural" for case, one, many in (
        ("nominative", "Witz", "Witze"), ("genitive", "Witzes", "Witze"),
        ("dative", "Witz", "Witzen"), ("accusative", "Witz", "Witze")))
    assert shown(word("Witz", "noun", "x=table-tags; " + cases + "; Witze=dative singular"), language="de") == {
        "Cases": [["", "singular", "plural"], ["nominative", "Witz", "Witze"], ["accusative", "Witz", "Witze"],
                  ["dative", "Witz", "Witzen"], ["genitive", "Witzes", "Witze"]]}


def test_what_is_the_same_for_every_russian_word_is_left_out():
    adjective = ("красивый=masculine nominative; красивое=neuter nominative; красивая=feminine nominative; "
                 "красивые=nominative plural; красивого=genitive masculine neuter")
    assert shown(word("красивый", "adj", "x=table-tags; " + adjective), language="ru") == {"Genders": [
        ["", "masculine", "neuter", "feminine", "plural"], ["full form", "красивый", "красивое", "красивая", "красивые"]]}
    verb = "; ".join(f"{form}=present {tags}; бу́ду писа́ть=future {tags}" for form, tags in (
        ("пишу́", "first-person singular"), ("пи́шешь", "second-person singular"), ("пи́шет", "singular third-person"),
        ("пи́шем", "first-person plural"), ("пи́шете", "plural second-person"), ("пи́шут", "plural third-person")))
    assert shown(word("писать", "verb", "x=table-tags; " + verb), language="ru")["Present and future"][0] == ["", "present"]


def test_a_name_has_no_table_of_cases():
    cases = "; ".join(f"Nowak={case} singular; Nowakowie={case} plural" for case in (
        "nominative", "genitive", "dative", "accusative", "instrumental", "locative", "vocative"))
    assert "Cases" in shown(word("Nowak", "noun", "x=table-tags; " + cases), language="pl")
    assert shown(word("Nowak", "name", "x=table-tags; " + cases), language="pl") == {}


def test_any_other_word_shows_what_its_headword_line_says():
    assert shown(word("travel", "verb", headline="travels=present singular third-person; traveled=US past; "
                                                 "travelled=UK past; travell=alternative; yode=obsolete past"),
                 language="en") == {"Key forms": [["third person", "travels"], ["past", "traveled (US) / travelled (UK)"]]}
    # A language nobody wrote a layout for.
    assert shown(word("hus", "noun", headline="hus=plural"), language="sv") == {"Key forms": [["plural", "hus"]]}
    assert tables_for([word("快", "adv", headline="快=plural")], "zh") == []


def test_two_words_of_one_spelling_keep_both_paradigms():
    tables = tables_for([word("livre", "noun", headline="livres=plural"), word("livre", "noun", headline="livres=plural"),
                         word("livre", "noun", headline="livra=plural")], "fr")
    assert [table.rows for table in tables] == [[["plural", "livres"]], [["plural", "livra"]]]


def test_an_artifact_says_which_parts_of_speech_have_forms():
    assert BuildReport(forms={"verb": [30, 100], "adj": [1, 400], "noun": [9, 10]}).forms_for == ["noun", "verb"]
