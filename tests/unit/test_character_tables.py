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
