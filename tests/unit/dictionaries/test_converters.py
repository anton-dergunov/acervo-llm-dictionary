"""The converters, on hand-written samples of each source format.

Each sample is a few real lines from the format rather than a synthetic one, because the things that
break a converter — a headword with several parts of speech, a reading that only some entries carry,
a part of speech Acervo's enum has no room for — are exactly what a synthetic fixture leaves out.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from acervo.dictionaries.catalogue import CatalogueEntry, load_catalogue
from acervo.dictionaries.container import Artifact, BuildReport, build_artifact
from acervo.dictionaries.converters import CONVERTERS, restyle, source_entries
from acervo.dictionaries.model import resolve_pos


def row(**overrides) -> CatalogueEntry:
    base = dict(id="test", name="Test", kind="offline", sourceLang="es", targetLang="en",
                licence="CC BY-SA 4.0", attribution="Test", url="https://example.invalid/x")
    base.update(overrides)
    return CatalogueEntry(**base)


def convert(path: Path, entry: CatalogueEntry):
    report = BuildReport()
    return list(CONVERTERS[entry.format](path, entry, report)), report


# ------------------------------------------------------------------------------------ wiktextract

KAIKKI = [
    {"word": "gratis", "pos": "adj", "lang_code": "es",
     "sounds": [{"ipa": "/ˈɡɾatis/"}],
     "senses": [{"glosses": ["free of charge"], "tags": ["colloquial"]}],
     "etymology_text": "from Latin", "categories": ["Spanish adjectives"]},
    # The same headword again as a different part of speech. wiktextract writes one line per
    # (word, pos) pair and the two lines are adjacent, which is what the grouping relies on.
    {"word": "gratis", "pos": "adv", "lang_code": "es",
     "senses": [{"glosses": ["for free"],
                 "examples": [{"text": "Lo hizo gratis.", "english": "He did it for free."}]}]},
    {"word": "sobre", "pos": "prep", "lang_code": "es",
     "senses": [{"glosses": ["on, upon"]}]},
    {"word": "vacío", "pos": "noun", "lang_code": "es", "senses": [{"glosses": []}]},
]


@pytest.fixture
def kaikki_file(tmp_path):
    path = tmp_path / "kaikki.jsonl"
    path.write_text("\n".join(json.dumps(record, ensure_ascii=False) for record in KAIKKI),
                    encoding="utf-8")
    return path


def test_wiktextract_gives_one_entry_per_part_of_speech(kaikki_file):
    entries, _ = convert(kaikki_file, row(format="wiktextract", targetLang="en"))
    adjective, adverb = [entry for entry in entries if entry.headword == "gratis"]
    assert adjective.pos == "adj" and [sense.definition for sense in adjective.senses] == ["free of charge"]
    assert adverb.pos == "adv" and [sense.definition for sense in adverb.senses] == ["for free"]
    # What one part of speech says is not said for the other.
    assert adjective.ipa == "/ˈɡɾatis/" and adjective.register == "colloquial"
    assert adverb.ipa is None and adverb.register is None


def test_wiktextract_collects_a_part_of_speech_across_etymologies(tmp_path):
    """The dump lists `ask` by etymology, so a noun comes again after the verb."""
    path = _kaikki(tmp_path, [
        {"word": "ask", "pos": "verb", "sounds": [{"ipa": "/ɑːsk/"}], "senses": [{"glosses": ["To request."]}]},
        {"word": "ask", "pos": "noun", "senses": [{"glosses": ["An asking price."]}]},
        {"word": "ask", "pos": "verb", "senses": [{"glosses": ["To publish the banns."]}]},
        {"word": "ask", "pos": "noun", "sounds": [{"ipa": "/ask/"}], "senses": [{"glosses": ["An eft; newt."]}]},
    ])
    entries, report = convert(path, row(format="wiktextract", sourceLang="en"))
    assert [(entry.pos, entry.ipa, [sense.definition for sense in entry.senses]) for entry in entries] == [
        ("verb", "/ɑːsk/", ["To request.", "To publish the banns."]),
        ("noun", "/ask/", ["An asking price.", "An eft; newt."]),
    ]
    assert report.skipped == 0


def test_one_look_up_returns_every_part_of_speech(kaikki_file, tmp_path):
    entry = row(format="wiktextract", tier="fields")
    report = BuildReport()
    build_artifact(source_entries(kaikki_file, entry, report), destination=tmp_path / "built",
                   dictionary_id="d", tier="fields", metadata={"id": "d", "name": "Test"}, report=report)
    artifact = Artifact(tmp_path / "built" / "d.dict", tmp_path / "built" / "d.idx")
    assert [article["pos"] for article in json.loads(artifact.payload("gratis"))] == ["adj", "adv"]
    assert report.entry_count == 2 and report.merged_entries == 1


def _reading(tmp_path, language: str, *records: dict) -> str | None:
    path = _kaikki(tmp_path, [{"pos": "noun", "senses": [{"glosses": ["a meaning"]}], **record} for record in records])
    entries, _ = convert(path, row(format="wiktextract", sourceLang=language))
    return entries[0].reading


def _romanisation(*values: str) -> list[dict]:
    return [{"form": value, "tags": ["romanization"]} for value in values]


def test_wiktextract_keeps_how_a_korean_word_is_said_when_it_is_not_as_spelled(tmp_path):
    said = lambda word, *values: _reading(tmp_path, "ko", {"word": word, "sounds": [{"hangeul": value} for value in values]})
    assert said("국물", "궁물") == "궁물"
    assert said("사람", "사(ː)람") is None
    # Of several, the closest to the spelling; and none when the spelling is one of them.
    assert said("외롭다", "웨롭따", "외롭따") == "외롭따"
    assert said("회사", "훼사", "회사") is None


def test_wiktextract_keeps_a_thai_word_in_paiboon(tmp_path):
    sounds = [{"raw_tags": ["Paiboon"], "roman": "nám-"}, {"raw_tags": ["Paiboon"], "roman": "náam"},
              {"raw_tags": ["Royal Institute"], "roman": "nam"}]
    assert _reading(tmp_path, "th", {"word": "น้ำ", "sounds": sounds}) == "náam"


def test_wiktextract_keeps_a_hindi_romanisation_and_no_other_languages(tmp_path):
    assert _reading(tmp_path, "hi", {"word": "कंपनी", "forms": _romanisation("kampnī", "kampanī")}) == "kampnī"
    assert _reading(tmp_path, "ru", {"word": "молоко", "forms": _romanisation("moloko")}) is None


def test_wiktextract_reads_out_every_word_an_arabic_spelling_is(tmp_path):
    assert _reading(tmp_path, "ar", {"word": "كتاب", "forms": _romanisation("kitāb")},
                    {"word": "كتاب", "forms": _romanisation("kuttāb")},
                    {"word": "كتاب", "forms": _romanisation("kuttāb")}) == "kitāb, kuttāb"
    # A form of another verb is not another word, nor is a conjugation with no meaning, and one letter is a
    # broken template.
    form = {"pos": "verb", "senses": [{"glosses": ["passive of"], "tags": ["form-of"]}]}
    bare = {"pos": "verb", "senses": [{"tags": ["form-ii", "no-gloss"]}]}
    assert _reading(tmp_path, "ar", {"word": "أخذ", "pos": "verb", "forms": _romanisation("ʔaḵaḏa")},
                    {"word": "أخذ", "forms": _romanisation("ʔuḵiḏa"), **form},
                    {"word": "أخذ", "forms": _romanisation("ʔuʔaḵḵiḏu"), **bare}) == "ʔaḵaḏa"
    assert _reading(tmp_path, "ar", {"word": "قائمة طعام", "forms": _romanisation("t")}) is None


def test_wiktextract_shows_persian_as_iran_says_it(tmp_path):
    """Wiktionary puts the Classical pronunciation and romanisation first. The other living varieties stay
    attested, after the Iranian one."""
    path = tmp_path / "fa.jsonl"
    path.write_text(json.dumps({
        "word": "کتاب", "lang_code": "fa", "pos": "noun", "senses": [{"glosses": ["book"]}],
        "forms": [{"form": "kitāb", "tags": ["romanization"]}, {"form": "ketâb", "tags": ["romanization"]}],
        "sounds": [{"ipa": "/ki.ˈtaːb/", "tags": ["Classical-Persian"]}, {"ipa": "[kʰɪ.t̪ʰɑ́ːb]", "tags": ["Dari", "formal"]},
                   {"ipa": "[kʰʲe.t̪ʰɒ́ːb̥]", "tags": ["Iran", "formal"]}]}) + "\n", encoding="utf-8")
    entries, _ = convert(path, row(format="wiktextract", sourceLang="fa"))
    assert (entries[0].reading, entries[0].ipa) == ("ketâb", "[kʰʲe.t̪ʰɒ́ːb̥]")
    assert entries[0].ipas == ["[kʰʲe.t̪ʰɒ́ːb̥]", "[kʰɪ.t̪ʰɑ́ːb]"]


def test_wiktextract_shows_hebrew_as_it_is_said_now_and_only_for_its_own_word(tmp_path):
    """The reading traditions of the Bible attest nothing about modern Hebrew. ילד is a boy and *gave birth*."""
    sounds = [{"ipa": "/ˈjɛ.lɛð/", "note": "יֶלֶד, yéled; Tiberian"},
              {"ipa": "/ˈje.led/", "tags": ["Modern-Israeli"], "note": "יֶלֶד, yéled"},
              {"ipa": "/jaˈlad/", "tags": ["Modern-Israeli"], "note": "יָלַד, yalád"}]
    records = [{"word": "ילד", "lang_code": "he", "pos": pos, "senses": [{"glosses": ["x"]}], "sounds": sounds,
                "forms": [{"form": said, "tags": ["romanization"]}]} for pos, said in (("noun", "yéled"), ("verb", "yalád"))]
    path = tmp_path / "he.jsonl"
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
    entries, _ = convert(path, row(format="wiktextract", sourceLang="he"))
    assert [(entry.reading, entry.ipa, entry.ipas) for entry in entries] == [
        ("yéled", "/ˈje.led/", []), ("yalád", "/jaˈlad/", [])]


def test_wiktextract_keeps_the_sources_own_part_of_speech_and_invents_none(kaikki_file):
    """A preposition is Acervo's `prep`, and the source's own label is kept beside it. A label Acervo
    has no word for gets none: bucketing it would be a lie and dropping it a worse one."""
    entries, report = convert(kaikki_file, row(format="wiktextract"))
    sobre = next(entry for entry in entries if entry.headword == "sobre")
    assert sobre.posLabel == "prep" and sobre.pos == "prep"
    assert "prep" not in report.unmapped_pos


def entries_of(tmp_path, records, **overrides):
    path = tmp_path / "words.jsonl"
    path.write_text("\n".join(json.dumps(record, ensure_ascii=False) for record in records), encoding="utf-8")
    return convert(path, row(format="wiktextract", **overrides))[0]


def test_synonyms_stay_with_the_meaning_they_are_of(tmp_path):
    entry, = entries_of(tmp_path, [{"word": "gratis", "pos": "adj", "lang_code": "de", "senses": [
        {"glosses": ["free"], "synonyms": [
            {"word": "umsonst", "source": "Thesaurus:gratis"}, {"word": "kostenlos"},
            {"word": "für lau", "tags": ["colloquial"]}, {"word": "gratis"},
            {"word": "vergebens", "tags": ["obsolete"]}, {"word": "(slang) of kings"}],
         "antonyms": [{"word": "kostenpflichtig"}]},
        {"glosses": ["in vain"]}]}], sourceLang="de")
    assert entry.senses[0].synonyms == ["kostenlos", "für lau (colloquial)", "umsonst"]
    assert entry.senses[0].antonyms == ["kostenpflichtig"]
    assert entry.senses[1].synonyms == [] and entry.synonyms == []


@pytest.mark.parametrize("numbers", [("1", "2"), (None, None)])
def test_synonyms_listed_for_the_whole_word_are_filed_by_their_number(tmp_path, numbers):
    """German and Spanish Wiktionary print the number on the sense too; Russian only counts."""
    senses = [{"glosses": [gloss], **({"sense_index": number} if number else {})}
              for gloss, number in zip(("lieben", "koitieren"), numbers)]
    entry, = entries_of(tmp_path, [{"word": "w", "pos": "verb", "lang_code": "de", "senses": senses, "synonyms": [
        {"word": "zwei", "sense_index": "2"}, {"word": "neun", "sense_index": 9}, {"word": "blocus", "sense": "Militaire"}]}])
    assert [sense.synonyms for sense in entry.senses] == [[], ["zwei"]]
    assert entry.synonyms == ["neun", "blocus (Militaire)"]


def test_a_synonym_listed_with_a_label_is_filed_under_the_one_meaning_that_has_it(tmp_path):
    entry, = entries_of(tmp_path, [{"word": "vel", "pos": "noun", "lang_code": "nl", "senses": [
        {"glosses": ["a Skin, a hide"]}, {"glosses": ["a fur, a pelt"]}, {"glosses": ["to sheet (paper), a hide"]}],
        "synonyms": [{"word": "huid", "sense": "skin"}, {"word": "blad", "sense": "to sheet"},
                     {"word": "both", "sense": "hide"}, {"word": "part", "sense": "pel"}, {"word": "none", "sense": "leaf"}],
        "antonyms": [{"word": "kaal", "sense": "fur"}]}], sourceLang="nl")
    assert [sense.synonyms for sense in entry.senses] == [["huid"], [], ["blad"]]
    assert [sense.antonyms for sense in entry.senses] == [[], ["kaal"], []]
    # A label two meanings have, or none, or only a part of a word, does not say which.
    assert entry.synonyms == ["both (hide)", "part (pel)", "none (leaf)"]


def test_a_label_that_says_more_than_the_only_meaning_is_kept(tmp_path):
    entry, = entries_of(tmp_path, [{"word": "กระดานลื่น", "pos": "noun", "lang_code": "th", "senses": [
        {"glosses": ["slide (play equipment)"]}], "synonyms": [
            {"word": "สไลเดอร์", "sense": "on land or water"}, {"word": "ไม้ลื่น", "sense": "slide"}]}], sourceLang="th")
    assert entry.senses[0].synonyms == ["สไลเดอร์ (on land or water)", "ไม้ลื่น"]


def test_an_etymology_is_kept_as_prose_without_its_tree(tmp_path):
    tree = "Etymology tree\nProto-West Germanic *hūs\nGerman Haus\nFrom Old High German hūs.\nDoublet of House."
    same_line = "Etymology tree\nItalian Giuliettabor.\nGreek Ιουλιέτα Borrowed from Italian Giulietta."
    records = [{"word": "Haus", "lang": "German", "etymology_text": tree},
               {"word": "Ιουλιέτα", "lang": "Greek", "etymology_text": same_line},
               {"word": "SMS", "lang": "German", "etymology_texts": ["Entlehnung aus dem Englischen"]}]
    found = entries_of(tmp_path, [{"pos": "noun", "lang_code": "x", "senses": [{"glosses": ["g"]}], **record}
                                  for record in records])
    assert [entry.etymology for entry in found] == [
        ["From Old High German hūs.\nDoublet of House."], ["Borrowed from Italian Giulietta."],
        ["Entlehnung aus dem Englischen"]]


def test_a_form_of_another_word_has_no_etymology(tmp_path):
    entry, = entries_of(tmp_path, [{"word": "piqué", "pos": "verb", "lang_code": "es", "etymology_text": "See picar.",
                                    "senses": [{"glosses": ["inflection of picar"], "tags": ["form-of"]}]}])
    assert entry.etymology == [] and entry.forms == []


def test_wiktextract_drops_an_entry_with_no_gloss_rather_than_inventing_one(kaikki_file):
    entries, report = convert(kaikki_file, row(format="wiktextract"))
    assert "vacío" not in {entry.headword for entry in entries}
    assert report.skipped == 1


def test_wiktextract_records_the_fields_it_had_nowhere_to_put(kaikki_file):
    _, report = convert(kaikki_file, row(format="wiktextract"))
    assert "categories" in report.dropped_fields
    assert "etymology_text" not in report.dropped_fields


def test_wiktextract_writes_the_definition_language_the_edition_actually_uses(kaikki_file):
    """The English edition's glosses are English even when the headwords are Spanish, so they are
    written as English definitions rather than pretending to be Spanish ones."""
    entries, _ = convert(kaikki_file, row(format="wiktextract", targetLang="en"))
    assert all(entry.definitionLang == "en" for entry in entries)
    entries, _ = convert(kaikki_file, row(format="wiktextract", targetLang="es"))
    assert all(entry.definitionLang == "es" for entry in entries)


def test_wiktextract_ignores_other_languages_in_a_whole_edition_dump(tmp_path):
    path = tmp_path / "edition.jsonl.gz"
    records = KAIKKI + [{"word": "hound", "pos": "noun", "lang_code": "en",
                         "senses": [{"glosses": ["a dog"]}],
                         "translations": [{"lang_code": "es", "word": "sabueso"}]}]
    path.write_bytes(gzip.compress(
        "\n".join(json.dumps(record) for record in records).encode("utf-8")))
    entries, _ = convert(path, row(format="wiktextract", options={"langCode": "es"}))
    assert "hound" not in {entry.headword for entry in entries}


# --------------------------------------------------------------------------------------- CC-CEDICT

def test_cc_cedict_reads_the_line_grammar_and_says_nothing_about_part_of_speech(tmp_path):
    path = tmp_path / "cedict.txt"
    path.write_text("# comment\n"
                    "漢字 汉字 [han4 zi4] /Chinese character/CL:個|个[ge4]/\n"
                    "not a cedict line\n", encoding="utf-8")
    entries, _ = convert(path, row(format="cc-cedict", sourceLang="zh-Hans", targetLang="en"))
    assert len(entries) == 1
    entry = entries[0]
    assert entry.headword == "汉字" and entry.reading == "han4 zi4"
    assert entry.aliases == ["漢字"], "the traditional form must reach the same entry"
    assert entry.pos is None and entry.posLabel is None
    assert [sense.definition for sense in entry.senses] == ["Chinese character", "CL:個|个[ge4]"]


def test_cc_canto_prefers_the_jyutping_reading(tmp_path):
    """CC-Canto is the CC-CEDICT grammar plus `{jyutping}`. For Cantonese that is the reading that
    matters, so it is one optional group rather than a second converter."""
    path = tmp_path / "canto.txt"
    path.write_text("一世人 一世人 [yi1 shi4 ren2] {jat1 sai3 jan4} /the whole life/\n",
                    encoding="utf-8")
    entries, _ = convert(path, row(format="cc-cedict", sourceLang="yue"))
    assert entries[0].reading == "jat1 sai3 jan4"


def test_a_word_may_have_a_jyutping_reading_and_no_gloss(tmp_path):
    """The readings file that goes with CC-Canto says how CC-CEDICT's words are said and nothing else.
    A second line that differs only in its Mandarin says nothing new, and a CC-CEDICT line without a
    gloss has nothing to show. Cantonese is filed under its traditional form."""
    path = tmp_path / "readings.txt"
    path.write_text("學生 学生 [xue2 sheng5] {hok6 saang1}\n"
                    "學生 学生 [xue2 sheng1] {hok6 saang1}\n"
                    "空白 空白 [kong4 bai2]\n", encoding="utf-8")
    entries, _ = convert(path, row(format="cc-cedict", sourceLang="yue"))
    assert [(entry.headword, entry.aliases, entry.reading, entry.senses) for entry in entries] == [
        ("學生", ["学生"], "hok6 saang1", [])]


# --------------------------------------------------------------------------------------- TEI / P5

def test_freedict_tei_reads_headwords_and_translations(tmp_path):
    path = tmp_path / "d.tei"
    path.write_text(
        '<?xml version="1.0"?><TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body>'
        '<entry><form><orth>hound</orth></form><gramGrp><pos>n</pos></gramGrp>'
        '<sense><cit><quote>собака</quote></cit><cit><quote>гончая</quote></cit></sense></entry>'
        '<entry><form><orth>hush</orth></form><gramGrp><pos>int</pos></gramGrp>'
        '<sense><cit><quote>тише</quote></cit></sense></entry>'
        "</body></text></TEI>", encoding="utf-8")
    entries, _ = convert(path, row(format="freedict-tei", sourceLang="en", targetLang="ru"))
    assert [entry.headword for entry in entries] == ["hound", "hush"]
    assert entries[0].pos == "noun"
    assert [sense.definition for sense in entries[0].senses] == ["собака", "гончая"]


# ------------------------------------------------------------------------------------------ jmdict

def test_jmdict_uses_kana_as_a_reading_only_when_the_headword_is_kanji(tmp_path):
    path = tmp_path / "jmdict.json"
    path.write_text(json.dumps({"words": [
        {"kanji": [{"text": "犬"}], "kana": [{"text": "いぬ"}],
         "sense": [{"partOfSpeech": ["n"], "gloss": [{"text": "dog"}, {"text": "canine"}]}],
         "common": True},
        {"kanji": [], "kana": [{"text": "そして"}],
         "sense": [{"partOfSpeech": ["conj"], "gloss": [{"text": "and then"}]}]},
    ]}), encoding="utf-8")
    entries, report = convert(path, row(format="jmdict", sourceLang="ja", targetLang="en"))
    assert entries[0].headword == "犬" and entries[0].reading == "いぬ"
    assert entries[0].senses[0].definition == "dog; canine"
    assert entries[1].headword == "そして" and entries[1].reading is None
    assert entries[1].pos == "conj" and entries[1].posLabel == "conj"
    assert "common" in report.dropped_fields


# ----------------------------------------------------------------------------------------- moedict

def test_moedict_reads_the_heteronym_shape(tmp_path):
    path = tmp_path / "moedict.json"
    path.write_text(json.dumps([{"title": "漢字", "heteronyms": [
        {"bopomofo2": "hàn zì", "definitions": [{"def": "中國文字。", "example": ["例句"]}]}]}]),
        encoding="utf-8")
    entries, _ = convert(path, row(format="moedict", sourceLang="zh-Hant", targetLang="zh-Hant"))
    assert entries[0].headword == "漢字" and entries[0].reading == "hàn zì"
    assert entries[0].senses[0].examples[0].text == "例句"


# ------------------------------------------------------------------------------------- packing up

def test_the_fields_tier_payload_is_an_array_and_omits_empty_fields(kaikki_file):
    packed = list(source_entries(kaikki_file, row(format="wiktextract", tier="fields"),
                                 BuildReport()))
    articles = json.loads(packed[0].payload)
    assert isinstance(articles, list) and len(articles) == 1
    assert "register" in articles[0] and "reading" not in articles[0]


def test_the_html_tier_produces_a_display_fragment(kaikki_file):
    packed = list(source_entries(kaikki_file, row(format="wiktextract", tier="html"), BuildReport()))
    markup = packed[0].payload.decode()
    assert markup.startswith("<h1>gratis</h1>") and "<ol>" in markup


def test_an_unknown_format_is_refused_by_name(kaikki_file):
    with pytest.raises(KeyError, match="nonesuch"):
        list(source_entries(kaikki_file, row(format="nonesuch"), BuildReport()))


# ------------------------------------------------------------------------------- shared behaviour

def test_restyle_strips_presentation_and_keeps_structure():
    """FreeDict payloads carry inline colours that fight Acervo's theme in both light and dark."""
    markup = '<div class="pos"><font color="green">verb</font></div><i style="color:red">x</i>'
    assert restyle(markup) == '<div class="pos">verb</div><i>x</i>'


