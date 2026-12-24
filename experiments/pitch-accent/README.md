# Pitch accent: can a pinned list be trusted?

Japanese words fall in pitch after one mora or not at all, and a learner cannot see it. Kanjium's `accents.txt` has the
accent of 124,137 words, but does not say where they come from. This checks it against a second source, and checks
each rule the lookup uses for a word the list does not have under its own spelling.

**Status:** measured 24 Dec 2026, free. The accents shipped (`src/acervo/services/accents.py`;
[`articles.md`](../../docs/features/articles.md), "Japanese").

## Method

- **The reference** is Wiktionary, from the kaikki.org dump: it files each word under a type of Tokyo accent, *heiban* (no
  fall), *atamadaka* (after the first mora), *odaka* (after the last) or *nakadaka* (in between). It does not give the
  mora of a *nakadaka*, so for those only the type is checked.
- **The accents** are the shipped lookup's, for every word Wiktionary has a type for and for the 517 starter words.

## Results (`report.md`)

| Rule | same | differs | nothing shown |
| --- | ---: | ---: | ---: |
| The word is listed with its reading | 25,220 | 209 (0.8%) | 11 |
| A hiragana word, where the words said that way agree | 1,987 | 30 (1.5%) | 19,293 |
| The Japanese starter | 371 | 2 (来る, 頭) | 33 |

A further 111 starter words have no accent in Wiktionary.

- **Many of the 209 have more than one accepted accent**, and are single kanji.
- **Katakana was left out of the second rule**: 7% were wrong, because a borrowed word sounds like an unrelated native one
  (イラン and 要らん).
- **The 33 with nothing shown** are phrases, words whose homophones disagree (いる, いちご), and animals written in katakana.

## Files

`measure.py` writes `starter.json`, a row for each starter word, and `report.md`. The accents and the dump are not
committed; its docstring says how to fetch them.
