# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures. What is left is reaching them from the app, and recordings, stories
and loops in them, shipped in one more release. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md); the folder is
[`vocabularies/`](../../../vocabularies/README.md).

Each step below is sized to be done in one go from a cold start: it names what to read, and nothing
else needs reading. A step that grows past that is split at the boundary it names. When a step is
done, its reasoning goes into the topic doc and the step leaves this list.

**The owner installs the starters once, from the release in step 7.** A rebuilt starter installs only
under another name (the feature doc, "The package"), so installing earlier means missing the
recordings, stories and loops.

## 1 · The starters listed in Import

Settings ▸ Data ▸ Import lists the twenty starters, each with a link to its zip on the release. The
person taps one, the zip downloads, and they choose it in the same panel: the one import, with no new
route. A link works where a script's fetch does not: github.com's redirect to the asset carries no
CORS header, so the app cannot fetch the zip itself, and that is why there is no in-app download.

- **Read:** `docs/features/export.md` "Import"; `web/src/settings/TransferPanel.tsx`;
  `vocabularies/catalogue.json` (its `tag` and each `file` make the URL, as
  `web/scripts/starter-bundle.ts` `writeTable` does); `settings/kit.tsx` for the parts.
- **Do:** the list in `design/ui-prototype/` first, shot at 834×1112; then the panel, the catalogue
  imported into the web build (no network call to show the list), the starter of the language of the
  vocabulary chosen first. Update the README's "Installing one" and `deployment.md` "Installing the
  starter vocabularies".
- **Done when:** a screenshot shows the list, the link answers (`curl -sIL`), and `npm run test` and
  `build` pass.

## 2 · Recordings, made by a laptop script

Every headword and example recorded once in the target language with a clear voice, and carried in
the zip as any export carries recordings (`audio/<dir>/<name>/clips.yaml`). Made by a one-off laptop
script straight from the builder's files, with no account and no install: it calls the pronunciation
pipeline package with a provider from the gitignored `providers.local.json`, as
`scripts/generate_images.py` does. An import never records anything.

- **Read:** `docs/features/pronunciation.md` "A recording is a record", "What a recording is stored
  as", "Accent, and which voice reads first"; `web/src/transfer.ts` `pronunciationsIn` (the
  `clips.yaml` entry: file, target, text, lang, emotion, providerId, modelId, voice);
  `web/scripts/starter-bundle.ts`.
- **Do:** `scripts/starter/record.py`, writing Opus files and `clips.yaml` under an ignored folder,
  one vocabulary per run, skipping what exists; `starter-bundle.ts` adds them to the zip (not to the
  tracked `vocabularies/<id>/`: audio lives in the release, never in Git, being per language and
  regenerable). Voice by the vocabulary's `region`; check which variety the Vietnamese voices speak,
  since `region` cannot say Hanoi. Try it on one vocabulary and install that zip on a scratch server
  (the release procedure in the feature doc).
- **Hand to the owner:** the run over all twenty, in their terminal (about 30,000 clips, ~1.3M
  characters, inside WaveNet's free 4M a month). Rates measured before: a headword 5.7 KB, an example
  34 KB, so +20–37 MB a zip.

## 3 · Bundles carry stories

A story moves between servers in a bundle: its record, parts, pictures and narration, as files a
person can read beside the words it was made from. Useful beyond starters. An import writes a finished
story and queues no job, like every import.

- **Read:** `docs/features/export.md` "What a bundle holds" and "Import"; `docs/features/stories.md`
  "Read aloud in one voice, one file to a passage" (how parts and passages are stored);
  `docs/architecture/data-model.md` "Things made from words"; `web/src/transfer.ts`,
  `web/src/importRun.ts`.
- **Do:** the format in `export.md` first, then export, then import (a story's words are found by the
  bundle's word files, the ids re-minted). If it outgrows one go, split there: export and format,
  then import. `transfer.ts`'s `upgradeBundle` covers an older bundle only if the change is an easy
  adaptation.

## 4 · Bundles carry loops

The same for a loop: its records and its rendered MP3, never re-rendered on import, so a server
without LexiBeat's samples can still play it. This reverses `export.md`'s "left out on purpose" for
loops: the reason there (megabytes in a text archive) gives way to starters needing them.

- **Read:** step 3's result; `docs/features/loops.md` §2.9 (a loop is three collections), §2.11 (MP3,
  stored untouched); `web/src/transfer.ts`.
- **Do:** as step 3, reusing its shape.

## 5 · Choosing the words for the stories and loops

Three stories and three loops per starter, made to show the starter at its best, so their words are
chosen by us and not drawn by the app. Everything else is the app's own: the words go in exactly as
a person's selection would.

- **Read:** `docs/features/stories.md` "Asked for by a route, made by a job" (one to eight words, the
  kinds in `config/story-types.yaml`, the picture styles); `loops.md` §2.12 (words come from what you
  are looking at) and §2.19 (formats); the vocabulary's words under `vocabularies/<id>/` and their
  topics in `scripts/starter/concepts.yaml`.
- **Do:** one file, `scripts/starter/showcase.yaml`, holding for each vocabulary its six selections:
  the words by lemma and, as the dialogs ask, a story's kind, parts and picture style, and a loop's
  format. Words that hold together (one scene or topic, words with pictures, a mix of nouns, verbs
  and adjectives), no word in two selections of one vocabulary, and the same six scenes across the
  twenty where the languages allow, so they can be compared. Drafted by the agent, settled with the
  owner on a few languages they read (es, en, ru) before the rest are filled in the same way.

## 6 · Making the stories and loops

Made by the app's own routes and jobs, unchanged, on the owner's server, where the providers and
LexiBeat are, in an account of its own (not the owner's): the twenty installed into it headless by
the agent with `install-bundle.ts` (an import spends nothing). A one-off script reads
`showcase.yaml` and asks for each story and loop through the routes the dialogs call, with the words'
ids in that account. Then the account is exported and `starter-bundle.ts` takes the stories and loops
from the export.

- **Read:** step 5's file; `docs/operations/deployment.md` "Installing the starter vocabularies";
  the routes in `stories.md` and `loops.md` §2.10 (a render is an operation).
- **Hand to the owner:** the run (jobs for hours; `admin jobs` to watch it). Stories are measured on
  the first vocabulary before the rest are asked for.
- **Curate:** the owner reads and listens to the result; a weak one is made again with the app's
  Try again, never edited by hand. Three loops are ~13 MB and three stories ~7 MB a vocabulary, so a
  zip comes to ~150–180 MB.

## 7 · The release

As the feature doc's "The package" says: re-bundle, install one changed zip on a scratch server, the
owner's go-ahead, `--tag vocabularies-YYYY.MM.N`, `gh release create`, one link checked. The README's
"Importing costs nothing" paragraph then says what arrives with the words.
