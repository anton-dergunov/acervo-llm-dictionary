# The parts of a character: which has the meaning, and which the sound?

The character card says which part of a character carries its meaning and which its sound. Make Me a Hanzi says so for most
characters, but some of what it says is a folk story. This compares it with the "Glyph origin" of English Wiktionary, and
makes the table of roles the card uses.

**Status:** measured 25 Dec 2026, free. The roles are shipped (`web/src/characters/`;
[`articles.md`](../../docs/features/articles.md), "The character card").

## Method

- **`roles.py`** reads the role of each part from the template the Glyph origin is written with, for the commonest 3,000
  characters, the Chinese starter's, and the traditional form of each. It writes `web/src/characters/roles.json`: 3,688
  characters. Wiktionary's text (CC BY-SA) stays in the ignored cache that `character-pictures/` keeps.
- **`web/src/characters/build_parts.py`** joins them to Make Me a Hanzi's parts; its docstring has the rule.
- **`check.py`** prints a character's final roles beside its origin, for reading.

## Results

- **First reading, 100 characters of the starter**, beginning with the 51 where the two sources disagreed. It changed the rule in
  three ways:
  - a part that simplification put in the sound's place counts only when it rhymes with the character: 中 in 钟, but not 力 in 边, 云 in 动 or
    丿 in 币;
  - a character that Wiktionary calls a picture is not cut up either: 象, 带, 同, 包;
  - 居 is 尸 with 古, where Make Me a Hanzi has 户.
- **Second reading, 100 common characters outside the starter that have a role, with the final rule: 96 right.** The four wrong are 意
  (its top is not really 音), 产 (厂), 绝 (色) and 继 (米). Wiktionary names no parts in a template for any of them, so Make Me a Hanzi's
  claim stood.

| | Characters | Meaning and sound | One of the two |
| --- | ---: | ---: | ---: |
| The starter | 571 | 273 | 77 |
| The commonest | 3,006 | 1,844 | 345 |

Make Me a Hanzi alone would name both for 306 and 1,974 of them: more, and less often right.

Both readings were done by a model (Claude), not by the owner. `check.py` prints the same two lists again.
