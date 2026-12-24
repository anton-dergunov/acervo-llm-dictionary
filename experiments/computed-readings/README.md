# Computed readings: can a word say its own reading?

Arabic, Korean, Thai and Hindi hide something in their spelling that a reading would show. The plan was to have
the model write one and a dictionary check it. Before that, this asked whether a rule can work it out from what
a word already stores: its spelling and its `ipa`.

**Status:** measured 24 Dec 2026, free. It can, so the rules shipped (`web/src/computedReading.ts` and a module per
language), the model is still asked for none, and nothing is stored
([`articles.md`](../../docs/features/articles.md), "Readings").

## Method

- **The words** are the starter vocabularies' of the four languages, about 500 each, with their stored `ipa`.
- **The reference** is Wiktionary, from the kaikki.org dumps the dictionaries are compiled from
  (`wiktionary.json`; Wiktionary contributors, CC BY-SA 4.0). For Arabic only the entries with the same vowels count.
- **The rules** are the shipped ones, run from their source. Nobody here reads Arabic, Korean, Thai or Hindi, so
  agreeing with Wiktionary is all "right" means. The starters' transcriptions were corrected partly against
  Wiktionary, so for Thai and Hindi agreement says that the rule works, not that a model's transcription is right.

## Results (`report.md`, every difference listed)

| | words | same | differs | nothing shown | not in Wiktionary: shown | not in Wiktionary: nothing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Arabic, from the vowelled spelling | 507 | 446 | 4 | 0 | 56 | 1 |
| Korean, from the spelling | 510 | 480 | **0** | 15 | 7 | 8 |
| Thai, from the `ipa` | 514 | 453 | 12 | 18 | 26 | 5 |
| Hindi, from both | 499 | 428 | 17 | 0 | 54 | 0 |

For Korean "same" includes the words said as they are spelled, for which nothing is drawn.

- **Arabic:** three loanwords with another vowel (`banṭalūn`, `banṭalōn`), and one entry broken in the dump.
- **Thai:** the stored `ipa` and Wiktionary differ in a vowel's length or a loanword's last sound. The reading follows
  the `ipa`.
- **Hindi:** nine are a borrowed sound the spelling leaves out (खुश is `khuś`, `xuś` in Wiktionary), and the rest follow
  the stored `ipa` in a nasal or a silent *a*.
- **Korean, nothing shown:** tensing the spelling does not hint at (손가락, 여권), loanwords said tense (버스), 담요 and 식용유.

## Korean over every word (`korean.md`)

The starters could not show how the rule does on rarer compounds, so it was also run over all 33,821 Korean words
Wiktionary gives a pronunciation for.

| | first rule | shipped |
| --- | ---: | ---: |
| Shown, as Wiktionary has it | 7,658 | 7,708 |
| Shown, and Wiktionary differs | 176 (2.2% of those shown) | 106 (1.4%) |
| Nothing shown, said as it is spelled | 24,350 | 24,350 |
| Nothing shown, said otherwise | 1,637 | 1,657 |

- What was cut is what a compound does: ㄹ before ㄷ, ㅅ or ㅈ (설득하다), and second halves that are mostly tensed (빛, 값, 법,
  권). Such a word now has no reading.
- A final before a glide mostly joins it in a word of two syllables (필요 [피료]): 190 of 198. The rest are listed in the
  rule. In a longer word 35 of 229 add a ㄴ, so those have no reading.
- Many of the 106 left are words with two accepted pronunciations.

## Starter words with an incomplete transcription

These have no reading, or one short of a tone, because of their `ipa`; a later starter release can correct them.

- **Thai, a syllable with no tone:** กระจก, กระต่าย, จมูก, จักรยาน, ชนบท, ชนะ, ถนน, น้ำผลไม้, พยาบาล, ภรรยา, มหาวิทยาลัย, มะเขือเทศ, สงบ,
  อร่อย, แสงสว่าง, โทรศัพท์.
- **Thai, malformed or missing:** ทำอาหาร, เมนู, สีฟ้า, หัวมุมถนน; พาสต้า, สีเขียว, สีเหลือง.
- **Arabic:** لَكِنْ is spelled without the mark for its long ā (لٰكِنْ).

## Files

`extract.py` takes the reference from the dumps (`korean.json`, 1.3 MB, is not committed). `measure.ts` runs the rules
and writes `results.json`, `report.md` and `korean.md`.
