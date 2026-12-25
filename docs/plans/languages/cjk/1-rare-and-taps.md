# Session 1 · Rare for Japanese and Korean, and how well a tap finds a word

**Goal.** The make dialogs' Rare order works for Japanese and Korean, and we know how often a tap on Chinese or Japanese
text looks up the right word.

**Why.** Both need text cut into words where there are no spaces, or where a word carries its endings. Rare refuses
Japanese and Korean by name today. A tap already works, but its first cut can be wrong, and whether the
look-up repairs that has never been measured.

## Steps

1. **Rare.**
   - Install MeCab with the Japanese and Korean dictionaries in the server image: `mecab-python3`, `ipadic`, `mecab-ko-dic`.
   - Give Korean its fallback (below).
   - Measure how much the image grows, and that the first Rare request does not get slow.
2. **Taps, measured.**
   - Take 40 Chinese and 40 Japanese sentences from the starters' stories and examples. Write down by hand the word a
     learner would mean for a few taps in each.
   - For each tap, compare two things with that: the browser's cut, in Chromium and in WebKit, and the word the
     quick look-up answers with.
   - The second number is the one that matters. If it is good, the browser's cut needs no work.
3. **Fix only what the numbers show.** The prompt first (`prompts/acervo_resolve.md`, its `quick` section), measured on
   the same taps and on the Spanish ones so nothing else gets worse. A segmenter on the server is the last resort: a tap
   has about a second.

**Done when** Rare orders both languages with no common word among the rarest, and the tap numbers are in
[`look-up.md`](../../../features/look-up.md).

## Details

- **Code:** `src/acervo/frequency/__init__.py` (`covers`, `zipf`), `src/acervo/services/rarity.py`,
  `requirements/server.txt` and the matching list in `pyproject.toml`. Taps: `web/src/tapWord.ts`, `wordAt` in `web/src/selectionSpeech.ts`.
- **Measured on the starters, 24 Dec 2026.** With MeCab, all 517 Japanese headwords get a figure, and 495 of 510 Korean.
- **Trap: some of the commonest Korean verbs come back as 0**, which Rare would show as the rarest words of all: 가다 *go*,
  주다 *give*, 춥다 *cold*. MeCab leaves them whole, while wordfreq's list holds only the stem. When a word ending in 다
  answers 0, look its stem up in `get_frequency_dict("ko")`. That repairs six of the 15 (가다 7.12, 주다 6.43). The other
  nine (점심밥, 까만색, 웃기다 …) are not on the list in any form. They should sort as unknown, not as the rarest.
- **Size:** `ipadic` is 51 MB installed and `mecab-ko-dic` 106 MB. Without MeCab, looking headwords up directly misses 26
  Japanese and 38 Korean ones, phrases mostly, so the dictionaries earn their place.
- **The browser's cut is imperfect.** Node's segmenter gives 图书|馆 for 图书馆. Each browser brings its own word list, so measure in
  the browsers and not in Node.
- **Docs that change:** `docs/features/loops.md` (the Rare order), `docs/features/starter-vocabularies.md` (the
  Japanese and Korean rows), `docs/features/look-up.md`, and the comment in `requirements/server.txt`.
