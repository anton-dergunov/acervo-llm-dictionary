# Session 5 · The character card for Japanese

**Status:** proposed, not yet agreed.

**Goal.** A tap on a kanji of a Japanese word opens its card, as it does for Chinese ([`articles.md`](../../../features/articles.md),
"The character card"): what it is made of, what the parts mean, and the owner's other words with it.

**Why it is not just switching the card on.** Its table is Chinese: readings are Pinyin, and Japanese-only kanji such as 気 and 広 may
be missing.

- **Parts:** KanjiVG, already pinned for the Write sheet, says which strokes make up each part (`kvg:element`). `fetch.py` does not keep
  this yet.
- **Meanings:** KanjiVG has none. KANJIDIC2 has them in English, with readings; its licence and coverage are still to be checked.
- **Leave out "this part gives the sound"**: that is the Chinese sound, and often says nothing about the Japanese reading.
- **The reading in this word** can be shown only for a kanji that stands alone between kana: 学生 cannot be cut without a dictionary of
  readings.

## Steps

1. Read KanjiVG's parts and the meanings for twenty common kanji, and show the owner. If they do not help, stop here.
2. Build the table beside the Chinese one (`web/src/characters/`), and choose it by the word's language.
3. Open the card from a Japanese headword, which is drawn in furigana runs rather than a column for each character.
