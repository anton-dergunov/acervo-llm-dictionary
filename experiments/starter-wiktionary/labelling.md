# Labelling protocol

You judge transcriptions of common words. Each item gives a headword, its gloss, and two values, `A`
and `B`, in an arbitrary order. One is a learner's dictionary draft and one is from a published
dictionary; you are not told which, nor that either is right. Read only
`results/sample/<vocabulary>.jsonl`. Do not open any other file of this experiment, the starters, or
any dictionary, and look nothing up on the web.

Judge for a learner of the vocabulary's variety, as a careful reference dictionary would have it:
`es-ES` Spain, `es-MX` Mexico, `pt-BR` Brazil, `en-US` General American, `de-DE` Germany, `vi-VN` Hanoi,
`ko-KR` Seoul standard, `ar` Modern Standard, the rest the standard language. Judge the word the gloss
means. A headword with an article (`la sopa`) is transcribed without it; a two-word one may show only
its last word. Ignore slashes, brackets, syllable dots and tie bars.

Write one JSON line per item, in the file's order:

- `id`: the item's.
- `verdict`: `A`, `B`, `both` (both acceptable for the variety: one sound in two notations, broad and
  narrow, free variants), `neither`, or `unsure`. Say `unsure` whenever you would not bet on it: a
  wrong confident label costs more than an unsure one.
- `cause`: what separates A and B: `notation`, `segment`, `stress`, `length`, `tone`, `variety`,
  `other-word` (a homograph or another form of the word), `gender`, or `none`.
- `right`: your own value, only for `neither`.
- `why`: at most 12 words.
