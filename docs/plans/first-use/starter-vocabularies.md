# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures. They are listed in Settings ▸ Data ▸ Import. Their recordings are
made (the feature doc's "Recordings"), so far for es-MX only. Bundles carry stories and loops, a
loop with its track and script (`docs/features/export.md`, "What a bundle holds"). The stories and
loops of all twenty are made and collected in `data/starter/showcase/` (their text is tracked), and
the Russian ones are corrected. What is left is correcting the other nineteen, the owner's review,
and one more release carrying all of it. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md); the folder is
[`vocabularies/`](../../../vocabularies/README.md).

Each step below is sized to be done in one go from a cold start: it names what to read, and nothing
else needs reading. A step that grows past that is split at the boundary it names. When a step is
done, its reasoning goes into the topic doc and the step leaves this list.

**The owner installs the starters once, from the release in step 3.** A rebuilt starter installs only
under another name (the feature doc, "The package"), so installing earlier means missing the
recordings, stories and loops.

## 1 · Hand-correcting the text

The owner reviews every vocabulary after this step, so what an agent can correct is corrected first,
**in all twenty**: the owner will re-record anything that needs it. A story's or loop's text is
spoken, so a correction is re-recorded through the app, never edited into the JSON.

**The bar is an error, not a preference**: wrong grammar (a form the language does not use there),
a wrong fact or remark (a "false friend" that is none), a line that contradicts itself or its
neighbour, a translation that says something else, a word forced in so the sentence is unnatural. A
sentence that is merely plain stays. A language that is the owner's (es, en, ru) is still corrected:
their review comes after.

**How to correct, from the Russian ones** (`scripts/starter/revisions.yaml`, `ru`, with their `why`).
The owner allows any line, remark, beat or passage to be rewritten whole, for the most natural
speech. A `to` keeps the word the item teaches, **in its dictionary form where the language says it
naturally**: «Ребёнок счастливый» (a long form as a predicate) became «Утром Миша — счастливый
мальчик», not «счастлив», which hides the word. A story part must still match its picture (keep the
scene, rewrite the sentences), and a loop keeps its structure (the same items, 1–3 lines a beat, a
translation on every example and beat line, the remark's kind). A translation is its own entry, and a
`from` is a whole sentence or line.

The tools are built: `PUT /stories/{id}/parts/{part}`, `PUT /loops/{id}/script` and `make_showcase.py
--revise` (the feature doc, "How they are made"). What is left is **the review of the other nineteen**,
a session of its own: read every story part and loop script (lines, remarks, intro, outro,
translations) of every vocabulary in `data/starter/showcase/*/showcase.json` but `ru`, one subagent per
few languages, each returning `{from, to, why}` revisions; check each proposal before it goes into
`revisions.yaml` (a dry run of the file against the collected JSON finds a `from` that matches
nothing). Then the owner runs `--revise` for all (one re-recorded part is ~1 minute, a re-rendered loop
~5), and the reasons go to the owner as the list to check by ear. A pattern that recurs across
languages (a word forced in its dictionary form) is noted in `docs/plans/issues.md` against the
writer's prompt, not fixed here.

## 2 · The loops' voices

About a third of the starters' loop lines were read by a plain voice, because a render's takes outrun
the Gemini voices' per-minute quota (`docs/plans/issues.md`). Once that is fixed, every starter loop
is rendered again in its own style and seed (`POST /loops/{id}/music {family, seed}`, one at a time,
as `--revise` does; it needs a `make_showcase.py` option that re-renders without a correction) and
collected again. Russian's "How do you feel?" holds its first corrected render, so it is one of them.
A loop's lines are never written again here: the stored script, corrected or not, is what is said.

## 3 · The release

First the recordings of the other nineteen, in the owner's terminal (a few minutes a vocabulary,
inside the free allowance; re-running carries on where it stopped):

```bash
.venv/bin/python scripts/starter/record.py run --chain vertex:Wavenet,vertex:Standard
```

Then as the feature doc's "The package" says: re-bundle, install one changed zip on a scratch server, the
owner's go-ahead, `--tag vocabularies-YYYY.MM.N`, `gh release create`, one link checked. The README's
"Importing costs nothing" paragraph then says what arrives with the words (recordings included, so
"Recordings are made only when you play a word" goes), its "Each one is the vocabulary's folder plus
its pictures" names the recordings, and the feature doc's zip sizes (~125 MB) are updated. Three loops
are ~13 MB and three stories ~7 MB a vocabulary, so a zip comes to ~150–180 MB.
