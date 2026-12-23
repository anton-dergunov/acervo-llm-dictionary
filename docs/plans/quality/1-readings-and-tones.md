# Session 1 · Two missing checks: Japanese readings and Vietnamese tones

**Goal.** An article with a missing Japanese reading or a wrong Vietnamese tone is caught, and another model is asked.

**Why.** When a model writes an article, Acervo checks it, and if a check fails it asks the next model in the
owner's order. Two mistakes still pass:

- A Japanese word written in kanji needs its reading in hiragana, or a learner cannot say it. If the model leaves it
  out, nothing notices.
- Vietnamese spelling says exactly which tone each syllable has. The transcription sometimes has another tone, or none, and
  nothing compares the two.

## Steps

1. **Japanese.** A headword with kanji and no hiragana reading is demoted softly: the next model is asked, and the
   answer is kept if no model does better. Cantonese already works this way.
2. **Vietnamese.** Compare the tones in the transcription with the tones in the spelling, and demote softly when they
   differ or are missing.
3. **Prompt.** Add to the `ipa` rule: in Vietnamese and Thai, each syllable ends in its tone's Chao letters (`˧˥`), the
   mid tone included. Today models mix two notations.
4. **Measure** both checks on the starters' first drafts and on the corrected ones: how many mistakes caught, how many
   right answers doubted. Then write 40 Vietnamese and 40 Thai words with the new prompt line and look at the notation.
5. **See it in the log**: cause each demotion once and find its sentence with `admin log`.
6. Add both rows to the table in [`../../features/capture.md`](../../features/capture.md), "Compose's checks".

**Done when** both checks ship with their false alarms stated, and both failures show in `admin log`.

**Cost.** The checks are free to measure. The 80 words run on the free Gemini key.

## Details

- **Where:** `src/acervo/services/capture/vet.py`. The Cantonese demotion to copy is near the end of `check`
  (`raise Demoted(…, by="reading", incomplete=True)`). `incomplete` makes an answer that has a reading win over one that
  has none. `reading_for` already drops a Japanese reading that is not kana, so romaji ends up as "no reading" too.
- **Tones:** `experiments/starter-wiktionary/tones.py` has the logic: `vi_spelled` (tones from spelling), `vi_tone` and
  `syllables` (tones from a transcription). Shipped code may not import an experiment, so move what is needed into the package.
- **Japanese, measured:** 187 of 402 kanji headwords had no reading in the first drafts, all from 3.1 Flash-Lite. After correction, none.
- **Vietnamese, measured on the 511 starter words:**

  | | match | differ | no tone it can read | no transcription | syllables do not line up |
  | --- | ---: | ---: | ---: | ---: | ---: |
  | first drafts | 182 | 55 | 160 | 106 | 8 |
  | corrected | 501 | 4 | 1 | 0 | 5 |

  So on corrected articles the check doubts 4 of 505 it can compare. "No tone it can read" includes drafts that write tones as accents
  over the vowel (47 of them), which `vi_tone` does not read.
- **Trap: do not add the same check for Thai.** 52 corrected Thai words have no tone mark, and those looked at (เจอ, งาน, ครู) are right:
  they have the mid tone, which one notation leaves unmarked. Thai spelling does not state the tone simply, so there is nothing
  exact to compare with.
- **Not needed any more:** a check on one-word headwords filed as `expression`. The prompt now has the parts of speech
  they lacked (pronoun, preposition, conjunction, particle).
- The prompt change needs `RUN_LIVE_COMPOSE_TESTS=true` afterwards.
