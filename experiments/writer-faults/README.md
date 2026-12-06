# Writer faults: can prompts cut the story and loop writers' faults, and on which model?

**Status: closed 6 Dec 2026; adopted.** What was adopted and why: [`docs/features/loops.md`](../../docs/features/loops.md) §8 and §19, and
[`docs/features/stories.md`](../../docs/features/stories.md), "What to expect from the writer".

## The question

The starters' text review corrected 634 lines of the stories and loops that Gemini Flash-Lite wrote for
twenty languages (`scripts/starter/revisions.yaml`). Most corrections are a handful of recurring faults:
- a story loop that is a list of "I am ADJ" lines;
- a title or frame that misdescribes;
- a remark of the wrong kind;
- a taught word in the wrong form or sense;
- calques.

Can the prompts cut them? And how much of what is left is the model?

## Apparatus

- `dataset.py` builds the inputs and the reviewed outputs:
  - `inputs.jsonl`: 140 inputs, in three splits fixed before any prompt work (dev: 6 languages;
    held-out A: the other 14; held-out B: a fresh mystery story and story loop in all 20);
  - `baseline.jsonl`: the 95 reviewed outputs;
  - `corrections.jsonl`: the review's corrections, labelled by category in `corrections-labelled.json`.
- `common.py` builds each prompt exactly as production does, and an arm (`arms/<name>/`) swaps prompt
  files.
- `run.py` generates.
  - Flash-Lite runs on the free key, through the starter builder's `Caller`.
  - With `--provider vertex`, the same production call goes through the laptop's `vertex` row, on the
    pinned project. It is priced into `spend.jsonl`.
- There are two judges. Both are blind to the arm and to the generator.
  - `judge.py`: Gemini on Vertex (batch, Flex or online).
  - `judge_claude.py`: Claude through `claude -p` on the subscription. It runs with no tools,
    settings, CLAUDE.md, memory or MCP; about 900 tokens of Claude Code's own prompt remain.
- The rubric (`rubric-v2.md`, and `rubric-v3.md` for the last run) lists errors only, at the review's
  bar, in closed categories.
- Readers:
  - `calibrate.py`: the judge's recall of the review's corrections;
  - `compare.py`: faults per output by arm, with a paired bootstrap over inputs;
  - `by_language.py`: the same numbers, language by language.

**Two families of fault** (`common.family`). This split was added after the dev round, and applies
to every judgment.
- **Language** faults are what a native would call wrong language, or a wrong teaching. They are
  `grammar`, `word_form`, `calque`, `variety`, `wrong_sense`, `wrong_subject`, `missing_argument` and
  `translation`. They are the model's command of the language.
- **Craft** faults leave the language correct and make a weaker text. They are `story_shape`, `ending`,
  `narrator`, `title`, `frame`, `remark_kind`, `fact`, `contradiction` and the judge's own `new:` kinds.
  They are what a prompt can reach.

## Judge calibration

The judge's recall of the review's corrections, on the reviewed outputs:

| judge | rubric | outputs | recall | faults | not in the review | $ |
|---|---|---|---|---|---|---|
| Gemini 3.8 Flash, medium | v1 | 95 | 0.39 | 116 | 18 | 0.56 |
| Gemini 3.8 Flash, high | v1 | 95 | 0.43 | 137 | 27 | 2.10 |
| Gemini 3.8 Flash, medium | v2 | 95 | 0.53 | 178 | 39 | 0.76 |
| Gemini 3.1 Pro, high | v1 | 95 | 0.59 | 221 | 62 | 2.40 |
| Gemini 3.1 Pro, high | v2 | 95 | **0.68** | 298 | 97 | 2.87 |
| Gemini 3.1 Pro, high | v2 | the 20 below | 0.55 | 63 | 27 | |
| Claude Sonnet 5.5, default effort | v3 | 20, one or two per language | **0.59** | 53 | 16 | subscription |

- Gemini 4 Argon could not run on the only project with credits: it stalls in batch and answers 429
  online.
