# Said otherwise: can Whisper catch a take that says something other than its text?

Two kinds of take slipped past the Whisper checks in December 2026, and the owner caught both by ear:

1. **A loop line that says something else.** The English *angry* in the Turkish starter's "How do
   you feel?" loop was heard as «F you!» and kept. The loop check
   ([`docs/features/loops.md`](../../docs/features/loops.md) §2.4) looks only for words of the take's
   *direction* around the text, the one fault [`take-verification/`](../take-verification/README.md)
   found worth a second take; a take that says another sentence altogether passes it.
2. **A word or example that changes one word in place.** Three Russian takes a Gemini voice read for
   the starters: «Я мою пол.» and «В анкете нужно указать пол.» as «…половину», and the headword
   «работа» as «Работа-прайс». `hearing.rule.added` counts words heard *outside* the stretch of the
   transcript closest to the text, and only from three on (a story passage's threshold); a word changed
   inside that stretch is never counted.

One rule for each, measured here before either ships. Each must survive what
`take-verification/` ruled: emotion is the point, so an exclamation, a laugh or a shouted word around
the text is right.

**Status:** closed 22 Dec 2026. Both rules ship: a loop line that does not say its text is recorded again
by the next directed voice ([`loops.md`](../../docs/features/loops.md) §2.4), and a starter's word or
example with one word said as a longer one is recorded once more (`scripts/starter/record.py`). The
starters' faulty loop lines were recorded again with it.

## Data

| Rule | Rows | Where from |
| --- | --- | --- |
| `unheard` | 2,032 | Every loop line the server held in November, heard by Whisper base in `take-verification/` (`results/signals-base.jsonl`), 82 of them judged by ear there (`results/labels.json`) |
| `unheard` | 5,851 | Every directed loop take the twenty starters' run recorded, heard here by the shipped engine (`transcribe.py` → `results/starter-loops-base.jsonl`) |
| `unheard` | 1 | «F you!» for *angry*, the known fault, added by hand: the take was recorded again |
| `changed` | 5,215 | Every word and example take a Gemini voice read for the ru, ar, th-TH and ja-JP starters (`data/starter/<id>/heard.jsonl`, the first take's transcript) |
| `changed` | 3 | The three Russian faults, added by hand from their transcripts: «Я – мою половину.», «Ванкисти нужно указать половину.», «Работа-прайс.» |

`transcribe.py` joins each `pronounce-take outcome` line of the starters' call log to its cached FLAC
by size and second, the rule `scripts/starter/make_showcase.py` uses, and hears it with
`acervo.hearing.ear.WhisperEar` from `models/hearing.json` (base, int8, four threads, greedy, told the
language): what is measured is what would run.

## The rules (`rules.py`)

Pure functions of `(transcript, text, language)` built on `acervo.hearing.rule` (`plain`, `chars`,
`by_character`, `scripts`, `distance`), so the one that holds can be copied into it unchanged.

- **`unheard`, threshold τ**: text and transcript compared without spaces; fires when even the
  closest substring of the transcript is at least τ of the text's letters away. It cannot compare,
  and does not fire, when the transcript writes digits the text lacks («13!») or lacks a script the
  text has (kana for a Japanese text's kanji): decided by the letters, never by a language list.
- **`changed`, thresholds k, θ, m**: the text's whitespace pieces aligned to the transcript's, with
  two-to-one and one-to-two merges so a preposition Whisper runs into the next word («на столе» →
  «настали») costs nothing. Fires when a heard piece is `k` letters longer than the text piece it
  stands for, or unlike it by θ of the longer. A text written without spaces is aligned by character
  and fires on a run of `m` characters heard inside its stretch beyond the text.

## Measurement (`measure.py` → `results/report.md`)

Every rule over every row, per language and cell; `results/firings.jsonl` holds every row either rule
fires on at the loose cell (`unheard` τ 0.6; `changed` k 3, θ 0.6, m 3), so labels on those cover every
tighter cell.

**`unheard`** on the 82 loop lines already judged: from τ 0.8 it fires only on clips judged wrong
(«F you!», the direction read out for *cough*, the *clumsy* laugh the owner keeps), and on none judged
right. Over the starters' 5,851 takes it fires on 84 at τ 0.8, but 41 of those are Chinese: single
characters Whisper base hears as a homophone («刀» → «哦», «吃» → «出») score 1.0 by character. Several
English loop lines came back as another sentence altogether («angry» → «Do not leave me alone.», «You've
got to be here!»), the «F you!» kind of fault.

**`changed`** catches all three Russian faults in every cell. Prepositions Whisper fuses, «отец» heard
«Айт-тец» and a trailing extra word do not fire. At k 4 with θ off it fires on 0 of 1,364 Russian
takes and still catches all three; in Arabic, which Whisper base writes without short vowels and
misspells, every cell with θ on fires on tens to hundreds of the 1,238 takes.

## Judging

- **By ear, through goldset** (`goldset_task.py`): every loose-cell firing in the languages the
  owner can judge (en, es, ru, de, fr, it) not already judged, plus twelve random controls each rule
  passed per language, shuffled so a card never says why it is there; and the «F you!» take, cut from
  the loop render made before it was recorded again. 170 cards. The transcript shows only after the
  answer. Verdicts: right, wrong (record again), wrong (keep), unsure.
- **By a stronger ear** (`referee.py`): for the other languages, Whisper large-v3-turbo (CTranslate2,
  int8, the same greedy settings) hears each firing again and the same rule runs on its transcript.
  When turbo hears the text as said, base's firing was base mishearing: a false alarm the shipped
  check would cost.

**What turbo found** (`results/referee-turbo.jsonl`, 371 firings): base mishears far more than the
voices err. Turbo hears the text as said in 186 of Arabic's 202 `changed` firings, in all of
Indonesian's, Japanese's, Korean's and Dutch's `unheard` ones, and in 22 of Vietnamese's 26. It agrees
with base in Chinese (22 of 45: single characters heard as an interjection or a homophone, «饿» →
«啊», «刀» → «到»), Thai (11 of 27) and Arabic `unheard` (9 of 22), which is Whisper weak in the
language rather than the take, as far as can be told without a listener. Among them is one plain fault:
a Chinese «饿» take that invented a whole sentence («今年下班这路堵的呀…», a traffic jam on the way home),
the same failure `take-verification/` saw in a story passage. And «gülmek» (*to laugh*) said as
laughter, the kind the owner keeps.

## What the labels said (170 of 170, `results/labels.json`)

"Wrong, but keep" (a laugh for *laugh*, a cough for *cough*) counts as wrong: the word was not said, and
one more take costs little. The tables are at the end of `results/report.md`.

- **`unheard` ships at τ 0.6.** There it catches all 41 takes judged wrong; at τ 0.8, the cell that looked
  clean on the first 82 labels, it catches 19. It also fires on 55 right ones, about one line in a hundred
  of the languages judged, mostly short words base mishears («calle» → «Cagi!», «lent» → «L'on»). All 72
  controls it passed were right. Below 0.6 nothing was labelled but those controls, so
  how many faults hide there is not known.
- **In a script written without spaces it fires only on a silent take, or one six characters longer than its
  text.** A Chinese word is one or two characters, so any homophone is a whole word away: 45 of 168 lines
  fired without that condition, 1 with it (the traffic jam). No list of languages is involved.
- **A transcript of three words more than the text is held to whole words.** Some stretch of a long
  sentence's letters is always near a short word. That adds four firings, all plainly wrong
  («Speak fresh go and natural, thinking in a bocad…» for *apple*). Holding every transcript to whole words
  adds «Boss» for *bus* and its like, so short ones keep the looser comparison.
- **`added`, the story passages' rule, now covers loop lines too.** Three words outside the text fire on 18
  lines the other rules pass, most of them the direction said in translation («Tener hambre, teniendo
  hambre, robando la pancita…») or a sentence of the voice's own («Smile! It's great to have you here…»).
  Those 18 were read, not judged by ear.
- **`changed` ships as "four letters longer" only.** All ten Russian firings of the "unlike" half were
  judged right. What is left catches the three known faults and fires on 0 of 1,364 other Russian takes and
  9 of 1,238 Arabic ones, all nine cleared by turbo. `unheard` is not used on words and examples: of its 5
  Russian firings 4 were judged right, and it would fire on 61 Arabic ones.
- ***angry* fails about half the time.** Of the starters' 36 takes, 16 fired and all 16 were judged wrong;
  17 more were heard as "angry" (the task showed only takes the rule fired on).

## Retakes (`retake.py` → `results/retakes.jsonl`)

All 58 starter takes known wrong (judged by ear, or kept with their direction read aloud) were asked for
again and judged by the shipped rules: three times of the model that read them wrong (`same`), twice of the
other directed model in the same voice (`other`), and, where those failed, once of the first model with the
accent alone (`neutral`).

| retakes, in order | right by the end, of 58 | *angry*, of 17 | the rest, of 41 |
| --- | --- | --- | --- |
| same | 22 (38%) | 3 | 19 |
| same, same, same | 30 (52%) | 4 | 26 |
| other | 46 (79%) | 13 | 33 |
| other, other | 48 (83%) | 13 | 35 |
| same, other | 49 (84%) | 14 | 35 |
| **other, neutral** | **54 (93%)** | 15 | 39 |

A model stuck on a direction stays stuck: `gemini-2.5-flash-tts` read «Bus waiting at the curb and watching
the traffic…» for *bus* three times of three and answered *angry* with a different angry sentence each time
(29 of 129 of its repeats were right; the other model got 69 of 86 of the same lines). Where both stick, the
direction is the cause (the Spanish «el momento en que lo pones en el plato» for *arroz*), and leaving it
out frees the word. **So the first retake goes to the next directed voice and the second is sent the accent
alone.** That second one is no cure on its own for *angry* in the 2.5 model, which then reads out the prompt
(«Do not add, drop or explain any words.»); `added` catches that.

## The starters' lines recorded again (`faulty.py`, `after.py` → `results/after.jsonl`)

`faulty.py` lists the lines to replace: judged wrong by ear, kept with the direction read aloud, saying more
than their text, or firing `unheard` with turbo's agreement or with nobody to judge it. With four *angry*
takes that passed on paper but were not clean («Hangry», «And great!»), that made 103 lines in 43 loops
across all twenty starters. `make_showcase.py --retake` recorded them again with the shipped check, and each
loop was rendered in its own style and seed.

In the takes now in the loops the shipped check finds nothing wrong, and turbo calls 7 wrong, none of
which base does: Arabic, Greek and Vietnamese words it hears as something near them, French *lent* as «L'an». Nobody has
listened to them all. Five lines needed a second round and one of them, *angry* in the Dutch loop, a third: when the
first model of the order is out of its allowance the retake falls back to the one that is stuck.

## Commands

```bash
nice -n 15 .venv/bin/python experiments/said-otherwise/transcribe.py      # ~1 h, resumable
.venv/bin/python experiments/said-otherwise/measure.py
nice -n 15 .venv/bin/python experiments/said-otherwise/referee.py         # resumable
export GOLDSET=<path to goldset>/bin/goldset
.venv/bin/python experiments/said-otherwise/goldset_task.py push          # build and publish
.venv/bin/python experiments/said-otherwise/goldset_task.py pull          # labels -> results/labels.json
nice -n 15 .venv/bin/python experiments/said-otherwise/retake.py          # paid, under $1; --report for the table
.venv/bin/python experiments/said-otherwise/faulty.py --retake            # lines for make_showcase.py --retake
nice -n 15 .venv/bin/python experiments/said-otherwise/after.py LIST      # those lines, heard again
```

The take files stay where the runs left them (`experiments/take-verification/out/`,
`data/starter/showcase-run/server/takes/`), except that a line recorded again has the new take in the old
one's place; the old ones are copied to `out/replaced/`. `out/` also holds goldset's task folder and pulled labels, and the
retakes.
