# Small fixes

Small defects found while doing something else. Each is deleted from here once fixed, and the file goes with the last one.

## 1 · A long dictionary example is squeezed to one character per line

In the Japanese–English Wiktionary entry for 角, meaning 04, the sentence runs down the page one character per line and its
translation lies over it, at phone width and at 834×1112.

**Cause.** `ExternalArticle.tsx` draws an example as `.ex.ext-ex`. `.ex` is a grid with two columns, made for an article's
example and the button beside it. A dictionary's example has no button, so its translation lands in the second column, which is as wide
as its text.

**Fix.** Put the translation under the sentence, as in the app's own articles and in `html` dictionaries: `.ext-entry .ext-ex` is
a plain block, not a grid. Short pairs, which stand side by side today, stack too. The same in `design/ui-prototype/acervo.css`.

**Check.** Screenshots of 角 and 直す at both sizes. jsdom does no layout, so a test cannot see this.

## 2 · Some WikDict entries show the part of speech as a translation

Entries that begin with a transcription line and a `<br>` (German–English, English–Spanish) show "→ adjective".

**Cause.** `positionalRole` in `externalHtml.ts` takes a leaf `<div>` for the part of speech only if it is the first element. Here
the `<br>` is the first.

**Fix.** Let the transcription and its `<br>` not count when looking for the first element. A real translation that comes first must
stay a translation.

**Check.** A test in `externalHtml.test.ts` with a real entry of each of the two dictionaries.

## 3 · The meanings in the search list do not say their language

An outside dictionary's row shows one line of its meaning, such as "a corner (e.g., of a desk; compare 隅)". It has no `lang`, so
Android draws 隅 with its Chinese font. The entry itself is right.

**Cause.** `glossOf` in `externalEntries.ts` returns plain text, and the row keeps no language for it.

**Fix.** Keep the language the meaning is written in beside `gloss` on the row: `definitionLang` in a `fields` entry, the catalogue's
`targetLang` in an `html` one. An `html` line can hold two languages (a WikDict definition and its translation), and a line that is
only a reading is in neither, so decide those two first; no mark is better than a wrong one. Draw the line with `DictionaryProse`
(`quoted.tsx`) in `LexemeList.tsx`. The rows an online dictionary and the search itself fill in (`dictionaries.ts`) need the language too.

**Check.** Tests for each case. A row is a button, so taps and reading aloud should not change; make sure of it.

## 4 · The reading touches the headword on the Anki Listen card, on Android

On the back of the Listen card of 直す, なおす runs into the bottom of the headword.

**Cause, probably.** In `templates/anki/cards.css`, `.hw` has a line height of 1.05 and `.reading` a negative top margin (`-.5u`).
Android's Japanese serif font sits lower in its line than the Mac's.

**Fix.** Drop the negative margin where the headword is Chinese, Japanese or Korean, or everywhere if the other cards still look right.

**Check.** `scripts/preview_anki_cards.py`, then a look on Android: a Mac does not show the fault. The owner can look at one card on the
phone, which saves starting the emulator.
