# Japanese readings and Vietnamese tones: what the two checks catch, and what the Chao line does

Compose's check passed two mistakes: a Japanese kanji word with no hiragana reading, and a Vietnamese
transcription whose tones disagree with the spelling or carry none. This measures both checks on the
starters before they were turned on. It also measures one prompt line asking Vietnamese and Thai for Chao
tone letters on every syllable.

**Status:** measured 23 Dec 2026, free (the starters offline, 80 words on the free Gemini key). Both checks are
built ([`capture.md`](../../docs/features/capture.md), "Compose's checks").

## Method

- **The starters**: every compose file of `ja-JP` (517) and `vi-VN` (511) in `data/starter/<id>/compose/`.
  Three versions of each are classed: the raw reply, the first draft built from it, and the corrected
  article. The reading is classed by the shipped `vet.reading_for`, the tones by the shipped
  `acervo/vietnamese_tones.py`. The whole shipped check is run on the raw reply as well.
- **The first reader** is `../starter-wiktionary/tones.py`, from which the shipped reader was taken. Both are
  run, and every word where they differ is listed.
- **The Chao line**: 40 Vietnamese and 40 Thai starter words, drawn with a fixed seed and written to
  `words-vi.txt` and `words-th.txt` before any call. Each word gets its starter's own request, sent exactly as
  compose sends it (`compose_parts`), with the new line, to `gemini-3.5-flash-lite`. That model wrote most of the
  Vietnamese first drafts.

## Results on the starters (`starters.md`)

**Japanese.** 187 of 405 kanji words had no reading in the first draft, all from 3.1 Flash-Lite. The raw replies
show why: each of those 187 had a reading in romaji, which the reading rule drops (`聞く` `kiku`). 30 of them
carried Pinyin tone marks (`見る` `mí ru`), and a few were the Mandarin reading itself (`週末` `zhōu mò`). The corrected articles have
none missing. A missing reading is never right, so there is no false alarm to count.

**Vietnamese**, against the spelling:

| | match | differ | no tone it can read | no transcription | syllables do not line up |
| --- | ---: | ---: | ---: | ---: | ---: |
| first drafts | 186 | 58 | 153 | 106 | 8 |
| corrected | 505 | **0** | 1 | 0 | 5 |
| first drafts, first reader | 182 | 61 | 154 | 106 | 8 |
| corrected, first reader | 501 | 4 | 1 | 0 | 5 |

- **On corrected articles the check doubts none of the 505 it can line up.** The one it calls incomplete is
  real: `vườn` written `/vɨə̀n/`, with an accent where the tone letters should be. The five it cannot line up are
  four loanwords spelled as one syllable and said as several (`taxi` `/tak̚˧˦ si˧˧/`, `email`, `vali`,
  `ghế sofa`). The fifth is `cơn đau` transcribed as `đau` alone, a real error the check cannot see.
- **The first reader's 4 false alarms** were all notation it did not know. A low fall on a stop-closed syllable is
  nặng with or without a glottal mark (`cuộc họp` `/kuək˨˩ hɔp˨˩/`, `đọc` `/ɗawk͡p˨˩/`), since only sắc and nặng
  occur there. A creaky vowel marks nặng (`mệt` `/mḛt˨˩/`). A `ˀ` opening a syllable is a preglottalised
  consonant (`lười biếng` `/lɨəj˨˩ ˀbiəŋ˧˥/`). The shipped reader knows all three, and also treats a `ʔ`
  opening a syllable as a consonant.
- **The 58 first drafts that differ were read one by one, and all are real errors**: mostly `˧˥` on every
  syllable whatever its tone (`bố mẹ` `/bo˧˥ mɛ˧˥/`, `cửa` `/kɨə˧˥/`), and `˧ˀ˥` (ngã) written for nặng or hỏi
  (`mẹ`, `nhảy`). Reading them was Claude's work; nobody here reads Vietnamese.
