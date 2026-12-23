# Cantonese readings: does the dictionary's Jyutping judge a model's fairly?

Compose asks for a Cantonese word's reading in Jyutping, and an installed dictionary (`cc-canto` and
`cc-canto-readings`) can doubt it. A dictionary can be wrong about a right answer, so before the check was
turned on this counted how often, on common words.

**Status:** measured 23 Dec 2026, free (the free Gemini key). The owner chose to check words of two
characters or more, and to ask the next model when a reading is not Jyutping; both are built
([`capture.md`](../../docs/features/capture.md), "Compose's checks").

## Method

- **The words** are 104 common ones in traditional characters (`words.txt`), listed before any model or
  dictionary was asked: 83 of two characters or more and 21 single characters.
- **The model** is `gemini-3.5-flash-lite`, one call a word, sent what compose sends (`compose_parts`).
- **The comparison** is the shipped one, through the shipped lookup (`jyutping_verdict`).
- **Who is right** where the two differ is Wiktionary's Guangzhou Jyutping (`wiktionary.json`, taken from
  the kaikki.org dump): the model's reading is there (a false alarm), the dictionary's is (a catch), or
  neither is. Nobody here reads Cantonese, so two published sources agreeing is all "right" means.

## Results (`prompt-2/`, the shipped prompt)

| | words | agree | false alarm | catch | undecided | not Jyutping | not held |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One character | 21 | 14 | **6** | 0 | 0 | 0 | 1 |
| Two or more | 83 | 76 | **1** | 3 | 1 | 2 | 0 |

- **A character by itself has several right readings and the file mostly lists one**: 靚 is said `leng3` and
  listed as `zing6`; 行, 平, 聽, 近 and 魚 the same. That is where the check does harm and caught nothing.
- **In longer words** the false alarm is 爸爸 (`baa4 baa1`, listed `baa1 baa1`): 1 in 83, 1.2%. The catches are
  超級市場, 咖啡 and 問題, each one syllable or tone off. 姐姐 is undecided: the model, the dictionary and
  Wiktionary give three readings.
- **It misses what the dictionary has wrong too**: 女人 and 阿姨 pass, and Wiktionary reads them otherwise.
  On 34,757 words both hold, the two sources agree on 97.6%.

## The prompt came first

| Run | Prompt | Words | Not Jyutping as written |
| --- | --- | ---: | --- |
| `prompt-1/` | the first wording, which explained changed tones | 101 | 9: six with a second digit after the tone (`gwo22`, `daan22-3`), one Pinyin, one missing, one misspelt |
| `trial-a/` | "exactly ONE digit", and not two | 14 | 3, all a second digit |
| `trial-b/` | three examples and one plain sentence (shipped) | 14 | 1, a second digit |
| `trial-31/` | the same wording as `trial-a`, on `gemini-3.1-flash-lite` | 14 | 0 |
| `prompt-2/` | the shipped wording | 104 | 3: one second digit, two with tone marks (`mā ma`) |

The 14 words of the trials are the ones `prompt-1` broke, with a few it did not. The second digit is a habit
of 3.5 Flash-Lite in a word's last syllable. Where there were exactly two digits the first was the right
tone, 10 times of 10, so compose's check keeps it and counts the reading as fixed.

## Files

`measure.py ask RUN` and `measure.py score RUN`. Each run holds the raw `replies.jsonl`; the two full runs
also have `results.json` (a row per word) and `report.md` (every disagreement).
