"""What KanjiVG says a kanji is made of, with KANJIDIC2's readings and meanings, for reading.

    python3 experiments/kanji-parts/look.py           # the twenty kanji, as a Markdown table
    python3 experiments/kanji-parts/look.py 語 裏     # any others
    python3 experiments/kanji-parts/look.py count     # the Japanese starter's kanji, counted

Both files are downloaded once into the ignored `out/cache/`. KanjiVG is the release the Write sheet's
strokes are pinned to (`deploy/acervo/strokes/pin.json`), checked against its digest. KANJIDIC2's
address always serves its newest release.

A part is a KanjiVG group that names an element. A group that names none is looked inside, and two
groups of one element split around another (`kvg:part`, 衣 around 里 in 裏) are one part. Strokes are
counted in path order, the order the Write sheet's strokes are in, so a part could light them. A variant
(亻) takes its meaning from the character it stands for (`kvg:original`, 人).

Where KANJIDIC2 has no meaning for a part, Make Me a Hanzi's (the Chinese card's table) is shown
in brackets, to see whether it would fill the gap.

Only the standard library.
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = HERE / "out" / "cache"
PIN = json.loads((ROOT / "deploy" / "acervo" / "strokes" / "pin.json").read_text(encoding="utf-8"))["datasets"]["ja"]
KANJIDIC = "http://www.edrdg.org/kanjidic/kanjidic2.xml.gz"
KVG = "{http://kanjivg.tagaini.net}"
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003134f]")
#: Japanese-only forms, pictures and ordinary compounds, all from the Japanese starter's headwords.
TWENTY = "気広売図黒楽歩薬駅鉄車山雨木休明時間新校"

sys.path.insert(0, str(ROOT / "web" / "src" / "characters"))
import build_parts  # noqa: E402

CHINESE = json.loads(build_parts.TARGET.read_text(encoding="utf-8"))["characters"]


def download(url: str, name: str, digest: str | None = None) -> bytes:
    path = CACHE / name
    if not path.is_file():
        CACHE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as answer:
            path.write_bytes(answer.read())
    payload = path.read_bytes()
    if digest and hashlib.sha256(payload).hexdigest() != digest:
        raise SystemExit(f"{path} is not the pinned file")
    return gzip.decompress(payload)


def kanjivg() -> dict[str, ElementTree.Element]:
    found = {}
    for kanji in ElementTree.fromstring(download(PIN["url"], "kanjivg.xml.gz", PIN["sha256"])).iter("kanji"):
        code = kanji.attrib["id"].rsplit("_", 1)[1]
        if "-" not in code:  # variant drawings carry a suffix; the plain one is the one written
            found[chr(int(code, 16))] = kanji
    return found


def kanjidic() -> tuple[dict[str, dict], str]:
    root = ElementTree.fromstring(download(KANJIDIC, "kanjidic2.xml.gz"))
    found = {}
    for character in root.iter("character"):
        literal = character.findtext("literal")
        found[literal] = {
            "on": [one.text for one in character.iter("reading") if one.get("r_type") == "ja_on"],
            "kun": [one.text for one in character.iter("reading") if one.get("r_type") == "ja_kun"],
            "meanings": [one.text for one in character.iter("meaning") if one.get("m_lang") is None],
            "grade": character.findtext("misc/grade"),
        }
    return found, root.findtext("header/date_of_creation") or "?"


def parts(kanji: ElementTree.Element) -> list[dict]:
    """The top parts of one kanji: element, the character for its meaning, its strokes."""
    paths = list(kanji.iter("path"))
    order = {path.attrib["id"]: index for index, path in enumerate(paths)}
    root = next(kanji.iter("g"))
    itself = root.get(f"{KVG}element")
    found: list[dict] = []

    def walk(group: ElementTree.Element) -> None:
        for child in group:
            if child.tag == "path":
                continue
            element = child.get(f"{KVG}element")
            if element and element != itself:
                strokes = [order[path.attrib["id"]] for path in child.iter("path")]
                same = next((one for one in found if one["element"] == element and child.get(f"{KVG}part")
                             and one["split"]), None)
                if same:
                    same["strokes"] += strokes
                else:
                    found.append({"element": element, "original": child.get(f"{KVG}original") or element,
                                  "strokes": strokes, "split": bool(child.get(f"{KVG}part"))})
            else:
                walk(child)
    walk(root)
    return found


def meaning_of(character: str, dictionary: dict) -> str:
    entry = dictionary.get(character)
    if entry and entry["meanings"]:
        return build_parts.meaning("; ".join(entry["meanings"]))
    chinese = CHINESE.get(character)
    return f"[{chinese[1]}]" if chinese and chinese[1] else "—"


def readings(entry: dict | None) -> str:
    if not entry:
        return "—"
    return "・".join(entry["on"][:2] + entry["kun"][:2])


def row(character: str, drawn: dict, dictionary: dict) -> str:
    entry = dictionary.get(character)
    kanji = drawn.get(character)
    if kanji is None:
        shown = "*not in KanjiVG*"
    else:
        found = parts(kanji)
        shown = "<br>".join(
            f"{one['element']}{'' if one['original'] == one['element'] else ' (' + one['original'] + ')'}"
            f" · strokes {','.join(str(stroke + 1) for stroke in one['strokes'])}"
            f" · {meaning_of(one['original'], dictionary)}" for one in found) or "*not split*"
    chinese = "yes" if character in CHINESE else "**no**"
    return f"| {character} | {readings(entry)} | {meaning_of(character, dictionary)} | {shown} | {chinese} |"


def starter() -> list[str]:
    heads = (path.read_text(encoding="utf-8").split("headword: ", 1)[1].split("\n", 1)[0]
             for path in sorted((ROOT / "vocabularies" / "ja-JP" / "ja").glob("*.yaml")))
    return list(dict.fromkeys(one for head in heads for one in HAN.findall(head)))


def count(drawn: dict, dictionary: dict) -> None:
    kanji = starter()
    split = [one for one in kanji if one in drawn and parts(drawn[one])]
    every_part = [part["original"] for one in split for part in parts(drawn[one])]
    print(f"Kanji in the Japanese starter's headwords: {len(kanji)}")
    print(f"  in KanjiVG: {sum(one in drawn for one in kanji)}; split into parts: {len(split)}")
    print(f"  in KANJIDIC2 with an English meaning: {sum(bool(dictionary.get(one, {}).get('meanings')) for one in kanji)}")
    missing = [one for one in kanji if one not in CHINESE]
    print(f"  missing from the Chinese table: {len(missing)} ({''.join(missing)})")
    print(f"Parts across them: {len(every_part)}; distinct: {len(set(every_part))}")
    print(f"  with a KANJIDIC2 meaning: {sum(bool(dictionary.get(one, {}).get('meanings')) for one in every_part)}")
    print(f"  with only Make Me a Hanzi's: "
          f"{sum(not dictionary.get(one, {}).get('meanings') and bool(CHINESE.get(one, [None, ''])[1]) for one in every_part)}")
    none = sorted({one for one in every_part if meaning_of(one, dictionary) == "—"})
    print(f"  with neither: {sum(meaning_of(one, dictionary) == '—' for one in every_part)} ({''.join(none)})")


def main(argv: list[str]) -> None:
    drawn = kanjivg()
    dictionary, date = kanjidic()
    if argv == ["count"]:
        count(drawn, dictionary)
        return
    print(f"KanjiVG {PIN['version']}, KANJIDIC2 of {date}\n")
    print("| Kanji | Readings | Meaning | Parts (KanjiVG) | In the Chinese table |")
    print("| --- | --- | --- | --- | --- |")
    for character in "".join(argv) or TWENTY:
        print(row(character, drawn, dictionary))


if __name__ == "__main__":
    main(sys.argv[1:])
