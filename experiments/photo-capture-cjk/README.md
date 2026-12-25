# Photos of Chinese, Japanese and Korean: does a tap find the word and its sentence?

Photo capture was built and measured on Spanish ([`photo-capture/`](../photo-capture/README.md)). This measures the same
things where the page puts no space between words, and records what was changed because of it.

**Status:** measured 25 Dec 2026. Five faults found and fixed after Vision's reading, none in the look-up's prompt. The
design is in [`photo-capture.md`](../../docs/features/photo-capture.md).

## Results

Printed pages, signs and screenshots, asked in the page's own language. All groups and photos are in
[`report.md`](report.md).

| | Spanish | Chinese | Japanese | Korean |
| --- | ---: | ---: | ---: | ---: |
| Taps | 59 | 134 | 119 | 23 |
| **Its sentence is right**, before | 98% | 78% | 62% | 87% |
| **Its sentence is right**, after | 98% | **98%** | **84%** | 87% |
| **The look-up has the right word**, two runs | 85% | **95%, 94%** | **88%, 91%** | 78%, 74% |

- **The Spanish numbers are the first experiment's**, from its own scorer. Its 13 photos give the same page, to the last
  coordinate, before and after these changes.
- **The changes were made with these photos in view**, so the "after" numbers say the faults are gone from these pages, not
  how often a new page will be right.
- **Vision reads the characters well:** 0–3% wrong on nearly every printed page, though most of these photos are only
  400–1,000 pixels wide.
- **The word was good from the start** (93% of Chinese taps and 87% of Japanese before the changes). The sentence was the
  trouble, and the sentence is what is kept.

## What was wrong, and what was done

| Fault | Where it showed | Now |
| --- | --- | --- |
| A space at every line end, and wherever Vision saw a gap | everywhere | None between Chinese or Japanese characters |
| **Furigana and Pinyin read as lines of their own**, between the lines of the sentence | most pages that have them; 0% of sentences right on four | Left out, by script, size and place |
| Headings and list items run into the next sentence | signs, dialogues | The splitter is shown where paragraphs meet, and `。！？` always end a sentence |
| **Labels or a map beside the text read into a sentence** | two textbook spreads | Put back together where the page leaves no doubt |
| **Vertical columns read from the left**, when Vision was given five languages as hints | the vertical board: 0% of sentences right, against 100% with Japanese alone | Turned round: 76%. The rest have the title run into them |

Two smaller ones: on six of the 25 photos Vision named English or Vietnamese first, for the English or the Pinyin on
the page, so the sheet could say there was no vocabulary for it; and the highlight of a vertical line was drawn as a twisted shape.

**The width of a gap does not separate a meant space from a stray one.** Gaps inside lines ran from 0.3 to 1.35 of a
character in both kinds, so every one is dropped. The cost is a sign that uses blank space as punctuation.

## What is still wrong

- **Japanese sentences, 16%:** a line cut in half by the photo's edge joined to the next one, a word Vision left out, and an
  exercise's number or a font's name in front of the sentence.
- **An ending tapped alone** is most of the look-up's misses in Japanese, as in
  [`reading-taps/`](../reading-taps/README.md). In Korean Vision cuts particles off as words of their own, and a tap on
  one is answered with something else. Korean is one board, so read its numbers as "nothing is broken".
- **Vertical print from 1908 and brush writing are not read.** Three quarters or more of the characters are wrong, so there
  is nothing to repair afterwards. Modern vertical print is read as well as horizontal.
- **Handwriting** was scored but is not a target: neat Chinese is perfect, and a ramen shop's notice is read in pieces.

## Method

- **25 photos, 349 taps.** Ten are from Wikimedia Commons and are committed with their text and Vision's answers
  ([`tests/fixtures/photo-capture-cjk/`](../../tests/fixtures/photo-capture-cjk/README.md)). The other fifteen may not be
  shared: only their scores are here, under neutral names.
- **The true text was written before Vision was asked**, by Claude, reading enlarged crops. The five hardest pages were typed a
  second time without sight of the first, and differed in one character. **No native speaker has read any of it.**
- **A tap** is one character of the labelled word, drawn by seed, at the middle of its outline. 15 taps on the two
  pages Vision could not read have no such point, and count as wrong.
- **A sentence is right** when at most a tenth of its characters differ, the Spanish rule. Spaces, widths and quote shapes
  are set aside.
- **The look-up** is the shipped `resolve(quick=True)` on `gemini-3.5-flash-lite`. The run before the changes and the two
  after cost about $1.10; Vision was free.
- **Differences of a few taps in the look-up are noise.** The Korean page did not change at all, and its three runs gave 19, 18
  and 17 of 23.

## Running it

The docstrings hold the commands, in this order: `record.py` (one Vision unit a photo and set of hints; the answers are
kept), `score.py` (free, seconds), `look_up.py`, `report.py`. `score.py` needs `rapidfuzz`, which is not in the project's
requirements: `uv pip install rapidfuzz`. The private photos are in `private/`, which is ignored; without them `score.py`
runs on the committed ones, but `report.py` needs the full set. `shared-look-ups.jsonl` holds the look-up's answers for the
committed photos.
