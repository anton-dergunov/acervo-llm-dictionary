# Does the raw Wiktionary file lose anything against the old per-language ones?

**Measured 27 December 2026, free. No.** kaikki.org is removing the file it had for each language of the English
Wiktionary, and the raw file, one for all languages, takes its place. Both were compiled with the shipped converter, from
the same extraction (30 October 2026), so nothing here is an edit made to Wiktionary in between.

Of 5,588,317 articles in 21 languages, **99.7% are identical**. With synonyms and antonyms set aside, every article is: headwords,
parts of speech, transcriptions, readings, genders, forms, definitions, examples and etymologies are all the same.

| Language | Headwords | Articles that differ | only in a synonym's label or place in the list | in which synonyms, or under which meaning |
|---|---:|---:|---:|---:|
| Arabic | 26,920 | 47 (0.15%) | 27 | 20 |
| Chinese | 177,356 | 4,951 (2.63%) | 3,688 | 1,263 |
| Dutch | 138,939 | 532 (0.37%) | 416 | 116 |
| English | 1,395,301 | 8,157 (0.55%) | 3,507 | 4,650 |
| French | 391,262 | 132 (0.03%) | 61 | 71 |
| German | 353,019 | 407 (0.11%) | 184 | 223 |
| Greek | 81,925 | 793 (0.93%) | 559 | 234 |
| Hebrew | 14,395 | 198 (1.18%) | 161 | 37 |
| Hindi | 36,098 | 74 (0.19%) | 58 | 16 |
| Indonesian | 35,321 | 90 (0.23%) | 54 | 36 |
| Italian | 589,622 | 119 (0.02%) | 54 | 65 |
| Japanese | 124,131 | 827 (0.59%) | 624 | 203 |
| Korean | 51,716 | 79 (0.15%) | 50 | 29 |
| Persian | 17,636 | 15 (0.08%) | 7 | 8 |
| Polish | 176,732 | 2 (0.00%) | 1 | 1 |
| Portuguese | 425,832 | 176 (0.04%) | 48 | 128 |
| Russian | 428,203 | 78 (0.02%) | 29 | 49 |
| Spanish | 775,381 | 16 (0.00%) | 3 | 13 |
| Thai | 17,676 | 198 (0.97%) | 163 | 35 |
| Turkish | 42,412 | 78 (0.17%) | 55 | 23 |
| Vietnamese | 40,288 | 435 (0.96%) | 392 | 43 |

## Synonyms

The raw file lists some synonyms on the word, with a short label or none. The old files had put each of these under a
meaning.

- **With a label**, it is filed under the one meaning whose text has the label word for word. Dutch *vel* gives `huid` the
  label "skin", and one of its meanings is "a skin, a hide". The label then goes, since it only repeats the meaning.
- **With no label, or one that fits several meanings or none**, it stays on the word, with its label. The old files guessed, often
  wrongly: French *de rien* was under "go ahead, please" and not under "you're welcome".
- At most eight are kept on the word, as on a meaning. So a word whose synonyms were spread over its meanings by guessing now
  can show fewer.

Splitting a label at its commas ("sassy, spirited") would file 1,611 more in Chinese, English, German and Dutch, beside the
285,881 that this rule files there. It was left out as not worth a second rule.

## Running it

`compare.py` says how. It needs the raw file where the compiler keeps it, `data/dictionaries/src/kaikki-enwiktionary.jsonl.gz`, and the
old files in `data/dictionaries/src/postprocessed-2026-10/`, gzipped. Neither is committed. The old ones were deleted after the
comparison, and it can be run again only while kaikki.org still has files of the raw one's date. `results/` has the counts for each language, with a few examples of every difference.
