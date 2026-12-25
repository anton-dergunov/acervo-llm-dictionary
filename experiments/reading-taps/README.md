# Reading taps: does a tap on Chinese or Japanese text find the right word?

Neither language puts spaces between words. A tap takes the word the browser's segmenter puts around the letter, and the
quick look-up may widen it. Two numbers: how often the browser's cut is the word, and how often the look-up's answer is.

**Status:** measured 25 Dec 2026. One fault found and fixed in the hit test, one in the look-up's sentence. The prompt
is unchanged. The decision is in [`look-up.md`](../../docs/features/look-up.md).

## Method

- **Sentences** (`sentences.json`): 40 in each language, drawn by seed, half from the starters' stories and half from
  their examples.
- **Labels** (`labels.txt`): the word a learner would mean for each content word, with other answers that are as good.
  Claude wrote them before seeing any output, and **no native speaker has read them**. Every dictionary form was looked
  for in the installed dictionaries; the 17 of 375 not found are compounds and polite forms.
- **The cut** (`cut.mjs`): the application's own `tapWord.ts`, in Playwright's Chromium 153 and WebKit 26.6. Every letter of
  every labelled word is tapped at a quarter and at three quarters of its width: 1,788 taps a browser.
- **The look-up** (`look_up.py`): the shipped `resolve(quick=True)` on up to three words a sentence, at a drawn letter: 235
  taps. `gemini-3.5-flash-lite`, on Vertex because the free key's quota was used up.

## Results (`report.md`)

| What a tap selects | exact | part of the word | wider or across | neighbour | nothing |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chinese, before | 67% | 7% | 6% | **20%** | 0% |
| Chinese, after | 84% | 10% | 7% | 0% | 0% |
| Japanese, before | 35% | 40% | 0% | 0% | **25%** |
| Japanese, after | 45% | 55% | 0% | 0% | 0% |

- **The fault:** a caret falls between letters, so the right half of a word's last letter put it at the next word.
- **The two browsers cut alike** on these sentences. The Chromium is the desktop one; Chrome on Android was not tried.
- **"Part" in Japanese is mostly inflection:** the label is 買いました, and the browser cuts 買い, ま, した.
- **A wrong piece that is a starter headword:** 1% of Chinese taps, 3% of Japanese. The application answers those from the
  owner's words and never asks the look-up.

| The look-up is right | Chinese (118) | Japanese (117) | Japanese, held out (58) |
| --- | ---: | ---: | ---: |
| **Shipped prompt**, two runs | 113, 113 | 105, 106 | 51, 52 |
| `pieces`: a rule with worked examples | 114 | 101 | 51 |
| `attached`: one rule for endings, two runs | 114, 114 | 108, 107 | 52, 52 |

- **Half the Japanese misses are an ending tapped alone** (て, ます, ましょう), answered with what the ending does.
- **`pieces` leaked its examples:** Flash-Lite answered 食べる, a word of the prompt, for 着た and 過ごしました.
- **`attached` gained two taps where it was tuned and none where it was not.** Its misses are worse ones: another verb
  of the sentence (寝坊する for 座らせる) instead of an explanation of the ending. `edges`, a longer wording, was
  tried on the tuning half only (57 of 59, against 56 for `attached`).
- **The halves are not perfectly clean.** The shipped prompt's misses in both halves had been read before the rules
  were written.
- **Spanish**, on the photo experiment's 56 taps: shipped 50 right, `pieces` 51, `attached` 48 of 55.
- **The sentence came back changed** in 3 of 235 look-ups, in both runs (an asterisk left in, a character doubled). The
  capture refuses such an Add, so the server now answers with the sentence it was sent.

**If Japanese endings matter one day**, MeCab is on the server now, for Rare. It could widen a cut to the whole inflected
word before the model is asked, in well under a millisecond. Not built, since the look-up is right nine times in ten.

## Running it

The docstrings hold the commands, in this order: `select_sentences.py`, `taps.py`, `cut.mjs`, `look_up.py`, `score.py`.
`cuts-before.json` is `tapWord.ts` as it was before the fix; `prompts/` holds the shipped prompt and the three tried.
The Spanish taps' sentences are a book's, so their runs keep only ids and words.
