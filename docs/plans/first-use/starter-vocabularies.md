# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures, and listed in Settings ▸ Data ▸ Import. Everything for the next
release is made: the recordings of all twenty, and their stories and loops, collected in
`data/starter/showcase/`, every loop rendered again in directed voices. What is left is making the
text corrections of sixteen of them, and the release. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md).

**The owner installs the starters once, from the release in step 2.** A rebuilt starter installs only
under another name (the feature doc, "The package").

The runs below go in the owner's terminal, with the exports of the earlier runs
(`STARTER_EXPECT_ACCOUNT`, `STARTER_EXPECT_PROJECT`, `LEXIBEAT_BUNDLE_ROOT`). They start their own
server and LexiBeat from this checkout, so nothing needs deploying first. Re-running resumes.

## 1 · The corrections, made and heard

`scripts/starter/revisions.yaml` holds corrections for all twenty. The run of 2026-12-06 made those
of es-MX, en-US, ru and es-ES and 16 of de-DE's 26, then stopped on a refused form (`Waldes` of
`der Wald`; the edit route now trusts a form a correction sends). The other fifteen have none yet.
Their loops were since rendered again in directed voices, but from the uncorrected scripts, so a
corrected loop is rendered once more. The run resumes where it stopped:

```bash
caffeinate -i nice -n 15 .venv/bin/python scripts/starter/make_showcase.py --revise
```

One re-read story part is ~1 minute and one re-rendered loop ~5 (more when its takes wait for the
voices' allowance), so this takes some hours. Its report is the list to check by ear. A correction
the server refuses is reported as `REFUSED (…)` and the run goes on; fix it in `revisions.yaml` and
run again. Each vocabulary's whole text, with the corrected lines marked and the reason, is
`data/starter/showcase-run/<id>-review.md` (ignored). What the owner still finds goes into
`revisions.yaml` and is run again.

Then, as a check, `make_showcase.py --render-again` should render no loop.

**Checked before the release** (each a few lines of Python over ignored files, read-only):

- every `to` of `revisions.yaml` is in `data/starter/showcase/<id>/showcase.json` and no `from` is
  left (compare the decoded strings, not `json.dumps` text, which escapes quotes);
- every story and loop job named in `data/starter/showcase-run/showcase-made.json` is `done` in the
  scratch database (`showcase-run/server/acervo.db`, table `jobs`);
- every `pronounce-take outcome` line of the run in `showcase-run/server/model-calls.log*` names a
  directed voice (`order=expressive`), none a plain one.

## 2 · The release

As the feature doc's "The package" says: re-bundle, install one changed zip on a scratch server, the
owner's go-ahead, `--tag vocabularies-YYYY.MM.N`, `gh release create`, one link checked. Then in the
README, the "Importing costs nothing" paragraph says what arrives with the words (recordings
included, so "Recordings are made only when you play a word" goes), and "Each one is the
vocabulary's folder plus its pictures" names the recordings. The feature doc's zip sizes (~125 MB)
are updated too. Three loops are ~13 MB and three stories ~7 MB a vocabulary, so a zip comes to
~150–180 MB.
