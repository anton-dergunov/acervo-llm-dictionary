# Labelling protocol, round 2

As `labelling.md`, with these differences:

- A transcription is of the **headword as it stands, without its article**, not of the lemma: *los
  pantalones* is judged as *pantalones*, a plural headword as its plural. A value that transcribes another
  form of the word is wrong.
- Read only `results/sample2/<vocabulary>.jsonl`, `labelling.md` and this file.
- Judge what a learner would be taught. `both` when the two write one pronunciation in different notation,
  or narrow against broad, or are both standard in the variety. A published dictionary is not right because
  it is published: typos, other varieties, fragments and homographs occur in it, and the draft's errors
  are as ordinary. Say `unsure` rather than guess.
- For every verdict of `A`, `B` or `neither`, write `right`: the correct transcription in **broad** IPA.
- Write to the path you were given, one line per item, in the file's order.