@pytest.mark.parametrize("label,expected", [
    ("noun", "noun"), ("Verb", "verb"), ("interjection", "expression"),
    ("preposition", "prep"), ("postp", "prep"), ("conj", "conj"), ("pron", "pron"), ("article", "det"),
    ("particle", "particle"), ("suffix", None), ("character", None), ("", None), (None, None),
])
def test_part_of_speech_maps_only_when_it_genuinely_matches(label, expected):
    mapped, kept = resolve_pos(label)
    assert mapped == expected
    assert kept == (label.strip() if label else None)


# ----------------------------------------------------------------------------------- the catalogue

def test_every_catalogue_row_is_coherent():
    rows = load_catalogue()
    assert len(rows) > 40, "the catalogue should carry real breadth, not a token few rows"
    seen = set()
    for entry in rows:
        assert entry.id not in seen, f"duplicate catalogue id {entry.id}"
        seen.add(entry.id)
        assert entry.kind in {"offline", "online", "link"}
        assert entry.tier in {"fields", "html"}
        assert entry.url.startswith("https://"), f"{entry.id} must be fetched over https"
        assert entry.licence and entry.attribution, f"{entry.id} must say who wrote it"
        if entry.kind == "offline":
            assert entry.format in CONVERTERS, f"{entry.id} names an unknown format {entry.format!r}"
        else:
            assert entry.format is None, f"{entry.id} is {entry.kind} and needs no converter"


