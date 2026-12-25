"""Write `parts.json` beside this file: what each Chinese character is made of.

    python3 web/src/characters/build_parts.py            # downloads the pinned dictionary.txt
    python3 web/src/characters/build_parts.py FILE.txt   # from a copy already here, still verified

Two sources (`docs/features/articles.md`, "The character card"):

- **Make Me a Hanzi's `dictionary.txt`** (LGPL 3 or later), pinned below: each character's parts, the
  part every stroke belongs to, its Pinyin and its meaning. Its origin hints are left out, because for
  characters it calls pictures or ideas they are often folk stories.
- **`roles.json`** beside this file: which part Wiktionary says carries the meaning and which the
  sound (`experiments/character-parts/roles.py`).

A part's role is Wiktionary's where the part is still visible in the character. Where simplification put
another part in the sound's place, Make Me a Hanzi's is taken if the part still rhymes with the
character. Where Wiktionary says nothing, Make Me a Hanzi's is taken as it is. Otherwise the part has none. A character either
source calls a picture (车, a cart) has no parts at all, unless Wiktionary gives them roles: cut up, it would be
a seven and a ten.

A character is `[Pinyin, meaning, parts, roles, strokes]`. `roles` has a letter for each part: `s` meaning,
`p` sound, `b` both, `.` neither known. `strokes` has a digit for each stroke, the part it belongs to, or `.`.

Only the standard library.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE / "parts.json"
ROLES = HERE / "roles.json"
COMMIT = "bddc96d41bef78427ed0e034e9f7e31d71fd1b92"
URL = f"https://raw.githubusercontent.com/skishore/makemeahanzi/{COMMIT}/dictionary.txt"
SHA256 = "744bb05d5b0742e9ee35c37791f94d56a173349b3367569e7ca11e510364d203"

ARITY = {**dict.fromkeys("⿰⿱⿴⿵⿶⿷⿸⿹⿺⿻", 2), **dict.fromkeys("⿲⿳", 3)}
UNKNOWN = "？"
#: One part under two shapes: the character it is, and what it becomes beside another.
VARIANTS = ("人亻", "水氵氺", "冰冫仌⺀", "言讠訁", "心忄⺗", "手扌龵", "肉⺼", "食饣飠", "金钅釒", "糸纟糹", "艸艹䒑", "犬犭",
            "辵辶", "示礻", "衣衤", "火灬", "玉王", "竹⺮", "刀刂", "攴攵", "网罒⺳", "爪爫", "足⻊", "邑阝", "阜阝",
            "老耂", "牛牜", "尢尣", "戶户", "卩㔾", "彐彑", "小⺌")
LONGEST_MEANING = 48
#: Where the source names the wrong part, found by reading (`experiments/character-parts/`).
CORRECTIONS = {"居": "⿸尸古"}

Tree = str | tuple[str, list]


def parse(text: str) -> Tree:
    """An ideographic description (`⿰⺼⿱亠凶`) as a tree of its parts."""
    def read(at: int) -> tuple[Tree, int]:
        if text[at] not in ARITY:
            return text[at], at + 1
        start, children = at, []
        at += 1
        for _ in range(ARITY[text[start]]):
            child, at = read(at)
            children.append(child)
        return (text[start:at], children), at
    return read(0)[0]


def parts_of(tree: Tree, named: dict[str, str], itself: str) -> list[tuple[str, tuple[int, ...]]]:
    """The parts to show, each with its place in the tree. A group that is itself a character is one part."""
    def walk(node: Tree, path: tuple[int, ...]) -> list[tuple[str, tuple[int, ...]]]:
        if isinstance(node, str):
            return [] if node in (UNKNOWN, itself) else [(node, path)]
        name = named.get(node[0]) if path else None
        if name and name != itself:
            return [(name, path)]
        return [found for index, child in enumerate(node[1]) for found in walk(child, (*path, index))]
    return walk(tree, ())


def bare(pinyin: str) -> str:
    return "".join(one for one in unicodedata.normalize("NFD", pinyin.lower())
                   if not unicodedata.combining(one) or one == "\u0308")


def rhyme(pinyin: str) -> str:
    """The syllable from its main vowel on: `ong` of zhōng, `an` of xiān."""
    final = re.sub(r"^(zh|ch|sh|[bpmfdtnlgkhjqxrzcsyw])", "", bare(pinyin))
    return re.sub(r"^[iu\u0308]+(?=[aeo])", "", final)


def meaning(definition: str) -> str:
    """The first senses, as many as stay a glance long."""
    kept = ""
    for sense in re.split(r";\s*", definition):
        longer = f"{kept}; {sense}" if kept else sense
        if kept and len(longer) > LONGEST_MEANING:
            break
        kept = longer
    return kept


def claims(row: dict, letters: list[str]) -> dict[str, str]:
    """Part → role as Make Me a Hanzi has it."""
    etymology = row.get("etymology") or {}
    if etymology.get("type") == "pictophonetic":
        found = {}
        for role, key in (("s", "semantic"), ("p", "phonetic")):
            if part := etymology.get(key):
                found[part] = "b" if part in found else role
        return found
    said = re.search(r"(\S)\s+(?:also\s+)?provides the pronunciation", etymology.get("hint") or "")
    if said and said[1] in letters:
        others = [one for one in letters if one != said[1]]
        return {said[1]: "p", **({others[0]: "s"} if len(others) == 1 else {})}
    return {}


def forms(part: str, simplified: dict[str, str]) -> set[str]:
    found = {part, simplified.get(part, part)}
    for group in VARIANTS:
        if found & set(group):
            found |= set(group)
    return found


def roles_for(character: str, letters: list[str], row: dict, rows: dict[str, dict], scholarly: dict) -> list[str]:
    claimed = claims(row, letters)
    entry = scholarly["characters"].get(character)
    if entry is None:
        return [claimed.get(one, ".") for one in letters]
    if "parts" not in entry:
        return ["."] * len(letters)
    simplified, became = scholarly["simplified"], entry.get("became", {})
    readings = {rhyme(one) for one in row["pinyin"]}
    rhymes = lambda part: bool(readings & {rhyme(one) for one in rows.get(part, {}).get("pinyin") or []})  # noqa: E731
    known: dict[str, str] = {}
    for part, role in entry["parts"].items():
        if role:
            for form in forms(part, simplified):
                known.setdefault(form, "b" if role == "sp" else role)
            # What simplification put in its place sounds the character only if it does: 中 in 钟, not 力 in 边.
            if "p" in role and part in became and rhymes(became[part]):
                known.setdefault(became[part], "p")
    found = [known.get(one, ".") for one in letters]
    sounded = any("p" in role for role in entry["parts"].values())
    if sounded and not set(found) & {"p", "b"}:
        for index, one in enumerate(letters):
            if found[index] == "." and claimed.get(one) in ("p", "b") and rhymes(one):
                found[index] = "p"
    return found


def table(text: str, scholarly: dict) -> dict:
    rows = {row["character"]: row for row in map(json.loads, text.splitlines())}
    for character, shape in CORRECTIONS.items():
        if character in rows:
            rows[character]["decomposition"] = shape
    named: dict[str, str] = {}
    shared: set[str] = set()
    for character, row in rows.items():
        shape = row["decomposition"]
        if UNKNOWN in shape or len(shape) < 3:
            continue
        if shape in named:
            shared.add(shape)
        named[shape] = character
    for shape in shared:
        del named[shape]

    characters = {}
    for character, row in rows.items():
        parts = parts_of(parse(row["decomposition"]), named, character)
        letters = [letter for letter, _ in parts]
        roles = roles_for(character, letters, row, rows, scholarly)
        picture = (scholarly["characters"].get(character, {}).get("picture")
                   or (row.get("etymology") or {}).get("type") == "pictographic")
        if picture and not set(roles) & {"s", "p", "b"}:
            parts, letters, roles = [], [], []
        strokes = ""
        for path in row["matches"]:
            at = next((index for index, (_, place) in enumerate(parts)
                       if path is not None and tuple(path[:len(place)]) == place), None)
            strokes += "." if at is None or not parts else str(at)
        characters[character] = [
            (row["pinyin"] or [""])[0], meaning(row.get("definition") or ""), "".join(letters),
            "".join(roles), strokes]
    return {"source": f"Make Me a Hanzi@{COMMIT[:12]} · LGPL-3.0-or-later; roles: Wiktionary · CC BY-SA 4.0",
            "characters": characters}


def written(data: dict) -> str:
    dump = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    lines = ",\n".join(f"{dump(key)}:{dump(value)}" for key, value in data["characters"].items())
    return f'{{"source":{dump(data["source"])},"characters":{{\n{lines}\n}}}}\n'


def main() -> None:
    if len(sys.argv) > 1:
        payload = Path(sys.argv[1]).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=120) as answer:
            payload = answer.read()
    if hashlib.sha256(payload).hexdigest() != SHA256:
        raise SystemExit("That is not the pinned dictionary.txt.")
    data = table(payload.decode("utf-8"), json.loads(ROLES.read_text(encoding="utf-8")))
    TARGET.write_text(written(data), encoding="utf-8")
    print(f"{len(data['characters'])} characters, {TARGET.stat().st_size // 1000} KB")


if __name__ == "__main__":
    main()