- Of the 153 with a syllable it cannot read, 161 syllables carry no tone letter at all, 31 an accent over the
  vowel, and 11 a contour no tone has, mostly a single level letter (`˨`, `˦`).

**What the whole shipped check does with the raw replies**: of the Japanese, 187 are passed over as incomplete
and the rest pass. Of the Vietnamese, 267 are passed over as incomplete (no transcription, or a tone it cannot
read), 58 are doubted for a tone, 33 are doubted by a dictionary, and 153 pass. With the starters' chain, each
of these would have asked the next model.

## The Chao line (`chao-35/`)

The same 40 words a language, with the line, against their first drafts. Those drafts were written without
the line, by the starter builder's mix of 3.1 and 3.5 Flash-Lite. Three calls hit the free key's limit and
were asked again.

| | Vietnamese, with the line | first drafts | Thai, with the line | first drafts |
| --- | ---: | ---: | ---: | ---: |
| Chao letters on every syllable | **39** | 23 | **39** | 7 |
| Chao letters on some syllables | 1 | 0 | 1 | 1 |
| accents over the vowel | 0 | 4 | 0 | 7 |
| no tone written | 0 | 7 | 0 | 6 |
| no transcription | 0 | 6 | 0 | 19 |

| Vietnamese tones against the spelling | with the line | first drafts |
| --- | ---: | ---: |
| match | **37** | 17 |
| differ | 2 | 5 |
| no tone it can read | 0 | 12 |
| no transcription | 0 | 6 |
| syllables do not line up | 1 | 0 |

- **The line is followed.** No reply in either language wrote accents over the vowel or left the mid tone
  unmarked, and none left the transcription out. So the "no transcription" demotion should rarely fire with it.
- **The three Vietnamese the check does not pass are real errors**: `bữa trưa` with ngã written as sắc (`˧˥`),
  `nhân viên phục vụ` with both nặng tones wrong, and `công ty` garbled (`/kəwk͡p̚ 1 tiː˧˥/`).
- **3.5 Flash-Lite now writes a glottal stop before a vowel or an implosive** (`/ʔɗaː˧˦/`, `/ʔɓiən˧˩/`), narrow
  notation the corrected starters do not use. The reader takes a `ʔ` opening a syllable as a consonant, so these
  match.
- **Thai is not checked against anything**, but read by eye the tones look right more often than before (`ถุงเท้า`
  `/tʰuŋ˩˩˦ tʰaːw˦˥/`, first draft `/tʰuŋ˥˩ tʰaw˥˩/`; `ฟัน` `/fan˧/`, first draft `/fan˩˩˦/`). Two replies
  were malformed: `ถ้วยกาแฟ` `/tʰuajura˧.kaː.fɛː˧/`, and `นิ้วมือ` `/níw˧.mɯː˧/`, which marks the first syllable
  twice and gives it the wrong tone letter. The count above puts `นิ้วมือ` under "every syllable". One
  Vietnamese reply had a Greek `τ` in its IPA (`chơi đàn` `/t͡ɕɤːj˧ τaːn˨˩/`); compose's two-scripts check
  does not read `ipa`.

**A second sentence was tried and dropped** (`chao-35-glottal/`, the 40 Vietnamese words again): "A Vietnamese
nặng or ngã syllable also has its glottal mark", with `mẹ` and `bão` as examples. It was tried because the live
compose test's `điện thoại` came back from four of six models with nặng written ˨˩, ˧˧ or ˧˥. The result was the
same 37 of 40 matching, and on `phục vụ` it only swapped one wrong tone for another (`˧ˀ˥`, ngã). Those models do
not know the word's tones, and no wording fixes that. The check passes such an answer over for the next model.

## Files

`measure.py starters`, `measure.py ask RUN [--languages vi th]`, `measure.py score RUN`. `starters.json` holds a row per word,
`starters.md` the tables and every corrected word the check doubts. The run's `replies.jsonl` holds the raw
replies, and `report.md` and `results.json` its scores.