- Precision was read by eye on 40 extras each. Pro v2 is about 0.6–0.75 on extras, and about 0.9 of
  all its faults are right. False alarms hit every arm alike, so they add noise, not bias.
- On the same texts, Sonnet finds as much as Pro with fewer extras. So Sonnet judged the last run, but
  its counts are not comparable to the dev round's Pro counts: compare arms only within one judgment.

## The prompt arms

- **v1**: rules aimed at each fault in the story prompt and in LexiBeat's `programme`, `part_story`,
  `part_intro`, `part_outro` and `part_remark`, plus each loop word's sense beside its gloss.
- **v2**: v1, with only the remark kinds a format offers described, the number of beats stated, and
  beats held to three lines. The story prompt is **identical to v1's**.
- **v3**: v2, with the taught word kept recognisable (no related word, no short form that hides it),
  each beat holding exactly its group's words, and a hint on adjective placement.
- **v4**: v3 without the adjective hint (it made "The happy Misha…" and raised translation faults),
  with remarks held to the learner's language.

## Dev round: Flash-Lite, Gemini 3.1 Pro judge

- Generator: 3.5 Flash-Lite, 2 samples on the 30 dev inputs.
- Judgment: `judged/dev-pro/` (rubric v2), $9.
- Cost: dev round $9; calibration $10.
- Δ is against the baseline, with a 95% paired bootstrap over inputs.
- The noise floor (baseline s1 − s0) is +0.56 [−0.28, +1.39] on stories and +0.83 [−0.33, +2.08] on
  loops.

| arm | story | of which language | Δ story | loop | of which language | Δ loop |
|---|---|---|---|---|---|---|
| baseline | 3.72 | 2.61 | | 5.17 | 3.12 | |
| v1 | 3.39 | 2.36 | −0.33 [−1.00, +0.33] | 4.86 | 3.18 | −0.46 [−1.67, +0.92] |
| v2 | 4.00 | 2.92 | +0.28 [−0.58, +1.14] | 4.39 | 2.48 | −0.79 [−1.71, +0.21] |
| v3 | 3.78 | 2.22 | +0.06 [−0.78, +0.86] | 4.38 | 2.67 | −0.79 [−1.67, +0.04] |

- **Stories: no prompt moved them.** v1 and v2 send the same story prompt, and their scores (3.39
  against 4.00) differ as much as any arm does from the baseline. That is the size of the noise. Most
  of a story's faults are language faults (about 2.5 of 3.7), mainly calques, and no story arm moves
  them.
- **Loops: the craft faults fall.** From the baseline to v3:
  - frame 0.75 → 0.26;
  - title 0.33 → 0;
  - remark kind 0.42 → 0.30;
  - wrong subject 0.46 → 0.30.

  The story loops stop being lists of "I am ADJ" lines.
- **Fault counts understate that gain.** A real story draws more small causal-gap faults than a list
  draws as one fault.
- The baseline fails the beat count on a 12-word story loop (13 of 37 replies on held-out B). v2's
  stated number of beats fixes it.
- **The sense beside the gloss** (v1 against v1-nosense) could not be told apart in so few loops
  (wrong sense 0.10 against 0.14). It stays as a correctness fix for words with two senses, such as
  Korean 다리 (leg, bridge).

## Language by language (existing data, no new calls)

Each cell is faults per output, written `total (language / craft)`. A language's cell rests on 2–6
outputs and is an anecdote. The **all** row is the measurement.

The originals: the review's corrections and the Pro judge on the 95 reviewed outputs (Flash-Lite, as
the starters were built). Russian's originals could not be rebuilt.

