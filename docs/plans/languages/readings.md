# Readings · showing what the spelling hides

**Status:** Mandarin and Cantonese readings are built, and a Japanese word already has its hiragana, shown as a
plain line ([`../../features/articles.md`](../../features/articles.md), "Readings"). Everything below is not
started. It is three sessions, each readable on its own, in the order of what they cost.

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
| Russian, Ukrainian | stress | in the IPA only | 1 |
| Japanese | how a kanji is read | hiragana, as a line under the word | 1 (furigana) |
| Cantonese | tones | Jyutping, as a line | 1 (contours, search) |
| Arabic | short vowels | the headword itself is vowelled | 1 (search), 2 (transliteration) |
| Korean | sound changes | in the IPA, where there is one | 2 |
| Thai | tones | in the IPA, where there is one | 2 |
| Hindi | which *a* is silent | in the IPA | 2 |
| Persian, Hebrew | short vowels | in the IPA | 2, after a dictionary is added |
| Japanese | pitch accent | nowhere | 3 |
| Vietnamese | nothing: the spelling has the tones | | none |

## What holds for all three

- **`Reading.tsx` is the one renderer**, used by the word page, a card, a list row and a dictionary entry.
  `HanziColumns` keeps the heading's text exactly the headword by drawing the syllable as generated
  content from `data-reading`; a selection of the heading is read aloud, so anything new over or in a
  headword keeps to that.
- **When it cannot be sure, it draws the word plainly.** A guess would teach a mistake.
- **A stored headword is never changed** to carry a mark: dictionaries, search, clips and voices match on it.
- **Compose allows a reading only for Chinese and Japanese, in two places**: the `reading` rule in
  `prompts/acervo_compose.md` forbids every other language by name, and `reading_for` in
  `src/acervo/services/capture/vet.py` drops what a model writes anyway. A new reading changes both, the
  table in [`../../features/capture.md`](../../features/capture.md) ("Compose's checks") and the live compose
  tests.
- **Something drawn from stored fields appears on every word at once.** Something compose has to write
  appears only on words made afterwards: there is no backfill, so the starters need a new release.
- **The interface and the prototype change together** (`design/ui-prototype/app.js`, `readingHtml` and the
  `hz` columns). Look at a screenshot, and check any new character against the shipped fonts.

The counts below are over the starter vocabularies (`vocabularies/`, about 500 words a language), against the
Wiktionary dumps the dictionaries are compiled from (`data/dictionaries/src/`, not committed). The starters'
transcriptions were corrected, partly against Wiktionary, so agreement with it says that a method works and
not that a model is right.

## Session 1 · Draw what is already stored

Interface only: no schema change, no prompt change, no model call. Every stored word gains from it.

**Russian and Ukrainian: stress on the headword** (молоко́, as learner dictionaries print it).

- **Take it from the word's own `ipa`.** Count the vowels before `ˈ`, and mark that vowel of the spelling. On 400
  of the 400 Russian words where Wiktionary has a stressed form to compare, this gives the same vowel. It
  works word by word in a phrase, and 506 of the 508 starter words can be drawn; the other two write `ɪ̯`
  between vowels, so skip a vowel letter that carries `◌̯`.
- **It settles homographs**, which a dictionary look-up does not: за́мок and замо́к are one spelling, and the
  transcription is of the meaning saved. Wiktionary attests two stresses for 17 of 417 words.
- **Draw no mark** when the vowel counts differ, when there is no `ˈ`, on a word of one vowel, and on ё, which
  is always stressed.
- **How often it would be wrong:** 9 of about 410 first drafts, by the weaker Flash-Lite models, put the stress on
  the wrong vowel. Compared with the corrected transcription, 8 of those differ enough for compose's dictionary
  check to ask the next model. That check compares phones and ignores stress as such, so a
  transcription wrong only in its stress would pass. Worth a rule in `dictionary_check.py` if it is ever seen.
- The mark is U+0301 over the Cyrillic letter. Literata's Cyrillic file has it. The heading's text has to stay
  unmarked for selection and copying, so the mark cannot simply be put in the string.
- Ukrainian has no starter and no dictionary in the catalogue. The same code should serve it; try it on a
  few words by hand.

**Japanese: furigana**, the hiragana set small over the kanji, with the kana already in the word left bare.

- **One ruby for each run of kanji, not for each kanji.** Match the word's own kana against the reading, and what
  is left between them belongs to the kanji. This splits all 405 starter words with a reading in exactly one
  way. Splitting inside a run (学生 into がく and せい) needs a dictionary of kanji readings and cannot be done
  for words like 今日, so do not start with it.
- Compare katakana in the headword as hiragana. More than one possible split means the line, as today.

**Cantonese: tone contours and search.**

- **Contours over the characters**, as Mandarin has. The six tones are 55, 35, 33, 21, 13 and 22. No colours: six
  are too many to remember, and three of the tones are level, so the height of the line is what tells them
  apart. The `.tone-1` to `.tone-5` classes in `styles.css` are Mandarin's, colour and contour in one, so
  Cantonese needs its own. Jyutping has one syllable for each character, so pairing is simpler than
  `alignHanzi`.
- **Search without tone numbers**: `hok saang` and `hoksaang` do not find 學生 today, and `hok6 saang1` does.
  `searchableReading` in `selectors.ts` returns any reading but a Mandarin one as it is written.

**Arabic: find a word by its ordinary spelling.** A defect found while checking this plan. Arabic headwords are
stored vowelled (`سَمَاء`), and `searchHaystack` in `selectors.ts` compares them as written, so typing `سماء` in the
list finds nothing. `unvowelled` in `dictionary.ts` already has the rule, and the dictionary search uses it. Apply
it to both sides here, and do the same for Hebrew's points. While there, a Russian word should be found when
it is typed with its stress mark.

**Done when** each is drawn on the word page, and wherever else it helps, on a phone and at 834×1112, and the
prototype and `articles.md` say the same.

## Session 2 · Readings a dictionary can check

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

## Session 3 · Japanese pitch accent

Tokyo Japanese has a pitch accent, not tones: each word either falls after one mora or does not fall
(*heiban*). The notation is a line over the high morae with a step down at the fall, as the NHK accent
dictionary and OJAD draw it. It goes over the furigana, so it comes after session 1.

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
