# Readings · showing what the spelling hides

**Status:** Mandarin and Cantonese tones, Japanese furigana, Russian and Ukrainian stress, and the readings of Arabic,
Korean, Thai and Hindi are drawn ([`../../features/articles.md`](../../features/articles.md), "Readings"). Japanese pitch
accent is one session, not started. Persian and Hebrew each wait for a dictionary and a starter.

A learner needs to see what a language's ordinary spelling leaves out, **on the word itself**, in the notation the
language's own dictionaries and courses use. The IPA guide explains every sound of a transcription
([`../../features/ipa-guide.md`](../../features/ipa-guide.md)), but only after a tap and in IPA.

| Language | Hidden | Shown today |
| --- | --- | --- |
| Japanese | pitch accent | nowhere |
| Persian, Hebrew | short vowels | in the IPA |

What holds for both:

- **`Reading.tsx` is the one renderer**, used by the word page, a card, a list row and a dictionary entry.
  Anything new on a headword keeps to the three rules `articles.md` opens "Readings" with: generated content,
  plain when unsure, and only on the word page if it needs height.
- **Work it out from what the word stores before storing anything new** (`web/src/computedReading.ts`). It then appears on
  every word at once, and `experiments/computed-readings/` is the pattern for measuring it. A stored field reaches only
  words made afterwards, since there is no backfill; the starters can be updated and released again whenever that helps.
- **The interface and the prototype change together** (`design/ui-prototype/app.js`, `readingHtml` and
  `readHeadword`). Look at a screenshot, and check any new character against the shipped fonts.

The counts below are over the Japanese starter vocabulary (517 words).

## Japanese pitch accent

Tokyo Japanese has a pitch accent, not tones: each word either falls after one mora or does not fall
(*heiban*). The notation is a line over the high morae with a step down at the fall, as the NHK accent
dictionary and OJAD draw it. It goes over the furigana the word page already has.

- **A model cannot be trusted with it**, so it is looked up and never asked for.
- **Source: Kanjium's `accents.txt`**, 124,137 words as `word, kana, accent number`, CC BY-SA 4.0 by its README, which
  also asks for a credit in the app. It has one accent for 419 of the 517 starter words, several for 31, and
  none for 67. Where its accents come from is not stated, so check them against a second source: Wiktionary files
  each word under a category (`Japanese terms with Heiban pitch accent (Tōkyō)`), which covers 441 of the 517. The
  category gives the type and, for *nakadaka*, not the mora.
- **It needs a new field on the word**, the accent number: 0 is heiban, *n* is a fall after mora *n*. That is a
  schema change, with everything a schema change brings here: `LOCAL_SCHEMA_VERSION`, a throwaway converter and
  `./deploy.sh --transition`.
- **Decide first whether to store it at all.** Looked up by word and reading from an installed dictionary it would
  need no field and no transition, and would work for words already saved. The cost is that it shows only where
  the dictionary is installed. A stored number can be corrected by hand.

## Persian and Hebrew

The headword is written without its short vowels, so unlike Arabic nothing can be worked out from it, and the reading
would carry them. Wiktionary has both, with several varieties in one entry (Persian *kitāb / ketâb*).

- **Each starts with a row in `dictionaries/catalogue.json` and a starter**, since neither has one. The converter then
  keeps the reading in `_reading_of` (`src/acervo/dictionaries/converters.py`), as it does for Arabic.
- **Decide first where a word's own reading comes from.** Its `ipa` has the vowels, so rewriting that, as Thai does, is the
  first thing to measure.
- Check the right-to-left layout of the masthead and the list.

## Not planned

- **Vietnamese.** The spelling already has the six tones. Colouring syllables would be cheap and teach little.
- **The dictionary's Jyutping shown to the model** before it writes one. Its readings are checked afterwards
  already. Come back only if Cantonese readings turn out wrong in use, and measure first how often the model
  copies the dictionary's own mistakes (阿姨, 姐姐).
