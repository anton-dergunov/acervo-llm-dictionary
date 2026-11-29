# Labelling protocol, round 4

As `labelling.md`, with the headword rule of `labelling2.md`: a transcription is of the headword as it stands,
without its article. Read only `results/sample4/<vocabulary>.jsonl` for your vocabularies, `labelling.md`,
`labelling2.md` and this file. Where `labelling.md` speaks of a published dictionary, the other value here is simply another source:
neither side is to be trusted for where it comes from. Look nothing up, open nothing else, and do not read the other reader's files.

- A and B show one pronunciation at two small differences; everything else is identical. Judge only the
  difference. Only the first primary stress is shown; a missing stress on a later word of a phrase is not a fault.
  Ignore syllable dots, spaces, tie bars, and tone letters unless they are what differs.
- `both`: the two are one pronunciation in different notation, or both are standard in the variety, or the
  difference is narrow detail. For a learner, in a broad transcription.
- `neither`, `unsure`, `cause`, `right`, `why` as in `labelling.md`. `right` is the correct transcription in
  broad IPA, for every verdict of `A`, `B` or `neither`.
- Write one JSON line per item, in the file's order, to the path you are given. Every item of your files gets a
  line; say `unsure` rather than skip.