def test_a_downloaded_file_is_kept_under_a_name_of_its_own():
    """A download is found again by its name, and every Wiktionary edition's file is called the same."""
    named: dict[str, set[str]] = {}
    for entry in load_catalogue():
        if entry.kind == "offline" and not entry.option("resolve"):
            named.setdefault(entry.option("filename") or entry.url.rsplit("/", 1)[-1], set()).add(entry.url)
    assert not {name: urls for name, urls in named.items() if len(urls) > 1}


def test_the_catalogue_keeps_unclear_provenance_out():
    """§9: BKRS is the best zh→ru content available and the murkiest licensing here. Someone can
    add it themselves; Acervo should not suggest it."""
    identifiers = {entry.id for entry in load_catalogue()}
    assert not {identifier for identifier in identifiers if "bkrs" in identifier.lower()}


# ------------------------------------------------------------------- wiktextract: gender and variants

def _kaikki(tmp_path, records) -> Path:
    path = tmp_path / "gendered.jsonl"
    path.write_text("\n".join(json.dumps(record, ensure_ascii=False) for record in records), encoding="utf-8")
    return path


def test_wiktextract_reads_gender_from_the_tags_it_normalised(tmp_path):
    path = _kaikki(tmp_path, [{
        "word": "asco", "pos": "noun", "lang_code": "es",
        "head_templates": [{"name": "es-noun", "args": {"1": "m"}, "expansion": "asco m (plural ascos)"}],
        "sounds": [{"ipa": "/ˈasko/"}, {"ipa": "[ˈas.ko]"}],
        "senses": [{"glosses": ["disgust"], "tags": ["masculine"]}],
    }])
    [entry], _ = convert(path, row(format="wiktextract"))
    assert entry.genders == ["masculine"]
    assert entry.ipa == "/ˈasko/" and entry.ipas == ["/ˈasko/", "[ˈas.ko]"]


