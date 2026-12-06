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

Once `--revise` has finished (two runs must not share the scratch directory), render again every
loop it did not, in its own style and seed, so none keeps a plain voice of the first run, and
collect again:

```bash
caffeinate -i nice -n 15 .venv/bin/python scripts/starter/make_showcase.py --render-again
```

That is about 23 loops: "At the table" in all twenty, id-ID's "Getting around town", and Russian's
two corrected loops, which were rendered before the wait (its "How do you feel?" render failed, so
its track still says the uncorrected lines). Each takes ~5 minutes, more while takes wait, and a
rerun resumes. A loop whose render again fails keeps its old track and is reported as failed;
running the command again asks for it again.

## 3 · The release

As the feature doc's "The package" says: re-bundle, install one changed zip on a scratch server, the
owner's go-ahead, `--tag vocabularies-YYYY.MM.N`, `gh release create`, one link checked. Then in the
README, the "Importing costs nothing" paragraph says what arrives with the words (recordings
included, so "Recordings are made only when you play a word" goes), and "Each one is the
vocabulary's folder plus its pictures" names the recordings. The feature doc's zip sizes (~125 MB)
are updated too. Three loops are ~13 MB and three stories ~7 MB a vocabulary, so a zip comes to
~150–180 MB.
