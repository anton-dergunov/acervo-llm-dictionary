"""Which kanji are Japanese simplified forms, and which Wiktionary calls pictures or compounds.

A shinjitai's parts are often shapes rather than meanings (売's top was 出 in 賣), so the character card
shows it whole, with the form it was simplified from. English Wiktionary names that pair in a template on
the kanji's page: `{{ja-kanji forms|売|賣}}`, the new form first. Where its Glyph origin gives the new
form a compound of its own in its Japanese section (臓 = 肉 + 蔵), the parts are real and the kanji is still cut.

    .venv/bin/python experiments/kanji-parts/forms.py fetch    # the pages, once; safe to rerun
    .venv/bin/python experiments/kanji-parts/forms.py write    # web/src/characters/kanjiForms.json

The kanji are KANJIDIC2's Jōyō and Jinmeiyō ones (grades 1–10) and the Japanese starter's. The pages
are cached with the character pictures' (ignored: Wiktionary's text is CC BY-SA and is only read here).
What is committed is the facts: the old form, a picture, a compound's parts.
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
sys.path.insert(0, str(HERE))

import look  # noqa: E402
import origins  # noqa: E402

origins.AGENT = "glyph-origin-reader/1.0 (reads Glyph origin sections)"
TARGET = ROOT / "web" / "src" / "characters" / "kanjiForms.json"
TAUGHT = 10


def kanji() -> list[str]:
    dictionary, _ = look.kanjidic()
    found = dict.fromkeys(one for one, entry in dictionary.items() if entry["grade"] and int(entry["grade"]) <= TAUGHT)
    for one in look.starter():
        found.setdefault(one)
    return list(found)


def page(character: str) -> str:
    return (origins.cached(character) or {}).get("wikitext") or ""


def old_form(character: str) -> str | None:
    """The kyūjitai a shinjitai was simplified from, as `{{ja-kanji forms|new|old}}` names it."""
    for found in re.finditer(r"\{\{ja-kanji forms\|([^{}]*)\}\}", page(character)):
        fields = [field.strip() for field in found[1].split("|") if "=" not in field]
        if len(fields) >= 2 and fields[0] == character and len(fields[1]) == 1 and fields[1] != character:
            return fields[1]
    return None


def compound(character: str) -> list[str] | None:
    """The parts of the first compound the Japanese Glyph origin gives this very form. A Chinese section on
    a shinjitai's page is about the same shape as a Chinese character, which may have another history
    (in Japan 鉄's 失 replaced 戴; the Chinese 鉄 is 金 with 失 for the sound)."""
    for _, text in japanese_sections(character):
        found = re.search(r"\{\{(?:Han compound|Han comp)\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", text)
        if not found:
            continue
        parts = [field.strip() for field in re.sub(r"\{\{[^{}]*\}\}|<[^>]*>", "", found[1]).split("|")
                 if field.strip() and not re.match(r"^[a-z0-9]+=", field.strip())]
        return None if character in parts else [one for one in parts if len(one) == 1] or None
    return None


def japanese_sections(character: str) -> list[tuple[str, str]]:
    block = origins._language(page(character), "Japanese")
    found = []
    for match in re.finditer(r"^(=+)\s*Glyph origin[^=]*\1\s*$", block, re.M):
        rest = block[match.end():]
        end = re.search(r"^=+[^=].*=+\s*$", rest, re.M)
        found.append(("Japanese", rest[: end.start()] if end else rest))
    return found


def is_picture(character: str) -> bool:
    for _, text in origins.sections(page(character)) + japanese_sections(character):
        found = re.search(r"\{\{(liushu\|(\w+)|Han compound|Han comp\b)", text)
        if found:
            return found[2] == "p"
    return False


def write() -> None:
    found: dict[str, dict] = {}
    for character in kanji():
        entry: dict[str, object] = {}
        if old := old_form(character):
            entry["old"] = old
            if parts := compound(character):
                entry["parts"] = parts
        elif is_picture(character):
            entry["picture"] = True
        if entry:
            found[character] = entry
    lines = ",\n".join(f" {json.dumps(key, ensure_ascii=False)}: {json.dumps(value, ensure_ascii=False)}"
                       for key, value in found.items())
    TARGET.write_text(
        '{"source": "English Wiktionary · CC BY-SA 4.0", '
        f'"read": "{datetime.date.today().isoformat()}",\n"characters": {{\n{lines}\n}}}}\n', encoding="utf-8")
    old = sum("old" in entry for entry in found.values())
    print(f"{len(found)} kanji in {TARGET.relative_to(ROOT)}: {old} simplified "
          f"({sum('parts' in entry for entry in found.values())} with parts of their own), "
          f"{sum('picture' in entry for entry in found.values())} pictures")


def main() -> None:
    if sys.argv[1:] == ["fetch"]:
        wanted = kanji()
        print(f"{len(wanted)} kanji")
        print(origins.fetch(wanted), "pages fetched")
    elif sys.argv[1:] == ["write"]:
        write()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