| language | review story | judge story | review loop | judge loop | n story/loop |
|---|---|---|---|---|---|
| ar | 3.7 (2.0 / 1.7) | 3.7 (2.0 / 1.7) | 5.5 (3.0 / 2.5) | 5.5 (3.5 / 2.0) | 3/2 |
| de-DE | 3.0 (1.7 / 1.3) | 2.7 (1.7 / 1.0) | 3.5 (1.5 / 2.0) | 3.5 (0.5 / 3.0) | 3/2 |
| el-GR | 3.0 (2.3 / 0.7) | 3.3 (2.7 / 0.7) | 6.5 (2.5 / 4.0) | 4.0 (2.0 / 2.0) | 3/2 |
| en-US | 1.0 (0.3 / 0.7) | 1.0 (0.7 / 0.3) | 2.5 (1.5 / 1.0) | 2.5 (1.0 / 1.5) | 3/2 |
| es-ES | 4.0 (2.7 / 1.3) | 3.3 (1.3 / 2.0) | 2.0 (1.5 / 0.5) | 2.0 (1.0 / 1.0) | 3/2 |
| es-MX | 2.7 (2.3 / 0.3) | 2.3 (1.7 / 0.7) | 2.5 (0.5 / 2.0) | 2.0 (1.0 / 1.0) | 3/2 |
| fr-FR | 3.3 (1.3 / 2.0) | 5.0 (2.3 / 2.7) | 2.5 (1.5 / 1.0) | 3.0 (1.0 / 2.0) | 3/2 |
| hi-IN | 2.0 (1.7 / 0.3) | 1.0 (1.0 / 0.0) | 4.5 (3.5 / 1.0) | 4.0 (2.0 / 2.0) | 3/2 |
| id-ID | 3.0 (2.3 / 0.7) | 3.7 (2.7 / 1.0) | 2.0 (0.5 / 1.5) | 3.0 (0.5 / 2.5) | 3/2 |
| it-IT | 1.7 (1.0 / 0.7) | 2.7 (2.0 / 0.7) | 2.5 (1.0 / 1.5) | 2.0 (0.5 / 1.5) | 3/2 |
| ja-JP | 2.3 (1.0 / 1.3) | 3.3 (2.7 / 0.7) | 5.0 (2.5 / 2.5) | 2.5 (1.5 / 1.0) | 3/2 |
| ko-KR | 3.3 (2.3 / 1.0) | 4.3 (3.3 / 1.0) | 7.0 (2.5 / 4.5) | 2.0 (1.0 / 1.0) | 3/2 |
| nl-NL | 3.7 (2.3 / 1.3) | 3.3 (2.7 / 0.7) | 4.5 (3.5 / 1.0) | 5.0 (3.0 / 2.0) | 3/2 |
| pl-PL | 1.7 (0.7 / 1.0) | 1.7 (0.7 / 1.0) | 7.5 (2.5 / 5.0) | 4.0 (1.5 / 2.5) | 3/2 |
| pt-BR | 3.0 (2.0 / 1.0) | 3.3 (2.0 / 1.3) | 2.5 (1.5 / 1.0) | 3.0 (1.5 / 1.5) | 3/2 |
| th-TH | 4.0 (2.3 / 1.7) | 3.0 (2.7 / 0.3) | 6.0 (2.5 / 3.5) | 4.5 (3.5 / 1.0) | 3/2 |
| tr-TR | 3.3 (1.7 / 1.7) | 4.0 (2.7 / 1.3) | 5.0 (0.0 / 5.0) | 2.5 (1.0 / 1.5) | 3/2 |
| vi-VN | 5.0 (2.7 / 2.3) | 3.7 (1.7 / 2.0) | 2.0 (0.5 / 1.5) | 1.5 (0.0 / 1.5) | 3/2 |
| zh-CN | 2.3 (1.7 / 0.7) | 2.3 (2.3 / 0.0) | 7.5 (3.5 / 4.0) | 6.0 (4.0 / 2.0) | 3/2 |
| **all** | 2.9 (1.8 / 1.1) | 3.0 (2.0 / 1.0) | 4.3 (1.9 / 2.4) | 3.3 (1.6 / 1.7) | 57/38 |

The dev round, the six dev languages (Pro judge, 2 samples):

