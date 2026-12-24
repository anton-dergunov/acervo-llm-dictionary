# Readings · showing what the spelling hides

**Status:** what the stored fields already hold is drawn: Mandarin and Cantonese tones, Japanese furigana, and
Russian and Ukrainian stress ([`../../features/articles.md`](../../features/articles.md), "Readings"). Everything
below is not started. It is two sessions, each readable on its own, in the order of what they cost.

A learner needs to see what a language's ordinary spelling leaves out: the tones, the pitch accent, the
stress, or the vowels.

**What the IPA guide already does, and does not.** Tapping a transcription explains every sound in it, in
any language, with tones drawn as pitch lines and stress in a row of its own
([`../../features/ipa-guide.md`](../../features/ipa-guide.md)). So where a word has a good `ipa`, nothing here
is hidden from somebody who opens the guide. What is missing is the same fact **on the word itself**, in
the notation the language's own dictionaries and courses use, seen without a tap and without reading IPA.
Spanish, Italian, Portuguese, French, German and English need nothing more than their IPA.

| Language | Hidden | Shown today | Session |
| --- | --- | --- | --- |
| Arabic | short vowels | the headword itself is vowelled | 1 (transliteration) |
| Korean | sound changes | in the IPA, where there is one | 1 |
| Thai | tones | in the IPA, where there is one | 1 |
| Hindi | which *a* is silent | in the IPA | 1 |
| Persian, Hebrew | short vowels | in the IPA | 1, after a dictionary is added |
| Japanese | pitch accent | nowhere | 2 |
| Vietnamese | nothing: the spelling has the tones | | none |

## What holds for both

- **`Reading.tsx` is the one renderer**, used by the word page, a card, a list row and a dictionary entry.
  Anything new on a headword keeps to the three rules `articles.md` opens "Readings" with: generated content,
  plain when unsure, and only on the word page if it needs height.
- **Compose allows a reading only for Chinese and Japanese, in two places**: the `reading` rule in
  `prompts/acervo_compose.md` forbids every other language by name, and `reading_for` in
  `src/acervo/services/capture/vet.py` drops what a model writes anyway. A new reading changes both, the
  table in [`../../features/capture.md`](../../features/capture.md) ("Compose's checks") and the live compose
  tests.
- **Something drawn from stored fields appears on every word at once.** Something compose has to write
  appears only on words made afterwards: there is no backfill, so the starters need a new release.
- **The interface and the prototype change together** (`design/ui-prototype/app.js`, `readingHtml` and
  `readHeadword`). Look at a screenshot, and check any new character against the shipped fonts.

The counts below are over the starter vocabularies (`vocabularies/`, about 500 words a language), against the
Wiktionary dumps the dictionaries are compiled from (`data/dictionaries/src/`, not committed). The starters'
transcriptions were corrected, partly against Wiktionary, so agreement with it says that a method works and
not that a model is right.

## Session 1 · Readings a dictionary can check

Korean, Thai, Hindi and Arabic. One session because it is one mechanism: Wiktionary holds the reading, and our
converter throws it away.

| Language | The reading | Where the dump has it | Starter words covered |
| --- | --- | --- | --- |
| Korean | the standard pronunciation in Hangul: 국물 [궁물], 같이 [가치] | `sounds[].hangeul` | 495 of 510 |
| Thai | Paiboon, which marks tones: ขอบคุณ *kɔ̀ɔp-kun* | `sounds[].roman` with `raw_tags: ["Paiboon"]`, and the `romanization` form | 483 of 514 |
| Hindi | IAST-style: कमरा *kamrā* | the form tagged `romanization` | 444 of 498 |
| Arabic | transliteration: كِتَاب *kitāb* | the form tagged `romanization` | 485 of 507 |

1. **Keep it in the converter.** `_wiktextract_entry` in `src/acervo/dictionaries/converters.py` fills no
   `reading`. Fill it, per language. Dictionary entries then show it too, through `ReadingText`. The owner has to
   rebuild and install those dictionaries on the server.
2. **Ask for it, keep it, check it**, as was done for Jyutping: the prompt rule, a shape in `reading_for`, a
   comparison in `dictionary_check.py`, and a count of false alarms on about 100 words before it is switched on.
   `experiments/cantonese-readings/` is the pattern to copy.
3. **Draw it.** A line is enough for all four; `Reading.tsx` shows any reading it does not know that way already.

Decide first: **whether the model should write it at all.** Where a dictionary has the word, its reading could
be stored as it is, and the model asked only for the rest. Models wrote half a dozen romanisations before the
prompt stopped them, some with tone marks the language does not have (`experiments/compose-audit/`).

What each language needs besides:

- **Korean.** Show it only when it differs from the spelling: 125 of the 495, with vowel length left out. The
  dump writes length as `(ː)`, which has to be removed, and gives several pronunciations for 72 words. It is worth
  more here than elsewhere, since 203 of the 510 starter words have no `ipa` and so nothing for the IPA guide
  to open.
- **Thai.** The government's romanisation (RTGS) marks no tones and is no use. The starters' transcriptions mix
  tone letters (158) and accents (308); compose now asks for tone letters on every syllable. Contours over
  syllables can come later: Thai puts no spaces between them, so they need the dump's phonemic respelling
  (`ขอบ-คุน`) or a segmenter ([`cjk.md`](cjk.md)).
- **Arabic.** One unvowelled spelling is several words (كتاب is *kitāb* and *kuttāb*), so choose the entry whose
  `canonical` form matches the vowelled headword: 453 of 507 have one. The word is already vowelled, so the
  transliteration helps only somebody who does not read the script yet.
- **Hindi.** The least gained: the script is regular but for the silent *a*, and the IPA shows it.
- **Persian and Hebrew.** The dump has both, with several varieties in one entry (Persian *kitāb / ketâb*).
  Neither has a row in `dictionaries/catalogue.json` or a starter, so each starts with those. The headword would be
  unvowelled there and the reading would carry the vowels. Check the right-to-left layout of the masthead and the
  list.

## Session 2 · Japanese pitch accent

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

## Not planned

- **Vietnamese.** The spelling already has the six tones. Colouring syllables would be cheap and teach little.
- **The dictionary's Jyutping shown to the model** before it writes one. Its readings are checked afterwards
  already. Come back only if Cantonese readings turn out wrong in use, and measure first how often the model
  copies the dictionary's own mistakes (阿姨, 姐姐).
