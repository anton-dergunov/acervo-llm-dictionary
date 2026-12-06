# Writer faults: making the story and loop writers' prompts hold on Flash-Lite

**Status: measured; adoption open.** Apparatus and results: `experiments/writer-faults/`. This document holds the
design and the steps still open. It leaves when the prompts are adopted, with its reasoning folded
into `docs/features/stories.md` and `docs/features/loops.md`.

## The question

The starters' text review (Dec 2026) corrected 634 lines of the stories and loops that Flash-Lite
wrote for twenty languages (`scripts/starter/revisions.yaml`). Most of those corrections are the same
few faults, in most languages (`docs/plans/issues.md`):

- a story loop that is a list of "I am ADJ" lines with no cause between them;
- a title that names nothing in the story, and a frame that misdescribes the words;
- a remark forced into a kind it does not fit;
- a taught word left in its dictionary form where the grammar needs another, or put on the wrong
  subject;
- a verb without what it is about;
- endings that do not land, and morals that follow from nothing;
- a narrator who appears only in the last part;
- the wrong variety, and collocations calqued from the English gloss;
- an item taught in another sense than the one meant. The loop writer is told only `headword — gloss`,
  never the sense.

Can the prompts, plus the sense sent to the loop writer, cut these faults on the production models,
`gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`? The gain must hold on languages and word sets the
prompts were not tuned on.

## Method

- **Inputs.** Each prompt is built by the app's own code, from the starters' words as the showcase
  server holds them. There are three splits, fixed before any prompt work:
  - **dev**: six languages on the showcase selections (ru, es-MX, en-US, ko-KR, zh-CN, ar);
  - **held-out A**: the other fourteen languages on the same selections;
  - **held-out B (fresh)**: new selections in all twenty languages, one mystery story and one 12-word
    story loop, from concepts every starter has.
- **Faults, not preferences.** A judge lists only errors, at the same bar as the review: "an error, not
  a preference". Each fault is in a closed category named after the faults above. Judging one output
  at a time, rather than comparing pairs, avoids the failure `compose-lesson-line/` found: pairwise
  judging could not resolve differences of this size.
- **A judge that has earned it.** Gemini 3.1 Pro judges on Vertex Flex (Argon could not run on the
  only project with credits). Before any prompt round, it judges the 95 texts the review already
  corrected. Its recall of those corrections, and the
  precision of what it adds, must clear a gate (recall ≥ 0.6, precision ≥ 0.7). Two samples of one
  prompt, judged alike, give the noise floor that every difference is read against.
- **Headline.** Faults per output, by writer and category, with a paired bootstrap over inputs. Two
  measures must not drop: first-attempt usability (the reply parses, every word is used) and the parts
  staying within their limits.
- **Rounds.** At most four, on dev, on 3.5 Flash-Lite. One round measures the sense on and off, so the
  LexiBeat change earns its place on its own.
- **Final.** The planned held-out A+B final on two Flash-Lite models was replaced by a smaller run
  that also asks whether the model matters more than the prompt: the baseline against v4 on held-out B
  (one story and one loop in each language), one sample, on 3.5 Flash-Lite, 3.8 Flash and 3.1 Pro.
  It is judged by Claude Sonnet 5.5 on the subscription, and the judge reports language faults
  apart from craft faults.

## Steps

- [x] 1. Dataset: production-exact prompts, the baseline outputs (Russian left out), splits, `fresh.yaml`
- [x] 2. Generation harness: the free key, and the laptop's `vertex` row for Flash and Pro
- [x] 3. Judges: Gemini on Vertex (`judge.py`), Claude through `claude -p` (`judge_claude.py`)
- [x] 4. Calibration gate on the reviewed outputs (Pro v2 0.68; Sonnet matches Pro on 20 of them)
- [x] 5. Prompt rounds on dev: v1, v2, v3; v4 built from them
- [x] 6. Final: baseline against v4, three generators, held-out B
- [x] 7. Write-up in `experiments/writer-faults/README.md`; the user-facing note in `docs/features/stories.md`,
  `docs/features/loops.md` and `docs/providers.md`
- [ ] 8. Adoption, the owner's decision (below)

## Results (detail in the experiment's README)

- **The model is the lever.**
  - 3.8 Flash makes about half of 3.5 Flash-Lite's faults, language and craft alike, in every
    language (story 5.6 → 2.6, loop 3.5 → 1.7).
  - 3.1 Pro makes a little fewer than Flash (2.2, 1.4).
  - Flash and Pro never failed the loop contract; Flash-Lite failed it on 5 of 20.
- **Prompts do not move the stories.** v1 and v2 share a story prompt, and their dev scores differ as
  much as any arm from the baseline.
- **Prompts fixed the loop craft faults on the showcase selections**: frame, title, remark kind, and the
  "I am ADJ" lists. On fresh words these were already rare.
- **v4 against the baseline is within the noise on all three generators.**
  - Flash-Lite: story −0.50, loop −0.11.
  - Flash: 0.00, +0.20.
  - Pro: −0.30, −0.15.

  So v4 does not hurt a stronger model, and it buys nothing measurable on held-out words.
- **Spend.** Vertex $26.72 of the $30–35 aim: calibration $10, dev round $9, generation $8.36. Sonnet:
  277 requests on the subscription, about 1.7M tokens.

## Adoption (open; the owner decides)

Recommendation:

- **Story prompt: keep the baseline.** No story arm beat it on any model.
- **LexiBeat: adopt only the mechanical, correctness-shaped parts.** They need a LexiBeat release and a
  re-pin, and Acervo sends the sense:
  - `{{beats}}`: say how many beats a story loop takes, which fixes Flash-Lite's commonest unusable
    reply;
  - describe only the remark kinds a format offers;
  - `Item.sense`: the word's sense beside its gloss, for words with two senses such as Korean 다리.

  The prose rules of v1–v4 are optional: they help only on the showcase-style selections, and no
  model is hurt by them.
- Or adopt nothing, and rely on the user-facing note's advice to use a stronger model.

This document leaves once the owner has chosen. The reasoning then folds into `docs/features/stories.md`
and `docs/features/loops.md`.
