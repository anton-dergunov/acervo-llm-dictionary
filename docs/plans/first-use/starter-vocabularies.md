# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures. They are listed in Settings ▸ Data ▸ Import. Their recordings are
made (the feature doc's "Recordings"), so far for es-MX only. Bundles carry stories
(`docs/features/export.md`, "What a bundle holds"). What is left is loops in bundles, the stories and
loops themselves, and one more release carrying all three. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md); the folder is
[`vocabularies/`](../../../vocabularies/README.md).

Each step below is sized to be done in one go from a cold start: it names what to read, and nothing
else needs reading. A step that grows past that is split at the boundary it names. When a step is
done, its reasoning goes into the topic doc and the step leaves this list.

**The owner installs the starters once, from the release in step 4.** A rebuilt starter installs only
under another name (the feature doc, "The package"), so installing earlier means missing the
recordings, stories and loops.

## 1 · Bundles carry loops

The same for a loop: its records and its rendered MP3, never re-rendered on import, so a server
without LexiBeat's samples can still play it. This reverses `export.md`'s "left out on purpose" for
loops: the reason there (megabytes in a text archive) gives way to starters needing them.

- **Read:** how a bundle carries a story (`docs/features/export.md`, "What a bundle holds" and
  "Import"; `services/story_import.py`); `docs/features/loops.md` §2.9 (a loop is three collections), §2.11 (MP3,
  stored untouched); `web/src/transfer.ts`.
- **Do:** as stories did: the format in `export.md`, export, then import through one route that
  writes the records and the file together, reusing the stories' shape.

## 2 · Choosing the words for the stories and loops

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

## 3 · Making the stories and loops

Made by the app's own routes and jobs, unchanged, on the owner's server, where the providers and
LexiBeat are, in an account of its own (not the owner's): the twenty installed into it headless by
the agent with `install-bundle.ts` (an import spends nothing). A one-off script reads
`showcase.yaml` and asks for each story and loop through the routes the dialogs call, with the words'
ids in that account. Then the account is exported and `starter-bundle.ts` takes the stories and loops
from the export and passes them to `bundleFiles` (`BundleContent.stories`). A `story.yaml` names its
words by word-file path under the export's directory (the vocabulary's name as a slug), so the
builder rewrites that directory to the starter's (`es/`).

- **Read:** step 2's file; `docs/operations/deployment.md` "Installing the starter vocabularies";
  the routes in `stories.md` and `loops.md` §2.10 (a render is an operation).
- **Hand to the owner:** the run (jobs for hours; `admin jobs` to watch it). Stories are measured on
  the first vocabulary before the rest are asked for.
- **Curate:** the owner reads and listens to the result; a weak one is made again with the app's
  Try again, never edited by hand. Three loops are ~13 MB and three stories ~7 MB a vocabulary, so a
  zip comes to ~150–180 MB.

## 4 · The release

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
