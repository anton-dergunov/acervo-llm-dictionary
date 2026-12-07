# Importing a bundle in one go

**Status:** open, wanted soon: installing the starters is the first thing a new person does.

**The goal:** a bundle is copied to the server once and imported in one step. Beyond the time the
copy takes, a starter (~500 words, ~500 pictures, ~1,350 recordings, 3 stories, 3 loops, ~170 MB)
takes **20–30 seconds at most**, on the owner's NAS, whatever the account already holds. Today it
takes 2½–4 minutes over a fast link, which is an order of magnitude more.

## What is slow now

Measured on 2026-12-06, installing the twenty starters into an empty account on the NAS
(`install-bundle.ts`, which runs the same `importThroughServer` as Settings ▸ Data ▸ Import):

- **138 s for the first starter (ar, 163 MB), ~225 s by the fifteenth** (pt-BR 174 MB, ru 170 MB).
- **About 2,400 requests per starter, one at a time**: one `saveArticle` per word, one upload per
  picture (`attachImage`) and per recording (`restorePronunciation`), one per story and loop
  (`POST /stories/import`, `/loops/import`), and a pull after every 20 restores
  (`RESTORED_PER_PULL`). The client waits for each answer before sending the next.
- **The network is not the cost.** A round trip to the NAS over the tailnet is 6–30 ms, and the NAS
  was mostly idle during the import (load 1.2 on 4 cores; pictures are kept byte for byte,
  `as_master`). Each request costs 60–120 ms, mostly the server's per-request work: reading the
  word's records, one SQLite transaction and its sync on the NAS disk, and the answer the client
  merges.
- **Something grows with the account.** Starters of nearly the same size took 60% longer once the
  account held fourteen more vocabularies. Not yet found: it could be the server's per-write reads,
  the client's merges, or its pulls. The step at the end of this plan finds it, whether or not the
  new design hides it.

## The design

**The client reads the bundle and decides; the server receives everything at once and writes it in
one transaction.** The work splits where it does today: `yaml.ts` stays the only place YAML is
understood (`parseArticle`, `upgradeBundle`, `readBundle`), and the decisions an import makes stay in
`transfer.ts` (target vocabulary, words already held, re-minted ids, `aside`, "No picture" records,
which stories and loops arrive whole). What changes is that those decisions become **one plan** sent
once, instead of 2,400 writes.

1. **Plan, on the device.** `importBundle` builds every record it would have saved: vocabularies,
   topics, lexemes, senses, examples, the suppressed picture records, and the story and loop rows. It
   also builds a list of files: for each picture, recording, narration passage and track, the path
   inside the zip and what it belongs to (a sense with `drawnBy`, a pronunciation with who recorded
   it, a story part's passage, a loop's track). The ids are minted or derived here, as now.
   "Already held" is asked of the replica once, at plan time, and one import at a time stays the rule.
2. **Upload, once.** Two requests. `POST /imports` with the plan (JSON, a few MB) answers an import
   id, after checking everything that needs no file: the records against the graph's validation, the
   target vocabulary, and that every file path is named once. Then `PUT /imports/{id}/bundle` with the
   **zip itself as the body**: the file the person picked, streamed from disk by the browser, never
   read into memory or re-zipped. The server streams it to a temporary file beside the media, so a
   170 MB upload costs it no memory. Not one multipart request: the plan is checked before anyone
   waits for 170 MB to upload. Not chunks yet: a dropped upload starts again, which a starter
   survives. The upload's progress is the bar the person sees (XHR upload progress), then "Adding the
   words…".
3. **Apply, in one step.** The server opens the zip, reads only the paths the plan names, and checks
   each file as today: a picture is decoded before it is believed, audio must read as audio, a
   narration's passages must join back to their text. Checks run on all cores, since 500 picture
   decodes are the largest CPU cost left. It writes the files under their digest names, then merges
   **every record in one transaction** (`graph.merge_graph`, `enqueue=None`, saved as `imported`), with
   one revision range for the lot. If anything fails, it removes the files it wrote and nothing is
   left behind, as `story_import` does for one story today. **An import lands whole or not at all**,
   which it does not now: a dropped connection today leaves half a vocabulary.
4. **One pull** brings the result into the replica. A merge validates only the records it receives,
   so ~10,000 incoming records are a single merge of a few seconds.

**What stays as it is:** an import spends nothing and queues no job; a word already held is skipped
and listed; a story or loop already held is skipped; story narration is always put back; ids are
re-minted. The server still never parses YAML or a bundle's layout: it reads files at the paths it was
given.

**What goes**, so that import has one path: the per-item import uses of `attachImage` (restoring with
`drawnBy`; choosing a picture by hand stays), `restorePronunciation` (import is its only caller), `POST /stories/import` and
`POST /loops/import` with their base64 bodies, and `RESTORED_PER_PULL`. Their checks move into the
apply step. `install-bundle.ts` uses the new path unchanged, since it calls `importThroughServer`.

**Failures** each get a sentence in `admin log` ([`../architecture/observability.md`](../architecture/observability.md)): an upload that stops partway,
a zip whose files do not match the plan, a file that does not decode, an apply that fails and is rolled
back, and a temporary file left by a server restart (removed at startup, with an activity line).

## Steps

1. **Measure where the time goes today.** Before building: time one starter's import into an empty
   scratch account and into one holding fifteen starters, on a laptop server and on the NAS. Split it
   into client parse, requests and pulls, and time the server's handler per request. This explains
   the growth, and gives the baseline the new path is judged against. Write the numbers in
   `docs/architecture/performance.md`.
2. **Build the plan builder** in `transfer.ts` from today's `importBundle`, as pure code over the
   replica, tested against the starters: the plan's records equal what today's import writes, ids
   aside.
3. **Build `POST /imports`, `PUT /imports/{id}/bundle` and the apply** (`services/bundle_import.py`,
   reusing the checks of `images.as_master`, `pronunciations` and `story_import`/`loop_import`), with
   in-process server tests for whole/rolled-back imports and for each refusal.
4. **Switch `importThroughServer` to it**, delete the old per-item routes, update `docs/features/export.md`
   ("Import"), `docs/architecture/performance.md` and `sync.md` where it describes writes.
5. **Measure again** with the same runs as step 1. The target: ≤ 30 s beyond the upload for one starter
   on the NAS, the same into a full account, and twenty starters in roughly the time it takes to
   copy 3.4 GB.
