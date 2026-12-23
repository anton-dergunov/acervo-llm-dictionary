# Cantonese: show how a word is said

**Status:** not started. Worth doing when somebody learns Cantonese, not before.

**What is wrong today.** Cantonese can be chosen in Settings ▸ Vocabularies (its tag is `yue`), but a
word saved there has no reading. A Chinese character does not show how it is said, so the learner sees
`食飯` and never `sik6 faan6`:

- The compose prompt describes a reading only for Mandarin (Pinyin) and Japanese (kana).
- If the model writes a Cantonese reading anyway, `reading_for` in `vet.py` throws it away.
- The IPA is the model's guess. Nothing checks it, and no dictionary is shown to the model for Chinese.

**What we want.** Every Cantonese word has its reading in Jyutping, the standard romanisation, with a
number for each syllable's tone: `學生` → `hok6 saang1`. The reading is checked against a dictionary, and
the IPA is worked out from it. This is how Mandarin already works with Pinyin.

## Steps

1. **Ask for it.** Add Jyutping to the `reading` rule in `prompts/acervo_compose.md`, with an example. Run
   the live compose tests afterwards.
2. **Keep it.** `reading_for` keeps a `yue` reading when every syllable is valid Jyutping (letters, then a
   tone from 1 to 6), and drops anything else.
3. **Get a dictionary that covers common words.** The CC-Canto we install holds words particular to
   Cantonese (`食飯`) and not the ones it shares with Mandarin (`學生`). Its authors publish those readings as
   a second file, `cccedict-canto-readings-150923.zip` on
   [cantonese.org](https://cantonese.org/download.html). Add it to `dictionaries/catalogue.json`; check first
   that the CC-CEDICT converter reads it as it is.
4. **Check the reading.** Compare the model's Jyutping with the dictionary's, syllable by syllable, and ask
   the next model when they differ, as for Pinyin. Count the false alarms on about 100 common words before
   turning it on.
5. **Work out the IPA.** A table from Jyutping to IPA, like `mandarin_ipa.py`, in place of the model's guess.
6. **Draw it.** `Reading.tsx` sets the tone numbers small and raised. Colours and tone contours can come later.

**Done when** a new Cantonese word shows a Jyutping reading that the dictionary agrees with, and the IPA that
follows from it.

**Not needed:** the Cantonese IPA in Wiktionary's Chinese entries. It sits unlabelled among a dozen other
Chinese varieties, and step 5 makes it unnecessary.
