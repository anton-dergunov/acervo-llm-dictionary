# Writer faults: making the story and loop writers' prompts hold on Flash-Lite

**Status: running.** Apparatus and results: `experiments/writer-faults/`. This document holds the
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
  LexiBeat change earns its place on its own. The final comparison is the baseline against the final
  candidate, on held-out A and B, on both models, two samples each.

## Steps

- [x] 1. Dataset: production-exact prompts, the baseline outputs (Russian left out: its originals cannot be
  rebuilt), splits, `fresh.yaml`
- [x] 2. Generation harness on the free key (the starter builder's `Caller`)
- [x] 3. Judge: rubric, Vertex batch apparatus from task-concept-retrieval, digest pin, $60 cap
- [x] 4. Calibration gate on the 100 reviewed outputs
- [ ] 5. Prompt rounds on dev (round 1 judged: v1, v2, v3; v4 next)
- [ ] 6. Final on held-out A and B
- [ ] 7. Write-up in `experiments/writer-faults/README.md`
- [ ] 8. Adoption:
  - the story prompt;
  - LexiBeat's prompts and an `Item` sense, with a release and a re-pin;
  - Acervo sends the sense;
  - the docs.

## Hand-off (state of the work; update as it moves)

Everything lives in `experiments/writer-faults/`. `common.py` builds the production prompts, and
`judge.py --help` and `run.py --help` list the commands.

- **Data.** `dataset.py` writes:
  - `inputs.jsonl`: 140 inputs (dev 30, held-out A 70, held-out B 40);
  - `baseline.jsonl`: the 95 reviewed outputs;
  - `corrections.jsonl`: 585 corrections, 433 of them on lines the writer wrote.

  `corrections-labelled.json` holds the category of each writer-line correction.

  Russian is an input but not part of the baseline: its database text was corrected in chained
  steps, so its originals cannot be rebuilt. A loop item's definition is the sense whose glosses
  hold the item's gloss.
- **Finding: Korean 다리.** In the town loop, 다리 is one lexeme with the senses leg and bridge. Its
  `primaryGloss` is "leg", and a loop item names a word, not a sense, so the voice says "leg". The
  fault comes from choosing the showcase words by lemma, not from the prompt.
- **Generation** runs on the free key (one key: `.env` and `providers.local.json` hold the same
  one), through the starter builder's `Caller`, 500 calls a day per model.
  - Dev outputs on `gemini-3.5-flash-lite`, 2 samples each, are in `runs/dev/`:
    - `baseline` (round 0);
    - `v1`;
    - `v1-nosense` (loops only);
    - `v2`;
    - `v3`.
  - Usable replies:
    - baseline: 60/60;
    - v1: 58/60 (a `joke` remark, a beat over three lines);
    - v2: 59/60 (one invalid JSON, noise);
    - v3: 60/60.
- **Arms** (`arms/<name>/arm.json`):
  - **v1**: rules aimed at the faults in the story prompt and in LexiBeat's `programme`, `part_story`,
    `part_intro`, `part_outro` and `part_remark`, plus the sense of each loop word.
  - **v2** adds `offered_only`, which emulates a LexiBeat code change: describe only the remark kinds
    a format offers, and fill `{{beats}}` with the number of beats. It also holds a beat to three
    lines.
  - **v3** keeps the taught word recognisable: no short or derived form that hides it, as the
    owner's correction rule asks. Each beat uses exactly its own group's words.
- **Reading by eye.** v2 turned the story loops into real stories, where round 0 was a list of
  "I am ADJ" lines. It pushed Russian adjectives into short forms (счастлива), which v3 targets.
- **Judge: Gemini 3.1 Pro (preview) on Flex, high thinking, `rubric-v2.md`.** Only the digest project
  exists (memory `gcp-digest-only-project`). On digest, Argon stalls in batch and answers 429 online;
  its two calibration batches were cancelled. Flex serves `gemini-3.8-flash` and
  `gemini-3.1-pro-preview`; `gemini-2.5-pro` is retired (404).
  - Calibration on the 95 reviewed outputs (recall of the review's corrections, `calibrate.py`):

    | judge | rubric | recall | faults | extras | $ / 95 |
    |---|---|---|---|---|---|
    | Flash medium | v1 | 0.39 | 116 | 18 | 0.56 |
    | Flash high | v1 | 0.43 | 137 | 27 | 2.10 |
    | Flash medium | v2 | 0.53 | 178 | 39 | 0.76 |
    | Pro high | v1 | 0.59 | 221 | 62 | 2.40 |
    | Pro high | v2 | **0.68** | 298 | 97 | 2.87 |

  - `rubric-v2.md` is the one rubric revision: read line by line, ask how a native would say it,
    fuller calque examples (none from the reviewed set), and no "a clean text is common" prior.
  - Precision, read by Claude on 40 extras each: Flash v1 about 0.9, Flash v2 about 0.8, Pro v2
    0.6–0.75 (real misses such as «κέικ» for a wedding cake, «매운 향기»; false alarms such as a
    chocolate cake being bad for a dog). Counting the faults that match corrections, about 0.9 of what
    Pro v2 reports is right. False alarms hit every arm alike, so they add noise, not bias.
  - Calibration units: "its translation" corrections are left out, since they follow a corrected
    line. `story_shape`, `ending` and `narrator` are matched within the output, not by quote.
  - `judge.py go --rubric rubric-v2.md --judge-model gemini-3.1-pro-preview --flex --thinking high`,
    about $0.03 an output. `compare.py <judgment> --run <run>` gives the round's table.
- **Spend.** `spend.jsonl` and `judge.py spent` hold the record; the lock `cap-acervo-514323.json` is
  at $60. Owner's budget for this experiment: aim $30–35, up to $40, hard cap $60 (the digest credits
  also serve other experiments until 2027-02-09).
- **Dev round results** (`judged/dev-pro/`, `compare.py dev-pro --run dev`; 3.5 Flash-Lite, 2 samples,
  Pro v2 judge, $9). Faults per output; Δ against the baseline, with a 95% paired bootstrap over the
  inputs. The noise floor (baseline s1 − s0) is +0.56 [−0.28, +1.39] for stories and +0.83 [−0.33, +2.08]
  for loops.

  | arm | story | Δ story | loop | Δ loop |
  |---|---|---|---|---|
  | baseline | 3.72 | | 5.17 | |
  | v1 | 3.39 | −0.33 [−1.00, +0.33] | 4.86 | −0.46 [−1.67, +0.92] |
  | v1-nosense | | | 4.67 | −0.14 [−1.27, +0.91] |
  | v2 | 4.00 | +0.28 [−0.58, +1.14] | 4.39 | −0.79 [−1.71, +0.21] |
  | v3 | 3.78 | +0.06 [−0.78, +0.86] | 4.38 | −0.79 [−1.67, +0.04] |

  - **Stories: no arm beats the baseline.** Calques dominate (1.1–1.5 per story) and do not move. Only
    `title` falls (v1: 0.17 → 0.03). The story faults are mostly the model's command of the language,
    which a prompt barely reaches.
  - **Loops: the targeted faults fall.** From baseline to v3: frame 0.75 → 0.26, title 0.33 → 0,
    remark_kind 0.42 → 0.30, wrong_subject 0.46 → 0.30, calque 0.92 → 0.61.
  - **Counting faults understates the story-loop gain.** A baseline loop that is a list of "I am ADJ"
    lines earns one `story_shape` fault. v2/v3 write real stories, and the judge then finds several
    small causal gaps in each, so `story_shape` rises (0.50 → 0.83 in v3). The final needs a per-output
    yes/no on whether the loop is a story at all (by the judge, or read from the faults).
  - **v3's adjective hint backfires** ("Before a noun is often the easiest place for an adjective" →
    "The happy Misha…"): translation faults rise from 0.38 to 0.65. Two en-US remarks came out in
    English for a Spanish speaker (`new:language`).
  - **Sense on and off** (v1 against v1-nosense, loops): wrong_sense 0.10 against 0.14. Too few loops to
    tell; it is kept as a correctness fix (the 다리 case), not for a measured gain.
  - **Usability.** Every dev arm is 21–24/24 on loops. On the held-out fresh storm loop, the
    **baseline** fails the beat count (needs 6 beats for 12 words) in 13 of 37 replies on 3.5 and often
    on 3.1. v2's `{{beats}}` fixes exactly this: a first-attempt usability gain for the write-up.
