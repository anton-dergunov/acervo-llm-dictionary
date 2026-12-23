# Fill a meaning in once, and drop `suppressed`

**Status:** not started. One session.

**The rule.** The server fills a meaning in once, when it is created. After that only the owner changes it: a picture or a clip is there or it
is not, and either way they can ask for another or leave it.

## Why the flag exists

`suppressed` on an image prompt means "nothing may draw here by itself". It dates from a nightly sweep that looked for meanings without a
picture. The sweep is gone, but enrichment still works the same way: it runs again when a meaning is added to a word, and does whatever the
**whole word** lacks (`work/enrich.py`: `_unbriefed`, `_drawable`). Without the flag:

- a picture the owner removed would be drawn again the next time they add a meaning to that word;
- an imported word would be drawn, and paid for, the first time they add a meaning to it. That is why an import writes a bare "No picture"
  record for every meaning without one (`NO_PICTURE` in `services/articles.py`).

## What to build

1. **An `enrich` job names the meanings to fill in**, the ones the save created, and its steps work on those alone. `repository/graph.py` already
   knows which meanings arrived (`_merged`); it keeps only their word.
2. **Two saves of one word add up.** A queued job takes on the new meanings, and one that is running hands them to the job that follows it (`rerun`).
3. **Remove `suppressed`** from the table, the record, the checks and both clients, with the `NO_PICTURE` records and everything that reads them.
   "No picture here" clears the picture and keeps the brief.
4. **A brief the writer refuses** keeps its `failureReason` and shows it, with Change… but no Try again: there is nothing to draw from.

It also closes a gap: a meaning added to a word already searched gets no automatic clip today, because `clipsSearchedAt` is one mark for the
whole word.

## To settle first

- **Try again** should ask for the same meanings as the job that failed.
- **`backfill`** finds words by what they lack, which would now include every imported word. Drop it for enrichment, or have it name its words?
- **`clipsSearchedAt`** may have no reader left once a job names its meanings. If so, remove it in the same change.

## Cost

A schema change: a throwaway converter (`scripts/throwaway/`), which drops the column and tombstones the bare "No picture" records, a new
`SCHEMA_VERSION` and `LOCAL_SCHEMA_VERSION`, and `./deploy.sh --transition`. Bundles never carried the field, so they need no change.

**Done when** a test shows each of these: a removed picture stays removed after a meaning is added; the added meaning gets its picture and clip;
an imported word spends nothing when a meaning is added, except on that meaning.

Read first: [`../features/sense-images.md`](../features/sense-images.md) §04 and §09, [`../features/export.md`](../features/export.md) "Import",
[`../architecture/jobs.md`](../architecture/jobs.md).
