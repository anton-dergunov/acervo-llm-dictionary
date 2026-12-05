# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures. They are listed in Settings ▸ Data ▸ Import. Their recordings are
made (the feature doc's "Recordings"), so far for es-MX only. Bundles carry stories and loops, a
loop with its track and script (`docs/features/export.md`, "What a bundle holds"). The stories and
loops of all twenty are made and collected in `data/starter/showcase/` (their text is tracked), and
their text is reviewed, with the corrections listed for all twenty. A loop line no longer falls to
the plain voice when the directed voices are out of allowance (`docs/features/loops.md` §2.3–2.4),
so the loops can be rendered again. What is left is making the corrections and the owner's review,
rendering the other loops again, and one more release carrying all of it. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md); the folder is
[`vocabularies/`](../../../vocabularies/README.md).

Each step below is sized to be done in one go from a cold start: it names what to read, and nothing
else needs reading. A step that grows past that is split at the boundary it names. When a step is
done, its reasoning goes into the topic doc and the step leaves this list.

**The owner installs the starters once, from the release in step 3.** A rebuilt starter installs only
under another name (the feature doc, "The package"), so installing earlier means missing the
recordings, stories and loops.

## 1 · The corrections, made and heard

Every vocabulary's story and loop text has been reviewed against the bar in the feature doc
("Corrections"), and `scripts/starter/revisions.yaml` holds the corrections for all twenty (Russian's
are already made; two more were added from the owner's review of them). With the server deployed
from a commit that has the take wait (`./deploy.sh`), the owner runs `make_showcase.py --revise` for
all of them in their own terminal, with the flags of the earlier runs: re-running resumes, one
re-read part is ~1 minute and a re-rendered loop ~5 (more where its takes wait for the voices'
allowance), so it is some hours. Its report is the list to check by ear, and each vocabulary's whole text, the corrected
lines marked with why, is `data/starter/showcase-run/<id>-review.md` (ignored; the Russian one is
the shape the owner asked for). The owner then reviews; what they still find goes into
`revisions.yaml` and is run again.

What the text cannot fix is left: a few pictures disagree with their story in details (a gift box
holding a large cake, a bumblebee doing a honeybee's dance), and in Greek and Turkish the taught
"cake" is a plain loaf cake (κέικ, kek) while the wedding pictures show a tiered one. Two story
titles are off (Arabic "Iftar in Mecca", Vietnamese "The service dog"); a title is not revisable.

## 2 · The loops' voices

Every starter loop `--revise` did not render again is rendered again in its own style and seed
(`POST /loops/{id}/music {family, seed}`, one at a time, as `--revise` does; it needs a
`make_showcase.py` option that re-renders without a correction) and collected again, so none keeps
the plain voice of the first run. A loop's lines are never written again here: the stored script is
what is said.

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