- **Held-out generation started on the free key** (`runs/final/baseline/`): 3.1 Flash-Lite 220/220;
  3.5 Flash-Lite 216/220 (the quota ran out; the same command fills the last four after 08:00 UTC):
  `run.py --run final --arm baseline --split heldout-a --split heldout-b --model <m> --samples 2`.
- **Next steps:**
  1. Build **v4**: v2's loop prompts plus v3's "each beat uses exactly its group's words" and "never
     swap the word for a related one", **without** the adjective hint. Add "remarks are in
     {{learner_language}}". Story prompt: keep v1's (titles), or decide with the owner to change the
     story prompt only minimally, since no story arm measurably helps.
  2. Optionally one dev round for v4 (60 calls, about $2 to judge).
  3. Generate v4 on held-out A and B, both models, 2 samples (440 calls; across the daily reset).
  4. Judge the final: **one sample per input** (s0) for baseline and v4 on both models = 440 outputs,
     about $15 (all samples would be about $30, past the budget). Total spend would then be about $35.
  5. Add the "is it a story" yes/no for story loops (a short Pro question per loop, or read from the
     `story_shape` fault saying "a list").
  6. The write-up, then adoption (below).
- **Adoption with the owner:** the story prompt; LexiBeat's prompts plus `Item.sense`, offered kinds
  only and `{{beats}}`, then a release and a re-pin; Acervo sends the sense.
- **Spend** so far: $18.3 of the $30–35 aim (calibration $10, dev round $9).
- **Overnight limits (2026-12-06).**
  - No commits.
  - No LexiBeat or product changes.
  - No release.
  - Judge spend within the budget above.