def test_wiktextract_keeps_both_genders_of_a_homograph(tmp_path):
    path = _kaikki(tmp_path, [
        {"word": "livre", "pos": "noun", "lang_code": "fr", "tags": ["masculine"],
         "senses": [{"glosses": ["book"]}]},
        {"word": "livre", "pos": "noun", "lang_code": "fr", "tags": ["feminine"],
         "senses": [{"glosses": ["pound"]}]},
    ])
    [entry], _ = convert(path, row(format="wiktextract", sourceLang="fr"))
    assert entry.genders == ["masculine", "feminine"]


def test_wiktextract_reads_gender_off_the_headword_line_when_nothing_is_tagged(tmp_path):
    # Russian in the English edition: the gender is only in the line `соба́ка • (sobáka) f anim (…)`.
    path = _kaikki(tmp_path, [{
        "word": "собака", "pos": "noun", "lang_code": "ru",
        "head_templates": [{"name": "ru-noun+", "expansion":
                            "соба́ка • (sobáka) f anim (genitive соба́ки, male equivalent соба́кен (sobáken))"}],
        "senses": [{"glosses": ["dog"]}],
    }])
    [entry], _ = convert(path, row(format="wiktextract", sourceLang="ru"))
    assert entry.genders == ["feminine"]


def test_wiktextract_gives_no_gender_outside_nouns(tmp_path):
    path = _kaikki(tmp_path, [{
        "word": "asqueroso", "pos": "adj", "lang_code": "es",
        "head_templates": [{"expansion": "asqueroso (feminine asquerosa, masculine plural asquerosos)"}],
        "senses": [{"glosses": ["disgusting"], "tags": ["masculine"]}],
    }])
    [entry], _ = convert(path, row(format="wiktextract"))
    assert entry.genders == []