| language | baseline story | v1 story | v2 story | v3 story | baseline loop | v1 loop | v2 loop | v3 loop |
|---|---|---|---|---|---|---|---|---|
| ar | 4.7 (3.5 / 1.2) | 3.7 (3.0 / 0.7) | 5.2 (4.5 / 0.7) | 6.0 (4.8 / 1.2) | 5.2 (3.2 / 2.0) | 5.8 (4.2 / 1.5) | 6.0 (4.2 / 1.8) | 4.2 (3.2 / 1.0) |
| en-US | 3.5 (1.5 / 2.0) | 3.7 (1.7 / 2.0) | 3.2 (1.7 / 1.5) | 3.2 (1.2 / 2.0) | 4.8 (2.0 / 2.8) | 4.0 (1.8 / 2.2) | 3.8 (1.8 / 2.0) | 4.5 (2.8 / 1.8) |
| es-MX | 3.7 (2.7 / 1.0) | 3.2 (2.2 / 1.0) | 4.2 (2.3 / 1.8) | 3.7 (1.7 / 2.0) | 4.5 (2.8 / 1.8) | 4.0 (1.2 / 2.8) | 3.8 (2.0 / 1.8) | 4.0 (1.5 / 2.5) |
| ko-KR | 3.8 (3.0 / 0.8) | 3.2 (2.5 / 0.7) | 3.5 (2.8 / 0.7) | 3.0 (2.3 / 0.7) | 4.8 (2.2 / 2.5) | 7.0 (5.3 / 1.7) | 4.8 (2.0 / 2.8) | 5.2 (3.0 / 2.2) |
| ru | 4.2 (3.3 / 0.8) | 4.2 (3.0 / 1.2) | 4.2 (3.5 / 0.7) | 4.0 (1.8 / 2.2) | 6.8 (5.5 / 1.2) | 5.8 (4.8 / 1.0) | 5.2 (3.2 / 2.0) | 4.2 (3.0 / 1.2) |
| zh-CN | 2.5 (1.7 / 0.8) | 2.5 (1.8 / 0.7) | 3.8 (2.7 / 1.2) | 2.8 (1.5 / 1.3) | 5.0 (3.0 / 2.0) | 2.7 (2.0 / 0.7) | 2.3 (1.3 / 1.0) | 4.0 (2.5 / 1.5) |
| **all** | 3.7 (2.6 / 1.1) | 3.4 (2.4 / 1.0) | 4.0 (2.9 / 1.1) | 3.8 (2.2 / 1.6) | 5.2 (3.1 / 2.0) | 4.9 (3.2 / 1.7) | 4.4 (2.5 / 1.9) | 4.4 (2.7 / 1.7) |

What the originals show:
- **English is the cleanest.** It has 1.0 faults per story by the review, against 2.9 overall.
- **Stories hold the most language faults.** In the originals, two thirds of a story's faults are
  language faults.
- **Loops hold more craft faults.** In the review, the craft share is largest in Polish, Turkish,
  Korean and Greek.
- **The judge agrees with the review.** The two "all" rows are close.

Beyond that, no language stands out at this size. The dev languages do not separate the arms either:
each arm wins in some languages and loses in others, by about the noise.

## Last run: three generators, baseline against v4, Claude Sonnet judge

**Setup.**
- Inputs: held-out B, one mystery story and one 12-word story loop in each of the 20 languages. These
  are fresh words, never tuned on.
- Arms: the baseline and v4, one sample each, on three generators:
  - Gemini 3.5 Flash-Lite, on the free key (the baseline replies were already there);
  - Gemini 3.8 Flash, on Vertex;
  - Gemini 3.1 Pro (preview), on Vertex.
- Generation cost $8.36 on Vertex.
- Judge: Claude Sonnet 5.5 with `rubric-v3.md`, which adds the two families and an `is_story` verdict
  for story loops (`judged/final-sonnet/`).
- Volume: 277 Sonnet requests, about 1.7M tokens, equal to $6.17 at list price.
- Commands:
  - `compare.py final-sonnet --run final --split heldout-b --sample 0 --model <m>`;
  - `by_language.py run final-sonnet --run final --split heldout-b --sample 0 --by model`.

