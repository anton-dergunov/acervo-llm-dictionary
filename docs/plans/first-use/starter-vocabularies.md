# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures. They are listed in Settings ▸ Data ▸ Import. Their recordings are
made (the feature doc's "Recordings"), so far for es-MX only. Bundles carry stories and loops, a
loop with its track and script (`docs/features/export.md`, "What a bundle holds"). Their words are chosen
(`scripts/starter/showcase.yaml`), and the script that makes them, the collector and the builder that
carries them into the zips are built and checked (`--check` passes against the real laptop). What is
left is the run, the owner's curation of what it made, and one more release carrying all three. How
they are designed and made is [`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md);
the folder is [`vocabularies/`](../../../vocabularies/README.md).

Each step below is sized to be done in one go from a cold start: it names what to read, and nothing
else needs reading. A step that grows past that is split at the boundary it names. When a step is
done, its reasoning goes into the topic doc and the step leaves this list.

**The owner installs the starters once, from the release in step 2.** A rebuilt starter installs only
under another name (the feature doc, "The package"), so installing earlier means missing the
recordings, stories and loops.

## 1 · Running the stories and loops

`scripts/starter/make_showcase.py` makes them on this laptop, with nothing deployed and no account on
the owner's server: the app's own server and LexiBeat on 127.0.0.1 against a scratch directory, with the
one Google Cloud provider of `providers.local.json` (the feature doc, "Stories and loops", "How they
are made"). It is the owner's run, because it takes hours and spends the digest credits. The three
values it will not guess are the Google account, its project and LexiBeat's sample bundle:

```bash
cd <the repository>
export STARTER_EXPECT_ACCOUNT=<the digest account's email> STARTER_EXPECT_PROJECT=<its project>
export LEXIBEAT_BUNDLE_ROOT=<the pinned sample bundle's directory>      # lexibeat-production-core, v3
nice -n 15 .venv/bin/python scripts/starter/make_showcase.py --check --only es-MX   # spends nothing
nice -n 15 .venv/bin/python scripts/starter/make_showcase.py --only es-MX           # measure the first
nice -n 15 .venv/bin/python scripts/starter/make_showcase.py                        # the other nineteen
```

- **Watch it:** its own lines say what was asked for, what is running and what is whole, and it prints
  the command that reads the run's logs as `admin log --failed` does ("why something failed:"). The scratch
  directory `data/starter/showcase-run/` holds `logs/` (the server's and LexiBeat's) and `server/`
  (`jobs.log`, `model-calls.log`, `activity.log`). `admin calls` read the same way gives the time and
  calls per model.
- **Resume it:** run the same command again. What was asked for is not asked twice, and a job
  interrupted by stopping is queued again. A failed one is reported with its sentence and queued again
  only with `--retry`, which is the app's Try again. Another account or credential in the same scratch
  directory is refused.
- **Time and cost:** pictures are paced at one a minute, so 240 pictures are at least four hours, and
  a loop is ~5 minutes; roughly ten hours in all. Measure the first vocabulary before the rest: count
  the minutes, the calls (`admin calls`) and the credits spent, and say what the other nineteen will cost.
- **Curate:** the owner reads and listens to the result in the scratch server's app, or from the
  collected files. A weak one is made again with Try again (`--retry`), never edited by hand. Three loops
  are ~13 MB and three stories ~7 MB a vocabulary, so a zip comes to ~150–180 MB.
- **Collected:** a vocabulary that is whole is written to `data/starter/showcase/<id>/` (its text is
  tracked; its `media/` is ignored). `web/scripts/starter-bundle.ts` carries it into the zip.

## 2 · The release

First the recordings of the other nineteen, in the owner's terminal (a few minutes a vocabulary,
inside the free allowance; re-running carries on where it stopped):

```bash
.venv/bin/python scripts/starter/record.py run --chain vertex:Wavenet,vertex:Standard
```

Then as the feature doc's "The package" says: re-bundle, install one changed zip on a scratch server, the
owner's go-ahead, `--tag vocabularies-YYYY.MM.N`, `gh release create`, one link checked. The README's
"Importing costs nothing" paragraph then says what arrives with the words (recordings included, so
"Recordings are made only when you play a word" goes), its "Each one is the vocabulary's folder plus
its pictures" names the recordings, and the feature doc's zip sizes (~125 MB) are updated.