def test_wiktextract_keeps_every_variant_transcription_with_the_displayed_one_first(tmp_path):
    path = _kaikki(tmp_path, [{
        "word": "calle", "pos": "noun", "lang_code": "es", "tags": ["feminine"],
        "sounds": [{"ipa": "/ˈkaʝe/"}, {"ipa": "[ˈka.ʝe]"}, {"ipa": "/ˈkaʎe/"}, {"ipa": "/ˈkaʃe/"},
                   {"ipa": "/ˈkaʝe/"}],
        "senses": [{"glosses": ["street"]}],
    }])
    [entry], _ = convert(path, row(format="wiktextract"))
    assert entry.ipa == "/ˈkaʝe/"
    assert entry.ipas == ["/ˈkaʝe/", "/ˈkaʎe/", "/ˈkaʃe/", "[ˈka.ʝe]"]
    payload = json.loads(entry.payload())[0]
    assert payload["genders"] == ["feminine"] and payload["ipas"][2] == "/ˈkaʃe/"


def _sounded(tmp_path, word, *records, lang="es"):
    """One noun entry from records giving these `sounds`, one list per record."""
    path = _kaikki(tmp_path, [{"word": word, "pos": "noun", "lang_code": lang, "sounds": sounds,
                               "senses": [{"glosses": ["x"]}]} for sounds in records])
    [entry], _ = convert(path, row(format="wiktextract", sourceLang=lang))
    return entry


