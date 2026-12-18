# Importing a bundle in one go

**Status:** in progress, wanted soon: installing the starters is the first thing a new person does.

**The goal:** a bundle crosses to the server once and is imported in one step, whole or not at all.
The target for a starter (~500 words, ~500 pictures, ~1,350 recordings, 3 stories, 3 loops,
~170 MB) is **20–30 seconds beyond the upload** on the owner's NAS, whatever the account already
holds.

## What is slow now

Measured on 2026-12-06, installing the twenty starters into an empty account on the NAS
(`install-bundle.ts`, which runs the same `importThroughServer` as Settings ▸ Data ▸ Import):

- **138 s for the first starter (ar, 163 MB), ~225 s by the fifteenth** (pt-BR 174 MB, ru 170 MB).
- **About 2,400 requests per starter, one at a time**: one `saveArticle` per word, one upload per
  picture (`attachImage`) and per recording (`restorePronunciation`), one per story and loop
  (`POST /stories/import`, `/loops/import`), and a pull after every 20 restores
  (`RESTORED_PER_PULL`). The client waits for each answer before sending the next.
- **The network is not the cost.** A round trip to the NAS over the tailnet is 6–30 ms; each request
  costs 60–120 ms, mostly the server's per-request work.
- **Something grows with the account**: starters of nearly the same size took 60% longer once the
  account held fourteen more vocabularies. A likely cause is the client re-reading the whole replica
  for every word it checks for "already held"; the new path builds that index once.
- **A dropped connection leaves half a vocabulary.**

## The design

**The client reads the bundle and decides; the server builds the records with the code that saves a
word, and writes everything in one transaction.** `yaml.ts` stays the only place YAML is understood,
and the decisions an import makes stay in `transfer.ts` (target vocabulary, words already held,
re-minted ids, `aside`, which stories and loops arrive whole). They become **one plan** instead of
2,400 writes.

The client does not build the records. `save_article` (`services/articles.py`) turns a parsed draft
into records, including the suppressed picture and "No picture" rows an import needs. A second copy
of that in TypeScript would have to be kept in step forever, so the server builds an import's records
with the same builder, split out of `save_article`.

1. **Upload, once.** `PUT /imports` with the zip itself as the body: the file the person picked,
   streamed by the browser, never re-zipped. The server streams it to a temporary file beside the
   media and answers an import id. A new upload by the same owner replaces one not yet applied. The
   upload's progress is the bar the person sees, then "Adding the words…".
2. **Plan, on the device.** `importPlan` builds:
   - the new vocabularies and topics as records, as today;
   - **one draft per word**, the JSON `/articles` takes today, with lexeme and sense ids minted on the
     device and listed as `minted`;
   - for each picture, recording, narration passage and track, its path inside the zip and what it
     belongs to.

   "Already held" is asked of the replica once, at plan time, and one import at a time stays the rule.
3. **Apply, in one step.** `POST /imports/{id}` with the plan:
   1. The server builds every word's records with `save_article`'s builder.
   2. It checks each file the plan names, as today: a picture is decoded before it is believed, audio
      must read as audio, a narration's passages must join back to their text.
   3. It writes the files under their digest names.
   4. It merges **every record in one transaction** (`graph.merge_graph`, `enqueue=None`).
   5. If anything fails, it removes the files it wrote and nothing is left behind. **An import lands
      whole or not at all.**
4. **One pull** brings the result into the replica.

A lone word file skips the upload and sends a plan that names no files.

**What stays as it is:** an import spends nothing and queues no job; a word already held is skipped
and listed; a story or loop already held is skipped; story narration is always put back; ids are
re-minted. The server still never parses YAML or a bundle's layout: it reads files at the paths it
was given.

**What goes**, so that import has one path: the per-item import uses of `attachImage` (restoring with
`drawnBy`; choosing a picture by hand stays), `restorePronunciation` (import is its only caller),
`POST /stories/import` and `POST /loops/import` with their base64 bodies, and `RESTORED_PER_PULL`.
Their checks move into the apply step.

**Failures** each get a sentence in `admin log` ([`../architecture/observability.md`](../architecture/observability.md)):
- an upload that stops partway;
- a path that is missing or named twice;
- a file that does not decode;
- an apply that fails and is rolled back;
- a temporary file left by a server restart (removed at startup, with an activity line).

## Steps

- [x] **Server.** `services/bundle_import.py` with `PUT /imports` and `POST /imports[/{id}]`, built on
  `articles.article_changes` (split out of `save_article`), `pronunciations.place_clip`/`clip_row`,
  and `story_import.story_changes`/`loop_import.loop_changes` (now row builders over bundle files).
  The old per-item routes are gone. Tests: `tests/unit/server/test_bundle_import.py`, with the story,
  loop and recording ones ported.

  What the server expects of the client:
  - `PUT /imports`, the zip as the raw body, answers `201 {importId}`.
  - `POST /imports/{importId}` takes `{schemaVersion, deviceId, vocabularies, topics, words, recordings,
    stories, loops}` and answers `{words, pictures, recordings, stories, loops, files}`.
  - `POST /imports` takes the same plan when it names no file.
  - `vocabularies` and `topics` are full records, the new ones only.
  - Each word is `{draft, minted, vocabularyId, pictures: [{senseId, path, drawnBy}]}`. `draft.id` and
    every sense and example id are minted on the device and listed in `minted`.
  - A recording is `{targetKind: lexeme|sense|example|attestation, targetId, path, text, providerId,
    modelId, voice, emotion}`. It may only target a record the same plan brings.
  - Stories and loops are today's bodies, with each file given as its path in the zip.
  - `/articles` no longer takes `imported`.
- [x] **Client.** `importPlan` in `transfer.ts`, the upload with progress (`uploadImport`, through
  `XMLHttpRequest`), `applyImport`, one pull, and the panel's two stages, all in `importRun.ts` with
  the upload injected (the installer sends with `fetch`). The client's calls to the old routes are gone.
  Checked against the commit before the server step (`516ae88b`): the Arabic starter imported into
  two laptop servers, old code into one and new into the other, gives the same graph in every table
  with ids resolved to content, the same media bytes, the same loop scripts and no job on either; a
  second import skips all 507 words on both. On the laptop the old import took 27 s, the new 11 s
  (the apply 10.9 s of it). `export.md` ("Import"), `sync.md`, `articles.md` ("Saving") and the
  installer's paragraph in `deployment.md` describe it.
- [ ] **Measure** on a throwaway server on the NAS (its own data directory, never the live database):
  one starter into an empty account and into one holding fifteen. The numbers go in
  `docs/architecture/performance.md`.

