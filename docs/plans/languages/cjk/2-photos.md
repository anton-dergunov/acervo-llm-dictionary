# Session 2 · Photos of Chinese and Japanese

**Goal.** Tapping a word in a photo of a Chinese or Japanese page works as well as it does for Spanish: the right word,
and its whole sentence.

**Why.** Photo capture was built and measured on Spanish. Google Vision reads both languages, but what happens after the
reading assumes spaces, and none of it has been tried.

## Steps

1. **Fix the known bug.** `_running` in `src/acervo/ocr/layout.py` puts a space wherever a printed line ends, so a word
   broken across two lines comes out as `图 书馆`, and the sentence is stored that way. No space belongs between two
   Chinese or Japanese characters at a line's end. Korean and Latin text keep theirs.
2. **Build the fixtures** (below): the photos, each one's sentences typed by hand, and taps with the word a learner meant.
3. **Record Vision's answer once per photo**, so everything after is free to repeat.
4. **Measure**, with the numbers Spanish has:
   - the characters read wrong;
   - whether the tap lands on the word, and whether the quick look-up answers with the right one;
   - whether the sentence is right. The splitter (SaT) covers both languages, but was only measured on Spanish.
5. **Fix what the numbers show**, one thing at a time.
6. **Vertical Japanese: measure, then decide.** It changes the reading order, and the sentence highlight, which joins a line's left edge to its right. If it
   is more than a small fix, the sheet says that vertical text is not read yet, and it becomes a plan of its own.
7. **Two Korean photos**, as a check. Korean has spaces, so it should already work.

**Done when** the numbers are in [`photo-capture.md`](../../../features/photo-capture.md) beside the Spanish ones, and that
document no longer says "for languages that put spaces between words".

**Cost.** Vision's first 1,000 images a month are free. The look-ups run on the `quick` chain.

## The photos

The owner has collected 27 in a folder outside the repository, in `from-internet` and `wikimedia`. The session
is told where. What they cover, looked through on 25 Dec 2026:

| Kind | Photos | What it tests |
| --- | --- | --- |
| Printed Chinese pages | five graded-reader spreads and close-ups | the main case: curved pages, two pages at once, footnote numbers inside sentences |
| Printed Japanese pages | five bilingual spreads and textbook pages, all horizontal | furigana, and English beside Japanese |
| Clean text and screenshots | two Chinese, three Japanese | the easy case, and one page printed *with* spaces between Chinese words |
| Pinyin over every character | one e-reader page | Pinyin lines between the Chinese ones |
| Handwriting | four Chinese, two Japanese, and a ramen shop's notice | reported, not a target |

- **Missing:** vertical Japanese, Korean, a printed sign or menu, and an ordinary phone photo at full size. Most of these are
  only 400–1,000 pixels wide, and the app sends up to 2,048, so characters read wrong here partly measure the small files.
  Look on Wikimedia Commons first; one or two phone photos of any printed page would help most.
- **Drop** `images (1)` or `images (2)`: they are the same Japanese page, and one is filed under Chinese. Leave the
  Taiwanese article out of the scores: it is Hokkien mixed with Latin letters, not Mandarin.
- **Furigana and Pinyin are the likely trouble.** Small readings printed over a line may be read as a line of their own, or
  land inside the sentence. Look at this first.

**What may be committed.** This repository is public.

- **Nothing from `from-internet`**: not the photos, not the text typed from them, not Vision's answers. Only their scores.
  Keep them in an ignored directory.
- **From `wikimedia`**, these two, with author and licence listed in the fixtures' README, reduced to 2,048 pixels:
  - the ramen notice: Tmtm, CC BY-SA 3.0;
  - the handwritten notebook (*Yokogaki*): Takashi Mukoda, CC BY-SA 2.0.
- The Cangjie screenshot is under the GPL and has no sentences, so it is not worth committing. The licence of
  `Chinese_fonts_juhuasample.png` was not found on Commons under that name; leave it out unless it is.
- So the committed set has no printed page yet. Find a freely licensed one of each language, or the tests in the repository
  cover only handwriting.

## Details

- **Reuse:** `experiments/photo-capture/` (`record_vision.py`, `score.py`, `quick.py`) and the format of
  `tests/fixtures/photo-capture/manifest.json`. Its rule holds: never write the true text with the reader being tested.
- **Vision answers in words, not characters**, for these languages too, by its own cut. A tap selects that word, a tap on a
  neighbour extends it, and the look-up can widen it (`web/src/photoText.ts`). Session 1 measures the same widening on
  clean text.
- **Nothing in the stored format assumes spaces:** it holds character offsets and polygons.