**The model decides; the prompt does not.** Faults per output, baseline arm, sample 0:

| generator | story | language | craft | stories with no language fault | loop | language | craft | loops with no language fault | usable loops |
|---|---|---|---|---|---|---|---|---|---|
| 3.5 Flash-Lite | 5.60 | 2.20 | 3.40 | 2/20 | 3.47 | 1.80 | 1.67 | 1/15 | 15/20 |
| 3.8 Flash | 2.60 | 1.00 | 1.60 | 7/20 | 1.65 | 0.90 | 0.75 | 8/20 | 20/20 |
| 3.1 Pro | 2.20 | 0.95 | 1.25 | 7/20 | 1.40 | 0.55 | 0.85 | 11/20 | 20/20 |

Paired differences over the 20 inputs, both arms pooled (`judged/final-sonnet/models.json`):

| | Flash − Flash-Lite | Pro − Flash-Lite | Pro − Flash |
|---|---|---|---|
| story, all | −2.75 [−3.23, −2.30] | −3.30 [−3.77, −2.88] | −0.55 [−0.97, −0.15] |
| story, language | −1.00 [−1.40, −0.60] | −1.27 [−1.68, −0.88] | −0.28 [−0.65, +0.05] |
| story, craft | −1.75 [−2.12, −1.38] | −2.02 [−2.33, −1.65] | −0.28 [−0.50, −0.03] |
| loop, all | −1.52 [−2.15, −0.93] | −1.95 [−2.60, −1.32] | −0.42 [−0.90, +0.05] |
| loop, language | −0.60 [−1.02, −0.17] | −0.95 [−1.35, −0.53] | −0.35 [−0.70, −0.03] |
| loop, craft | −0.93 [−1.48, −0.35] | −1.00 [−1.60, −0.38] | −0.07 [−0.40, +0.28] |

- **Flash makes about half of Flash-Lite's faults, and Pro a little fewer than Flash.**
  - The gap is the same for language faults and craft faults.
  - Flash-Lite failed the loop contract on 5 of 20, always the beat count; Flash and Pro on none.
- **Flash-Lite's mystery stories mostly fail as mysteries** (per 20 stories):
  - 57 `story_shape` faults: an object or a character set up and never used, or a solution nothing
    planted;
  - 31 wrong headings or titles;
  - 29 contradictions, such as morning in one part and night in the next.

  Its calques (40) and grammar slips come second.

**v4 against the baseline**, Δ with a 95% paired bootstrap. The Flash-Lite noise floor (its two
baseline samples, s1 − s0) is −0.63 [−1.53, +0.32] on stories and −1.00 [−1.88, −0.12] on loops.

| generator | story base | story v4 | Δ story | loop base | loop v4 | Δ loop | usable loops base / v4 |
|---|---|---|---|---|---|---|---|
| 3.5 Flash-Lite | 5.60 | 5.10 | −0.50 [−1.60, +0.55] | 3.47 | 3.07 | −0.11 [−1.33, +1.44] | 15 / 14 |
| 3.8 Flash | 2.60 | 2.60 | +0.00 [−0.80, +0.90] | 1.65 | 1.85 | +0.20 [−0.65, +0.95] | 20 / 20 |
| 3.1 Pro | 2.20 | 1.90 | −0.30 [−0.90, +0.35] | 1.40 | 1.25 | −0.15 [−0.50, +0.25] | 20 / 20 |

- **v4 neither helps nor hurts measurably on any generator.** It does not harm the stronger models,
  which was the open risk.
- On Flash-Lite, v4 changes how a loop fails, not how often: 3 beat-count failures instead of 5, but 2
  beats over three lines and 1 word number out of range.
- **The "I am ADJ" lists did not reproduce on these fresh words.** Sonnet called 13 of 15 baseline
  Flash-Lite story loops stories, and every Flash and Pro loop. The list fault belonged to the showcase
  selections of feeling adjectives (dev), where v2–v4 did fix it.