def test_a_plural_beside_the_tagged_singular_is_left_out(tmp_path):
    entry = _sounded(tmp_path, "arena", [{"ipa": "[aˈɾe.na]", "tags": ["singular"]},
                                         {"ipa": "[aˈɾe.nas]", "tags": ["plural"]}])
    assert entry.ipa == "[aˈɾe.na]" and entry.ipas == []


def test_a_plural_beside_an_untagged_singular_is_left_out(tmp_path):
    entry = _sounded(tmp_path, "Sinus", [{"ipa": "[ˈziːnʊs]"}, {"ipa": "[ˈziːnuːs]", "tags": ["plural"]}],
                     lang="de")
    assert entry.ipa == "[ˈziːnʊs]" and entry.ipas == []


def test_a_plural_only_noun_keeps_its_transcriptions_and_drops_the_placeholder(tmp_path):
    entry = _sounded(tmp_path, "ABC-Waffen", [{"ipa": "[-]", "tags": ["singular"]},
                                              {"ipa": "[ˌaːˌbeːˈtseːˌvafən]", "tags": ["plural"]}], lang="de")
    assert entry.ipa == "[ˌaːˌbeːˈtseːˌvafən]" and entry.ipas == []
    entry = _sounded(tmp_path, "synapses", [{"ipa": "/ˈsɪnæpsɪz/", "tags": ["plural"]},
                                            {"ipa": "/sɪˈnæpsiːz/", "tags": ["plural"]}], lang="en")
    assert entry.ipas == ["/ˈsɪnæpsɪz/", "/sɪˈnæpsiːz/"]


