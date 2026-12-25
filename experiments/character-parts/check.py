"""The table's roles beside what Wiktionary's origin says in words, for reading.

    .venv/bin/python experiments/character-parts/check.py          # 100 characters of the starter's
    .venv/bin/python experiments/character-parts/check.py fresh    # 100 common ones outside the starter
    .venv/bin/python experiments/character-parts/check.py count    # how many characters have roles

First every starter character where the two sources disagree, then others at random (a fixed seed).
"""

from __future__ import annotations

import json
import random
import sys

import roles

sys.path.insert(0, str(roles.TARGET.parent))
import build_parts  # noqa: E402

ROWS = {row["character"]: row for row in map(json.loads, (
    roles.HERE.parent / "character-pictures" / "out" / "cache" / "dictionary.txt").read_text(encoding="utf-8").splitlines())}
TABLE = json.loads(build_parts.TARGET.read_text(encoding="utf-8"))["characters"]
KNOWN = json.loads(build_parts.ROLES.read_text(encoding="utf-8"))["characters"]
STARTER = list(dict.fromkeys(one for path in sorted((roles.ROOT / "vocabularies" / "zh-CN" / "zh").glob("*.yaml"))
                             for one in roles.HAN.findall(path.read_text(encoding="utf-8").split("headword: ", 1)[1].split("\n", 1)[0])))


def shown(character: str) -> str:
    _, _, letters, given, _ = TABLE[character]
    return " ".join(f"{letter}{ {'s': '=meaning', 'p': '=sound', 'b': '=both', '.': ''}[role]}" for letter, role in zip(letters, given))


def before(character: str) -> dict[str, str]:
    return build_parts.claims(ROWS[character], list(TABLE[character][2]))


def differs(character: str) -> bool:
    _, _, letters, given, _ = TABLE[character]
    claimed = before(character)
    return bool(claimed) and any(claimed.get(letter, ".") != role for letter, role in zip(letters, given))


def origin(character: str) -> str:
    form, _ = roles.replaced(character)
    said = " | ".join(text for one in (character, form) if one for _, text in roles.origins.sections(roles.page(one)))
    return " ".join(said.replace("{{Han etym}}", "").split())[:230]


def main() -> None:
    if sys.argv[1:] == ["count"]:
        for name, group in (("starter", STARTER), ("common", roles.characters())):
            given = [set(TABLE[one][3]) for one in group if one in TABLE]
            claimed = [set("".join(before(one).values())) for one in group if one in TABLE]
            whole = lambda sets: sum(bool(one & {"b"}) or {"s", "p"} <= one for one in sets)  # noqa: E731
            print(f"{name}: {len(given)} characters · meaning and sound: {whole(given)} (Make Me a Hanzi alone {whole(claimed)}) · "
                  f"one of them: {sum(bool(one - {'.'}) for one in given) - whole(given)} · in Wiktionary's roles: {sum(one in KNOWN for one in group)}")
        return
    conflicts = [one for one in STARTER if differs(one)]
    others = [one for one in STARTER if one not in conflicts and TABLE[one][2]]
    if sys.argv[1:] == ["fresh"]:
        rest = [one for one in roles.characters()[:1500] if one not in STARTER and set(TABLE.get(one, "    ")[3]) & set("spb")]
        for one in random.Random(5).sample(rest, 100):
            print(one, shown(one), "  ‖", origin(one)[:150])
        return
    print(f"{len(conflicts)} differ from Make Me a Hanzi")
    for one in (conflicts + random.Random(3).sample(others, max(0, 100 - len(conflicts))))[:100]:
        print(f"{'!' if one in conflicts else ' '} {one} {shown(one)}   ‖ {origin(one)}")


if __name__ == "__main__":
    main()
