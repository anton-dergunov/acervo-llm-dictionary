# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures, and listed in Settings ▸ Data ▸ Import. Everything for the next
release is made: the recordings of all twenty, and their stories and loops, collected in
`data/starter/showcase/`, every loop rendered again in directed voices and every text correction
made. What is left is reading six story parts again, the owner's listening, and the release. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md).

**The owner installs the starters once, from the release in step 2.** A rebuilt starter installs only
under another name (the feature doc, "The package").

The runs below go in the owner's terminal, with the exports of the earlier runs
(`STARTER_EXPECT_ACCOUNT`, `STARTER_EXPECT_PROJECT`, `LEXIBEAT_BUNDLE_ROOT`). They start their own
server and LexiBeat from this checkout, so nothing needs deploying first. Re-running resumes.

## 1 · The corrections, made and heard

`--revise` has made every correction of `scripts/starter/revisions.yaml` for all twenty (2026-12-06),
and the checks below pass but one. Each vocabulary's whole text, with the corrected lines marked and
the reason, is `data/starter/showcase-run/<id>-review.md` (ignored).

**What is left:** three stories have a passage read in Wavenet and one a passage reading its direction
aloud. Read them again:

```bash
caffeinate -i nice -n 15 .venv/bin/python scripts/starter/make_showcase.py \
  --reread "id-ID:A dog at the wedding:1,2,3" --reread "id-ID:The rice terraces of Bali:4" \
  --reread "nl-NL:Why bees dance:2,3"
```

It ends by naming any part still read badly (the quota can run out again), with its `--reread`.

**Checked before the release** (each a few lines of Python over ignored files, read-only):

- every `to` of `revisions.yaml` is in `data/starter/showcase/<id>/showcase.json` and no `from` is
  left (compare the decoded strings, not `json.dumps` text, which escapes quotes) — 634 of 634;
- every story and loop job named in `data/starter/showcase-run/showcase-made.json` is `done` in the
  scratch database (`showcase-run/server/acervo.db`, table `jobs`) — 120 of 120;
- every `pronounce-take outcome` line of the run in `showcase-run/server/model-calls.log*` names a
  directed voice (`order=expressive`), none a plain one — all of them;
- `--render-again` would render no loop (every held loop job is a done change of music since
  `VOICES_WAIT`) — none;
- no held story part's latest reading has a passage in a plain voice or one kept saying more
  (`narration_faults` over the call log, which `make_showcase.py` now prints at the end of every run)
  — the parts above.

**For the ear**, as the owner listens to all twenty (step 2): four loop takes said their direction
twice and were kept, as `loops.md` §2.4 allows, and the take cache gives them to every render again
(es-MX's loop with *llegar*; pt-BR "At the table", *eat*; ar "How do you feel?", *to smile*; nl-NL
"How do you feel?", *angry*); ja-JP "Urashima Tarō" part 1 was heard saying more, likely a drawn-out
むかーしむかし; seven Hindi loop lines went unchecked, because Whisper hears Hindi in Arabic script.

## 2 · The release

As the feature doc's "The package" says, except that the owner listens to all twenty first, on the
tablet: re-bundle; install the zips into a listening account on the owner's server (`./deploy.sh
--create-account`, then `install-bundle.ts`, `docs/operations/deployment.md`), since a starter
installed into the owner's own account cannot be replaced by a later release; fix what is heard; the
owner's go-ahead, `--tag vocabularies-YYYY.MM.N`, `gh release create`, one link checked. Then in the
README, the "Importing costs nothing" paragraph says what arrives with the words (recordings
included, so "Recordings are made only when you play a word" goes), and "Each one is the
vocabulary's folder plus its pictures" names the recordings. The feature doc's zip sizes (~125 MB)
are updated too. Three loops are ~13 MB and three stories ~7 MB a vocabulary, so a zip comes to
~150–180 MB.
