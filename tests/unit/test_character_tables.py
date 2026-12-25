"""The tables behind the character card and the measure words (web/src/characters/), and the scripts
that make them. The scripts are run on small inputs here; the committed tables are held to what they
must say."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[2] / "web" / "src" / "characters"


def script(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PARTS = json.loads((HERE / "parts.json").read_text(encoding="utf-8"))["characters"]
MEASURES = json.loads((HERE / "measureWords.json").read_text(encoding="utf-8"))["words"]


def roles(character: str) -> dict[str, str]:
    _, _, letters, given, _ = PARTS[character]
    return dict(zip(letters, given, strict=True))


@pytest.mark.parametrize("character, expected", [
    ("妈", {"女": "s", "马": "p"}),
    ("错", {"钅": "s", "昔": "p"}),   # Make Me a Hanzi names no sound part; Wiktionary does
    ("钟", {"钅": "s", "中": "p"}),   # the part simplification put in the sound's place
    ("谢", {"讠": "s", "射": "p"}),   # a part that is a character stays whole
    ("话", {"讠": "s", "舌": "."}),   # 舌 only looks like the sound part that was there
    ("知", {"矢": ".", "口": "."}),   # the two sources disagree
    ("边", {"辶": "s", "力": "."}),   # nor does every part put in the sound's place sound it
    ("居", {"尸": "s", "古": "p"}),
    ("车", {}), ("象", {}),           # a picture is not cut up
])
def test_a_part_has_the_role_the_sources_support(character, expected):
    assert roles(character) == expected


def test_every_row_is_whole():
    for character, (_, _, letters, given, strokes) in PARTS.items():
        assert len(letters) == len(given) and set(given) <= set("spb."), character
        assert re.fullmatch(r"[0-9.]*", strokes) and all(
            digit == "." or int(digit) < len(letters) for digit in strokes), character
        assert all(letter in PARTS for letter in letters), character


def test_strokes_are_counted_as_the_write_sheet_counts_them():
    fixtures = HERE.parent / "testFixtures" / "strokes"
    for path in fixtures.glob("*.json"):
        assert len(PARTS[path.stem][4]) == len(json.loads(path.read_text(encoding="utf-8"))["strokes"])


def test_an_origin_hint_never_reaches_the_table():
    rows = [
        {"character": "好", "definition": "good", "pinyin": ["hǎo"], "decomposition": "⿰女子", "radical": "女",
         "etymology": {"type": "ideographic", "hint": "A woman 女 with a son 子"}, "matches": [[0], [0], [0], [1], [1], [1]]},
    ]
    text = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    build = script("build_parts")
    made = build.written(build.table(text, {"simplified": {}, "characters": {}}))
    assert "son" not in made
    assert json.loads(made)["characters"]["好"] == ["hǎo", "good", "女子", "..", "000111"]


def test_both_ways_cc_cedict_writes_a_measure_word():
    measures = script("build_measure_words").measures
    assert measures("book/CL:本[ben3],冊|册[ce4],部[bu4],個|个[ge4]") == [
        ["本", "本", "ben3"], ["冊", "册", "ce4"], ["部", "部", "bu4"]]
    assert measures("mountain (CL:座[zuo4])/surname Shan") == [["座", "座", "zuo4"]]
    assert measures("to be able/see also 能[neng2]") == []


@pytest.mark.parametrize("word, first", [("书", "本"), ("腿", "条"), ("狗", "只"), ("山", "座")])
def test_a_noun_has_its_measure_word(word, first):
    assert next(row for row in MEASURES if row[1] == word)[3][0][1] == first


# ── kanji ──

KANJI = json.loads((HERE / "kanji.json").read_text(encoding="utf-8"))["characters"]

SAMPLE_KANJIVG = """<kanjivg xmlns:kvg="http://kanjivg.tagaini.net">
<kanji id="kvg:kanji_06642"><g id="kvg:06642" kvg:element="時">
  <g id="kvg:06642-g1" kvg:element="日"><path id="kvg:06642-s1"/><path id="kvg:06642-s2"/></g>
  <g id="kvg:06642-g2" kvg:element="寺" kvg:phon="寺"><path id="kvg:06642-s3"/></g>
</g></kanji>
<kanji id="kvg:kanji_05f85"><g id="kvg:05f85" kvg:element="待">
  <g id="kvg:05f85-g1" kvg:element="彳"><path id="kvg:05f85-s1"/></g>
  <g id="kvg:05f85-g2" kvg:element="寺" kvg:phon="寺"><path id="kvg:05f85-s2"/></g>
</g></kanji>
<kanji id="kvg:kanji_088cf"><g id="kvg:088cf" kvg:element="裏">
  <g id="kvg:088cf-g1" kvg:element="衣" kvg:part="1"><path id="kvg:088cf-s1"/></g>
  <g id="kvg:088cf-g2"><g id="kvg:088cf-g3" kvg:element="里"><path id="kvg:088cf-s2"/></g>
    <g id="kvg:088cf-g4" kvg:element="衣" kvg:part="2"><path id="kvg:088cf-s3"/></g></g>