**Language by language** (both arms pooled, sample 0, 2 outputs per cell; `judged/final-sonnet/by-language.md`):

| language | Flash-Lite story | Flash story | Pro story | Flash-Lite loop | Flash loop | Pro loop |
|---|---|---|---|---|---|---|
| ar | 6.0 (4.5 / 1.5) | 3.5 (2.0 / 1.5) | 3.5 (1.5 / 2.0) | 1.0 (1.0 / 0.0) | 2.5 (1.5 / 1.0) | 0.5 (0.0 / 0.5) |
| de-DE | 5.0 (1.5 / 3.5) | 2.5 (1.0 / 1.5) | 1.5 (0.0 / 1.5) | 3.0 (2.0 / 1.0) | 1.0 (0.5 / 0.5) | 1.5 (0.5 / 1.0) |
| el-GR | 7.0 (3.0 / 4.0) | 2.5 (1.0 / 1.5) | 2.5 (1.5 / 1.0) | 4.0 (1.0 / 3.0) | 1.0 (0.5 / 0.5) | 2.0 (0.5 / 1.5) |
| en-US | 5.0 (1.0 / 4.0) | 1.5 (0.5 / 1.0) | 2.0 (0.5 / 1.5) | 3.0 (0.5 / 2.5) | 2.0 (1.0 / 1.0) | 1.5 (1.0 / 0.5) |
| es-ES | 7.0 (3.5 / 3.5) | 2.0 (0.0 / 2.0) | 2.0 (0.5 / 1.5) | 1.5 (1.5 / 0.0) | 2.0 (0.5 / 1.5) | 0.5 (0.0 / 0.5) |
| es-MX | 4.5 (1.0 / 3.5) | 1.5 (0.0 / 1.5) | 1.5 (0.0 / 1.5) | 4.0 (2.0 / 2.0) | 1.5 (1.0 / 0.5) | 0.5 (0.0 / 0.5) |
| fr-FR | 5.0 (1.0 / 4.0) | 2.0 (0.5 / 1.5) | 3.0 (1.0 / 2.0) | 3.0 (2.0 / 1.0) | 1.5 (0.5 / 1.0) | 2.5 (1.5 / 1.0) |
| hi-IN | 5.5 (1.5 / 4.0) | 3.5 (2.0 / 1.5) | 2.0 (0.5 / 1.5) | 2.5 (1.0 / 1.5) | 2.0 (1.5 / 0.5) | 2.0 (1.0 / 1.0) |
| id-ID | 5.0 (2.5 / 2.5) | 2.5 (0.5 / 2.0) | 1.5 (0.5 / 1.0) | 2.0 (2.0 / 0.0) | 2.0 (1.0 / 1.0) | 0.5 (0.5 / 0.0) |
| it-IT | 4.5 (2.0 / 2.5) | 3.0 (1.5 / 1.5) | 2.0 (0.5 / 1.5) | 3.0 (0.5 / 2.5) | 2.5 (1.5 / 1.0) | 1.5 (1.0 / 0.5) |
| ja-JP | 4.0 (1.0 / 3.0) | 2.0 (0.5 / 1.5) | 1.5 (0.5 / 1.0) | 5.5 (2.5 / 3.0) | 2.5 (2.0 / 0.5) | 1.5 (0.5 / 1.0) |
| ko-KR | 4.5 (1.0 / 3.5) | 3.5 (1.5 / 2.0) | 2.5 (1.0 / 1.5) | 2.0 (2.0 / 0.0) | 1.5 (0.5 / 1.0) | 0.5 (0.0 / 0.5) |
| nl-NL | 7.5 (2.5 / 5.0) | 3.0 (1.0 / 2.0) | 2.5 (0.5 / 2.0) | 4.0 (0.0 / 4.0) | 2.0 (0.5 / 1.5) | 1.0 (0.5 / 0.5) |
| pl-PL | 6.0 (2.5 / 3.5) | 5.0 (2.0 / 3.0) | 2.5 (1.0 / 1.5) | 6.0 (3.0 / 3.0) | 3.5 (3.0 / 0.5) | 1.0 (1.0 / 0.0) |
| pt-BR | 7.5 (3.5 / 4.0) | 4.5 (3.0 / 1.5) | 1.5 (0.5 / 1.0) | 4.0 (1.0 / 3.0) | 0.5 (0.0 / 0.5) | 0.0 (0.0 / 0.0) |
| ru | 5.0 (2.0 / 3.0) | 2.5 (0.5 / 2.0) | 2.0 (1.0 / 1.0) | 6.0 (4.0 / 2.0) | 2.0 (1.0 / 1.0) | 2.5 (2.0 / 0.5) |
| th-TH | 4.5 (1.5 / 3.0) | 1.5 (1.0 / 0.5) | 1.5 (0.5 / 1.0) | 3.0 (2.0 / 1.0) | 2.5 (2.0 / 0.5) | 1.5 (1.0 / 0.5) |
| tr-TR | 4.5 (1.0 / 3.5) | 2.0 (0.0 / 2.0) | 2.5 (0.5 / 2.0) | 3.0 (2.0 / 1.0) | 0.0 (0.0 / 0.0) | 1.5 (0.0 / 1.5) |
| vi-VN | 4.0 (1.0 / 3.0) | 2.0 (0.0 / 2.0) | 1.0 (0.0 / 1.0) | 1.5 (1.0 / 0.5) | 1.0 (0.5 / 0.5) | 2.5 (0.5 / 2.0) |
| zh-CN | 5.0 (1.5 / 3.5) | 1.5 (0.5 / 1.5) | 2.0 (1.5 / 0.5) | 3.5 (0.5 / 3.0) | 1.5 (0.5 / 1.0) | 1.5 (1.0 / 0.5) |
| **all** | 5.3 (1.9 / 3.4) | 2.6 (0.9 / 1.7) | 2.0 (0.7 / 1.4) | 3.3 (1.6 / 1.7) | 1.8 (1.0 / 0.8) | 1.3 (0.6 / 0.7) |

