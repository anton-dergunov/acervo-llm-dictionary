# Wiktionary as evidence for compose's IPA · what is left

**Status:** built. Compose shows the model the installed dictionaries' transcriptions, worded as fallible
(arm 3 of [`experiments/dictionary-evidence/`](../../../experiments/dictionary-evidence/README.md)); the design and
the reasons are in [`../../features/capture.md`](../../features/capture.md), "Compose's checks". What is left:

1. **A person reads the 18 "resist" traps**, above all id and tr: words where only wrong values are listed and arm 3
   still copies 10 to 16. The truth of the traps is one model's labels and six of the 18 have a doubtful one, so
   nothing here has been read by a speaker. It would settle the headline more than more calls would.
2. **Re-run `experiments/dictionary-checks/`** with the new request: the transcription check is no longer independent
   of the model, so its false-alarm rate and what it catches have moved.
3. **A second source** for the languages whose spelling says the sound was tried on the starters: eSpeak NG finds 7 of 9 known
   errors in it and 8 of 9 in pt, 3 of 5 in es-MX and vi, 3 of 6 in ko, but 1 of 11 in tr, 0 of 4 in id, and is no use
   for th ([`experiments/starter-wiktionary/`](../../../experiments/starter-wiktionary/README.md), "Round 4"). It is a check for a list of words, not evidence to show the
   model: it is what would be shown next to Wiktionary's, and a wrong rule-based value is as sure of itself as a right one.
4. **Variety tags in `articles_for`**, if they ever reach it: arm 5 (a deterministic pick) was close to arm 3 in it and
   pt and is worth another look then.
5. **Starters rebuilt with the new request** are a separate decision; the corrected ones already installed are not
   touched.
