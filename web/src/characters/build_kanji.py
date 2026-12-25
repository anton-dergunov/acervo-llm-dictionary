"""Write `kanji.json` beside this file: what each kanji is made of, for the character card.

    python3 web/src/characters/build_kanji.py                       # downloads both sources
    python3 web/src/characters/build_kanji.py KANJIVG.gz KANJIDIC.gz # from copies already here

Three sources (`docs/features/articles.md`, "The character card"):

- **KanjiVG** (CC BY-SA 3.0), the release the Write sheet's strokes are pinned to
  (`deploy/acervo/strokes/pin.json`, verified against its digest), so a part's strokes are the sheet's:
  the parts are its groups that name an element. A group naming none is looked inside, and the two halves
  of a part split around another (衣 around 里 in 裏) are one part. A variant is given as the character it
  stands for (亻 as 人), whose meaning it has. KanjiVG's sound part (`kvg:phon`) is the Chinese sound: it is
  the sound here only where it shares an on'yomi with the kanji (時 ジ from 寺 ジ). A two-part kanji with a
  sound part has the meaning in the other.
- **KANJIDIC2** (EDRDG, CC BY-SA 4.0): readings and English meanings. Its address always serves the newest
  release, so what is committed is the table, with the date of the release it was made from. Radical
  names, country abbreviations (米 "USA"), units and counters are left out of a meaning.
- **`kanjiForms.json`** beside this file (`experiments/kanji-parts/forms.py`): a Japanese simplified form
  (売 from 賣) is shown whole, with its old form, since its parts are often shapes rather than meanings.
  It is cut where its own Japanese origin names its parts (臓), or where every part is also one of the old
  form's in `parts.json` (渇 is 氵 and 曷, as 渴 is). A kanji Wiktionary calls a picture (車) is not cut
  either, unless it has a sound part.

The kanji are Jōyō and Jinmeiyō (KANJIDIC2 grades 1–10), and each part as a row of its own for its
reading and meaning. A kanji is `[readings, meaning, parts, roles, strokes]`, and a simplified one has its
old form after them. `roles` has a letter for each part: `s` meaning, `p` sound, `.` not known. `strokes` has
a digit for each stroke, the part it belongs to, or `.`.

Only the standard library, and `build_parts.py` beside this file for the shapes a part takes.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_parts import VARIANTS  # noqa: E402

HERE = Path(__file__).resolve().parent
TARGET = HERE / "kanji.json"
FORMS = HERE / "kanjiForms.json"
CHINESE = HERE / "parts.json"
PIN = HERE.parents[2] / "deploy" / "acervo" / "strokes" / "pin.json"
KANJIDIC = "http://www.edrdg.org/kanjidic/kanjidic2.xml.gz"
KVG = "{http://kanjivg.tagaini.net}"
TAUGHT = 10
LONGEST_MEANING = 48
READINGS = 2
RADICAL = re.compile(r"\s*radical(?: variant)? \(no\.\s*\d+\)$")
#: Senses that are an abbreviation's or a unit's, not the kanji's: 米 "USA", 里 "ri".
STRAY = {"Turkey", "USA", "America", "Japan", "Asia", "England", "Britain", "France", "Germany", "Russia", "Holland",
         "Netherlands", "India", "Spain", "Italy", "Portugal", "Prussia", "Australia", "Europe", "Korea", "Mexico",
         "Brazil", "Belgium", "Africa", "Austria", "Paris", "Sweden", "Denmark", "Persia", "metre", "meter",
         "ri", "shaku", "shō", "jō", "chō", "momme", "ryō", "koku", "tsubo"}


def parts_of(kanji: ElementTree.Element) -> tuple[list[dict], list[ElementTree.Element]]:
    """The parts of one KanjiVG kanji, each with its strokes, and its paths in writing order."""
    paths = list(kanji.iter("path"))
    order = {path.attrib["id"]: index for index, path in enumerate(paths)}
    root = next(kanji.iter("g"))
    itself = root.get(f"{KVG}element")
    found: list[dict] = []

    def walk(group: ElementTree.Element) -> None:
        for child in group:
            if child.tag != "g":
                continue
            element = child.get(f"{KVG}element")
            if not element or element == itself:
                walk(child)
                continue
            letter = child.get(f"{KVG}original") or element
            if len(letter) != 1:
                continue  # a glyph KanjiVG names by a code (CDP-8BC4 in 原): no character to explain it by
            strokes = [order[path.attrib["id"]] for path in child.iter("path")]
            split = bool(child.get(f"{KVG}part"))
            half = next((one for one in found if split and one["split"] and one["letter"] == letter), None)
            if half:
                half["strokes"] += strokes
            else:
                found.append({"letter": letter, "strokes": strokes, "split": split, "sound": bool(child.get(f"{KVG}phon"))})
    walk(root)
    return found, paths


def senses(meanings: list[str]) -> str:
    kept: list[str] = []
    names: list[str] = []
    for sense in (one.strip() for one in meanings):
        radical = RADICAL.search(sense)
        if radical:
            if name := sense[:radical.start()].replace(" radical or ", " or ").strip():
                names.append(name)
        elif sense not in STRAY and not re.search(r"\d", sense) and not sense.startswith(("counter for", "(")):
            kept.append(sense)
    text = ""
    for sense in dict.fromkeys(kept or names):
        longer = f"{text}; {sense}" if text else sense
        if text and len(longer) > LONGEST_MEANING:
            break
        text = longer
    return text


def readings(on: list[str], kun: list[str]) -> str:
    stems = dict.fromkeys(one.replace(".", "").strip("-") for one in kun)
    return "・".join(list(dict.fromkeys(on))[:READINGS] + [one for one in stems if one][:READINGS])


def kanjidic(payload: bytes) -> tuple[dict[str, dict], str]:
    root = ElementTree.fromstring(payload)
    found = {}
    for character in root.iter("character"):
        found[character.findtext("literal")] = {
            "on": [one.text for one in character.iter("reading") if one.get("r_type") == "ja_on"],
            "kun": [one.text for one in character.iter("reading") if one.get("r_type") == "ja_kun"],
            "meanings": [one.text for one in character.iter("meaning") if one.get("m_lang") is None],
            "grade": int(character.findtext("misc/grade") or 0),
        }
    return found, root.findtext("header/date_of_creation") or ""


def kanjivg(payload: bytes) -> dict[str, ElementTree.Element]:
    found = {}
    for kanji in ElementTree.fromstring(payload).iter("kanji"):
        code = kanji.attrib["id"].rsplit("_", 1)[1]
        if "-" not in code:  # a variant drawing carries a suffix; the plain one is the one written
            found[chr(int(code, 16))] = kanji
    return found


def same_part(letter: str) -> str:
    """A part under one name whichever shape it takes: 氵 and 水 are one."""
    return next((group[0] for group in VARIANTS if letter in group), letter)


def row(character: str, kanji: ElementTree.Element | None, entry: dict, dictionary: dict, forms: dict,
        chinese: dict) -> list[str]:
    said = [readings(entry["on"], entry["kun"]), senses(entry["meanings"])]
    form = forms.get(character, {})
    old = [form["old"]] if "old" in form else []
    if kanji is None:
        return [*said, "", "", "", *old]
    found, paths = parts_of(kanji)
    if old and "parts" not in form:
        before = {same_part(one) for one in (chinese.get(old[0]) or ["", "", ""])[2]}
        if not found or not {same_part(part["letter"]) for part in found} <= before:
            return [*said, "", "", "", *old]
    on = set(entry["on"])
    roles = ["p" if part["sound"] and on & set(dictionary.get(part["letter"], {}).get("on", [])) else "."
             for part in found]
    if roles.count("p") == 1 and len({part["letter"] for part in found}) == 2:
        roles = [role if role == "p" else "s" for role in roles]
    if form.get("picture") and "p" not in roles:
        found, roles = [], []
    if len(found) > 10:
        raise ValueError(f"{character} has {len(found)} parts; a stroke names its part in one digit")
    strokes = ["."] * len(paths) if found else []
    for index, part in enumerate(found):
        for stroke in part["strokes"]:
            strokes[stroke] = str(index)
    return [*said, "".join(part["letter"] for part in found), "".join(roles), "".join(strokes), *old]


def table(drawn: bytes, dictionary_xml: bytes, forms: dict, chinese: dict) -> dict:
    strokes = kanjivg(drawn)
    dictionary, date = kanjidic(dictionary_xml)
    characters: dict[str, list[str]] = {}
    for character, entry in dictionary.items():
        if 0 < entry["grade"] <= TAUGHT:
            characters[character] = row(character, strokes.get(character), entry, dictionary, forms, chinese)
    for found in list(characters.values()):
        for part in found[2]:
            if part not in characters and part in dictionary:
                entry = dictionary[part]
                characters[part] = [readings(entry["on"], entry["kun"]), senses(entry["meanings"]), "", "", ""]
    return {"source": f"KanjiVG {pin()['version']} · CC BY-SA 3.0; KANJIDIC2 of {date} (EDRDG) · CC BY-SA 4.0; "
                      "simplified forms: Wiktionary · CC BY-SA 4.0",
            "characters": characters}


def pin() -> dict:
    return json.loads(PIN.read_text(encoding="utf-8"))["datasets"]["ja"]


def written(data: dict) -> str:
    dump = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    lines = ",\n".join(f"{dump(key)}:{dump(value)}" for key, value in data["characters"].items())
    return f'{{"source":{dump(data["source"])},"characters":{{\n{lines}\n}}}}\n'


def download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as answer:
        return answer.read()


def main() -> None:
    drawn = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else download(pin()["url"])
    if hashlib.sha256(drawn).hexdigest() != pin()["sha256"]:
        raise SystemExit("That is not the pinned KanjiVG release.")
    dictionary = Path(sys.argv[2]).read_bytes() if len(sys.argv) > 2 else download(KANJIDIC)
    forms = json.loads(FORMS.read_text(encoding="utf-8"))["characters"]
    chinese = json.loads(CHINESE.read_text(encoding="utf-8"))["characters"]
    data = table(gzip.decompress(drawn), gzip.decompress(dictionary), forms, chinese)
    TARGET.write_text(written(data), encoding="utf-8")
    print(f"{len(data['characters'])} characters, {TARGET.stat().st_size // 1000} KB")


if __name__ == "__main__":
    main()
