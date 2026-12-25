# Session 4 · Writing Japanese

**Status:** proposed, not yet agreed.

**Goal.** The Write sheet works for Japanese words: kanji and kana, in the Japanese stroke order.

**Why.** Japanese is among the most studied languages, its characters are as hard as Chinese ones, and the sheet is already
built. Only its strokes are Chinese. It comes last because the owner is not learning Japanese, so it is for other people.

**Why not simply offer the sheet we have.** Its data is mainland Chinese:

- **Characters are missing.** 41 of the 426 kanji in the Japanese starter are not in it, among them 気 歯 広 図 駅 歩 顔, and they
  are in 50 of its 405 words with kanji. Kana are not in it at all.
- **Some that are there are drawn or ordered the Chinese way** (角, 骨, 直). The sheet's promise is the *correct* way, so this
  would teach mistakes.

## The source

**KanjiVG** (CC BY-SA 3.0), release `r20260714`: 6,703 characters, with all 41 missing kanji and all kana. It is a 3.6 MB
download.

**What makes this more than a new file:** Make Me a Hanzi gives each stroke's brush shape *and* its centre line. KanjiVG gives
only the centre line. Checking a drawn stroke needs just the centre line, so that part carries over. Showing the character
does not: the strokes have to be drawn as lines of an even width, with round ends.

## Steps

1. **Try it on ten characters first**, 気 語 食 あ キ among them, in the prototype: does an even line look good enough beside the Chinese
   brush shapes? Show the owner. If not, stop here.
2. **Fetch and pin KanjiVG** as the Chinese strokes are, turned into the same shape: centre lines as points, in the same box.
3. **Choose the strokes by the word's language**, on the server and on the device, so that 直 is drawn the Japanese way in a
   Japanese word and the Chinese way in a Chinese one.
4. **Offer Write on Japanese words**, kana included, with furigana as the prompt.
5. **Check the matching** on small strokes and curves (は, ぬ, the marks of が and ぱ), which Chinese does not have.
6. **The character card for Japanese** ([`articles.md`](../../../features/articles.md), "The character card"): KanjiVG also says what a kanji is made of. Leave out "this part gives the
   sound", since that is the Chinese sound and often says nothing about the Japanese reading.

**Done when** every kanji and kana of the Japanese starter can be watched, traced and written, and
[`writing.md`](../../../features/writing.md) covers both languages.

## Details

- **Code:** `deploy/acervo/strokes/` (`pin.json`, `fetch.py`), the `GET /strokes` route, `web/src/writing/strokeStore.ts` (records are keyed
  by dataset and character), `web/src/writing/match.ts`, and `writable` in `web/src/LexemeArticle.tsx`, which asks for Mandarin.
- **It would also open the way** to character pictures for Japanese-only kanji ([`../character-pictures.md`](../character-pictures.md)).