def test_a_transcription_of_both_numbers_is_the_headwords(tmp_path):
    entry = _sounded(tmp_path, "prix fixe", [{"ipa": "/(ˈ)pɹiː ˈfiːks/", "tags": ["plural", "singular"]},
                                             {"ipa": "/(ˈ)pɹiː ˈfɪks/", "tags": ["plural", "singular"]}], lang="en")
    assert entry.ipas == ["/(ˈ)pɹiː ˈfiːks/", "/(ˈ)pɹiː ˈfɪks/"]


def test_a_plural_is_left_out_only_beside_its_own_records_singular(tmp_path):
    entry = _sounded(tmp_path, "pain", [{"ipa": "/peɪn/", "tags": ["singular"]}],
                       [{"ipa": "/peɪnz/", "tags": ["plural"]}], lang="en")
    assert entry.ipas == ["/peɪn/", "/peɪnz/"]


def test_a_single_transcription_is_not_repeated_as_a_list(tmp_path):
    path = _kaikki(tmp_path, [{"word": "sol", "pos": "noun", "lang_code": "es", "sounds": [{"ipa": "/ˈsol/"}],
                               "senses": [{"glosses": ["sun"]}]}])
    [entry], _ = convert(path, row(format="wiktextract"))
    assert "ipas" not in json.loads(entry.payload())[0]