**Every language gains from a stronger model.** Each language's Flash-Lite story is the worst of its
three. With one story and one loop per arm, no language's ranking means more than that.

## Conclusions

1. **The writer model is the lever.**
   - Moving from 3.5 Flash-Lite to 3.8 Flash halves the faults, language and craft alike, in every
     language.
   - Pro adds a little more.
   - Four prompt rounds on Flash-Lite moved nothing on stories beyond the noise.
2. **What prompts did fix is narrow.** It is the loop craft faults the review saw on the showcase
   selections: a frame that misdescribes, a title, a remark of the wrong kind, a story loop that is a
   list. On fresh words those faults were already rare.
3. **v4 does not hurt Flash or Pro.** Adopting it is safe, but this run measured no gain from it.
4. **For users: the strongest text model you have.** A story's or loop's text is a few thousand
   tokens. At list price on Vertex, one costs about 2 cents on Flash and 8 cents on Pro. Flash-Lite stays usable for a learner who reads what it writes,
   especially in widely used languages. Its faults are mostly weak stories, not wrong language. The
   user-facing note is in [`docs/features/stories.md`](../../docs/features/stories.md) and
   [`docs/features/loops.md`](../../docs/features/loops.md) §19.

**Adopted.** The story prompt stays as it was. LexiBeat 0.10.0 takes only the mechanical parts of v2:
the number of beats stated, only the offered remark kinds described, and each word's sense beside its
gloss (sent by Acervo as the item's `sense`). The prose rules of v1–v4 were not adopted.

**Limits.**
- One sample per arm and 20 inputs per writer: a difference under about 1 fault per output is noise.
- The two judges differ. Sonnet finds more craft faults in mystery stories than Pro found in the dev
  round's stories, so compare counts only within one judgment.
- Radio lessons were not in this run; their remark faults were measured only on dev.