</g></kanji>
<kanji id="kvg:kanji_04f11"><g id="kvg:04f11" kvg:element="休">
  <g id="kvg:04f11-g1" kvg:element="亻" kvg:original="人"><path id="kvg:04f11-s1"/></g>
  <g id="kvg:04f11-g2" kvg:element="木"><path id="kvg:04f11-s2"/></g>
</g></kanji>
<kanji id="kvg:kanji_058f2"><g id="kvg:058f2" kvg:element="売">
  <g id="kvg:058f2-g1" kvg:element="士"><path id="kvg:058f2-s1"/></g>
  <g id="kvg:058f2-g2" kvg:element="儿"><path id="kvg:058f2-s2"/></g>
</g></kanji>
<kanji id="kvg:kanji_06e07"><g id="kvg:06e07" kvg:element="渇">
  <g id="kvg:06e07-g1" kvg:element="氵" kvg:original="水"><path id="kvg:06e07-s1"/></g>
  <g id="kvg:06e07-g2" kvg:element="曷"><path id="kvg:06e07-s2"/></g>
</g></kanji>
</kanjivg>"""


def kanjidic_entry(literal: str, on: str = "", kun: str = "", meanings: str = "", grade: int = 2) -> str:
    readings = "".join(f'<reading r_type="ja_on">{one}</reading>' for one in on.split()) + \
        "".join(f'<reading r_type="ja_kun">{one}</reading>' for one in kun.split())
    senses = "".join(f"<meaning>{one}</meaning>" for one in meanings.split("|") if one)
    return (f"<character><literal>{literal}</literal><misc><grade>{grade}</grade></misc>"
            f"<reading_meaning><rmgroup>{readings}{senses}</rmgroup></reading_meaning></character>")


SAMPLE_KANJIDIC = ("<kanjidic2><header><date_of_creation>2026-12-25</date_of_creation></header>"
                   + kanjidic_entry("時", "ジ", "とき -どき", "time|hour")
                   + kanjidic_entry("待", "タイ", "ま.つ", "wait")
                   + kanjidic_entry("寺", "ジ", "てら", "Buddhist temple", grade=0)
                   + kanjidic_entry("日", "ニチ ジツ", "ひ", "day|sun|Japan|counter for days", grade=0)
                   + kanjidic_entry("裏", "リ", "うら", "back|reverse")
                   + kanjidic_entry("休", "キュウ", "やす.む", "rest")
                   + kanjidic_entry("人", "ジン", "ひと", "person", grade=0)
                   + kanjidic_entry("売", "バイ", "う.る", "sell")
                   + kanjidic_entry("渇", "カツ", "かわ.く", "thirst")
                   + kanjidic_entry("广", "ゲン", "", "dotted cliff radical (no. 53)", grade=0)
                   + "</kanjidic2>")


def kanji_table() -> dict:
    forms = {"売": {"old": "賣"}, "渇": {"old": "渴"}}
    chinese = {"賣": ["mài", "sell", "士買", "..", ""], "渴": ["kě", "thirsty", "氵曷", "..", ""]}
    return script("build_kanji").table(SAMPLE_KANJIVG.encode(), SAMPLE_KANJIDIC.encode(), forms, chinese)


def test_a_kanji_sound_part_is_one_that_shares_an_on_reading():
    rows = kanji_table()["characters"]
    assert rows["時"] == ["ジ・とき・どき", "time; hour", "日寺", "sp", "001"]
    assert rows["待"][2:4] == ["彳寺", ".."]  # 寺 ジ is not 待 タイ


def test_a_kanji_part_split_around_another_is_one_part_and_a_variant_is_its_character():
    rows = kanji_table()["characters"]
    assert rows["裏"][2:] == ["衣里", "..", "010"]
    assert rows["休"][2] == "人木"
    assert rows["人"][1] == "person"  # a part has a row of its own, for its meaning


def test_a_simplified_kanji_is_whole_unless_its_parts_are_the_old_forms():
    rows = kanji_table()["characters"]
    assert rows["売"] == ["バイ・うる", "sell", "", "", "", "賣"]
    assert rows["渇"][2:] == ["水曷", "..", "01", "渴"]


def test_a_kanji_meaning_leaves_out_radical_names_abbreviations_and_counters():
    senses = script("build_kanji").senses
    assert senses(["day", "sun", "Japan", "counter for days"]) == "day; sun"
    assert senses(["dotted cliff radical (no. 53)"]) == "dotted cliff"
    assert senses(["spirit", "steam radical (no. 84)"]) == "spirit"
    assert senses(["axe", "1.32 lb", "catty"]) == "axe; catty"


def test_the_kanji_table_has_the_japanese_forms_the_chinese_one_lacks():
    for character in "気広売図駅":
        assert character not in PARTS
        assert KANJI[character][2] == "" and len(KANJI[character]) == 6
    assert KANJI["時"][2:4] == ["日寺", "sp"]


def test_every_kanji_row_is_whole():
    for character, row in KANJI.items():
        _, _, letters, roles, strokes, *old = row
        assert len(roles) == len(letters), character
        assert set(strokes) <= {".", *map(str, range(len(letters)))}, character
        assert all(len(one) == 1 for one in old), character
