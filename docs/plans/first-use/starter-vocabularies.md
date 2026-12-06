# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures, and listed in Settings ▸ Data ▸ Import. Everything for the next
release is made: the recordings of all twenty, and their stories and loops, collected in
`data/starter/showcase/`. What is left is making the text corrections of nineteen of them, rendering
the other loops in the directed voices, and the release. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md).

**The owner installs the starters once, from the release in step 3.** A rebuilt starter installs only
under another name (the feature doc, "The package").

The runs below go in the owner's terminal, with the exports of the earlier runs
(`STARTER_EXPECT_ACCOUNT`, `STARTER_EXPECT_PROJECT`, `LEXIBEAT_BUNDLE_ROOT`). They start their own
server and LexiBeat from this checkout, so nothing needs deploying first. Re-running resumes.

## 1 · The corrections, made and heard

`scripts/starter/revisions.yaml` holds corrections for all twenty; only Russian's are made. Make the
other nineteen's:

```bash
caffeinate -i nice -n 15 .venv/bin/python scripts/starter/make_showcase.py --revise
```

One re-read story part is ~1 minute and one re-rendered loop ~5 (more when its takes wait for the
voices' allowance), so this takes some hours. Its report is the list to check by ear. Each
vocabulary's whole text, with the corrected lines marked and the reason, is
`data/starter/showcase-run/<id>-review.md` (ignored). What the owner still finds goes into
`revisions.yaml` and is run again.

## 2 · The loops' voices

Every starter loop that `--revise` did not render again is rendered again in its own style and seed
(`POST /loops/{id}/music {family, seed}`, one at a time, as `--revise` does), then collected again,
so none keeps the plain voice of the first run. The stored script is what gets said; no lines are
rewritten. **Not built yet:** `make_showcase.py` needs an option that re-renders a loop without a
correction. It can run before or after step 1, since the two touch different loops.

## 3 · The release

As the feature doc's "The package" says: re-bundle, install one changed zip on a scratch server, the
owner's go-ahead, `--tag vocabularies-YYYY.MM.N`, `gh release create`, one link checked. Then in the
README, the "Importing costs nothing" paragraph says what arrives with the words (recordings
included, so "Recordings are made only when you play a word" goes), and "Each one is the
vocabulary's folder plus its pictures" names the recordings. The feature doc's zip sizes (~125 MB)
are updated too. Three loops are ~13 MB and three stories ~7 MB a vocabulary, so a zip comes to
~150–180 MB.
