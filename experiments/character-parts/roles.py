"""Which part of a character Wiktionary says carries the meaning, and which the sound.

An English Wiktionary "Glyph origin" states it in a template: `{{Han compound|金|昔|ls=psc|c1=s|c2=p}}`.
A simplified form's own page says what replaced what (`{{Han simp|鐘|f=童|t=中}}`) and sends the reader to
the traditional one, so the traditional form's origin is read for it.

    .venv/bin/python experiments/character-parts/roles.py fetch    # the pages, once; safe to rerun
    .venv/bin/python experiments/character-parts/roles.py write    # web/src/characters/roles.json

The characters are the commonest 3,000 and the Chinese starter's, with the traditional form of each.
The pages are cached with the character pictures' (ignored: Wiktionary's text is CC BY-SA and is only read
here). What is committed is which part has which role. No template, or one that names no roles, is no entry.
"""

from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "character-pictures"))

import origins  # noqa: E402
import run  # noqa: E402

origins.AGENT = "glyph-origin-reader/1.0 (reads Glyph origin sections)"
TARGET = ROOT / "web" / "src" / "characters" / "roles.json"
COMMON = 3000
HAN = re.compile(r"[\u2e80-\u2fdf\u3400-\u9fff\U00020000-\U0003ffff]")


def characters() -> list[str]:
    ranks, _, _ = run._ranks()
    found = dict.fromkeys(one for one, rank in sorted(ranks.items(), key=lambda item: item[1])
                          if rank < COMMON and HAN.match(one))
    for path in sorted((ROOT / "vocabularies" / "zh-CN" / "zh").glob("*.yaml")):
        headword = re.search(r"^headword: (.*)$", path.read_text(encoding="utf-8"), re.M)
        for one in HAN.findall(headword[1] if headword else ""):
            found.setdefault(one)
    return list(found)


def page(character: str) -> str:
    return (origins.cached(character) or {}).get("wikitext") or ""


def replaced(character: str) -> tuple[str | None, dict[str, str]]:
    """The traditional form a simplified page names, and which part became which."""
    text = page(character)
    simple = re.search(r"\{\{Han simp\|([^{}]*)\}\}", text)
    swap: dict[str, str] = {}
    form = None
    if simple:
        fields = [field.strip() for field in simple[1].split("|")]
        named = dict(field.split("=", 1) for field in fields if "=" in field)
        form = next((field for field in fields if "=" not in field), None)
        for index in ("", "1", "2", "3"):
            before, after = named.get(f"f{index}", ""), named.get(f"t{index}", "")
            if len(before) == 1 and len(after) == 1:
                swap[before] = after
    if not form:
        see = re.search(r"\{\{zh-see\|([^|}]+)", origins._language(text, "Chinese"))
        form = see[1].strip() if see else None
    return (form if form and len(form) == 1 and form != character else None), swap


def compound(character: str) -> dict[str, str] | None:
    """Part → `s`, `p` or `sp`, from the first compound the Glyph origin names."""
    for _, text in origins.sections(page(character)):
        found = re.search(r"\{\{(?:Han compound|Han comp|zh-compound)\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", text)
        if not found:
            continue
        parts: list[str] = []
        named: dict[str, str] = {}
        for field in re.sub(r"\{\{[^{}]*\}\}|<[^>]*>", "", found[1]).split("|"):
            if re.match(r"^[a-z0-9]+=", field.strip()):
                key, value = field.strip().split("=", 1)
                named[key] = value
            else:
                parts.append(field.strip())
        roles = {}
        for index, part in enumerate(parts, 1):
            role = "".join(one for one in "sp" if one in named.get(f"c{index}", ""))
            if len(part) == 1:
                roles[part] = role
        # A compound of the character itself describes a later form of it (從 beside 从).
        return None if character in roles else roles
    return None


def is_picture(character: str) -> bool:
    """Whether the first thing the Glyph origin calls it is a pictogram (`{{liushu|p}}`), and no compound."""
    for _, text in origins.sections(page(character)):
        found = re.search(r"\{\{(liushu\|(\w+)|Han compound|Han comp\b|zh-compound)", text)
        if found:
            return found[2] == "p"
    return False


def write() -> None:
    from wordfreq.chinese import simplify_chinese

    found = {}
    for character in characters():
        form, swap = replaced(character)
        if is_picture(character) or (form and compound(character) is None and is_picture(form)):
            found[character] = {"picture": True}
            continue
        roles = compound(character) or (compound(form) if form else None)
        if roles is None:
            continue
        entry: dict[str, object] = {"parts": roles}
        if swap:
            entry["became"] = swap
        found[character] = entry
        if form and not is_picture(form) and compound(form):
            found.setdefault(form, {"parts": compound(form)})
    named = sorted({part for entry in found.values() for part in entry.get("parts", {})})
    simplified = {part: plain for part in named if (plain := simplify_chinese(part)) != part}
    lines = ",\n".join(f" {json.dumps(key, ensure_ascii=False)}: {json.dumps(value, ensure_ascii=False)}"
                       for key, value in sorted(found.items()))
    TARGET.write_text(
        '{"source": "English Wiktionary, Glyph origin sections · CC BY-SA 4.0", '
        f'"read": "{datetime.date.today().isoformat()}",\n'
        f'"simplified": {json.dumps(simplified, ensure_ascii=False)},\n"characters": {{\n{lines}\n}}}}\n', encoding="utf-8")
    print(f"{len(found)} characters in {TARGET.relative_to(ROOT)}")


def main() -> None:
    if sys.argv[1:] == ["fetch"]:
        wanted = characters()
        print(f"{len(wanted)} characters")
        print(origins.fetch(wanted), "pages fetched")
        print(origins.fetch([form for one in wanted if (form := replaced(one)[0])]), "traditional pages fetched")
    elif sys.argv[1:] == ["write"]:
        write()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
