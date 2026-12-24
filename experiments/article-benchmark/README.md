# The article test

**Question.** How many serious mistakes does a given model, with a given prompt, make in the articles of
200 fixed words? First use: which model should write articles?

**Answer (24 Dec 2026).** **Put 3.8 Flash first for articles.** It makes about a fifth of 3.5 Flash-Lite's serious mistakes (0.08
per article against 0.38, the mean of two Flash-Lite runs), and 3.1 Pro, at four times the price, makes no fewer on the shipped
prompt. **Three prompt changes were tried and none is kept** (below): rules on notes, missing meanings and the right word moved
little on Flash-Lite, and the one that passed on its own list made Flash slightly worse on the 200 test words. As with stories, the
model decides more than the prompt. The recommendation is in [`docs/features/capture.md`](../../docs/features/capture.md)
("Which model to put first") and [`docs/providers.md`](../../docs/providers.md) ("Orders").

## Method

- **Words** (`words.json`): 10 for each of the 20 starter vocabularies, drawn with a fixed seed. 200 and not 100, because the
  starters had about 23 serious mistakes per 100 articles: in a simulation from those, 100 words confirm a halving 46% of the
  time, 200 words 73%. A drop of a third is confirmed only about 35% of the time.
- **Writing** (`bench.py write`): compose's own request (`compose_parts`), for a word typed with no note and no topic chosen.
  The starters' own requests also named a meaning to include; that hint is left out. One model is asked directly, never a
  chain. `runs/<run>/articles.jsonl` keeps the raw reply, the verdict of compose's check, and the draft Acervo would store.
  An answer the check refuses is still judged where a draft can be built from it.
- **Judging** (`bench.py judge`): Claude Sonnet 5.6 through `claude -p`, one article a request, runs shuffled together. It
  never sees the model, the prompt or the run. `rubric.md` is `compose-judge`'s without the corrected entry.
- **Counting** (`bench.py report`): a serious mistake is severity 3, where a learner would learn something false or miss an
  everyday meaning. Transcriptions and readings are counted apart, because rules look after them. Differences are paired by
  word, with a 95% bootstrap interval over the words.

## The judge, checked first

`calibration.json` holds 40 first drafts of starters: 30 with a serious mistake that two judges had agreed on
([`second-judge/`](../second-judge/README.md)), over all 20 languages, and 10 with nothing listed. The session read whether
each known mistake was named (`judged/calibration-read.json`).

| judge | known mistakes named | named as serious | serious findings in the 10 clean drafts |
| --- | ---: | ---: | ---: |
| Claude Sonnet 5.6 | 29 of 30 | 21 | 0 |
| Claude Opus 5.6 | 27 of 30 | 18 | 0 |

Sonnet judges. An earlier Sonnet had confirmed these mistakes, so its share may be a little flattering. It calls about a
quarter of the known mistakes milder than the first judge did, so its counts do not compare with the starters' 19%.

## Results: three models on today's prompt (`judged/models/`)

| | Flash-Lite, free key | Flash-Lite, Google Cloud | 3.8 Flash | 3.1 Pro |
| --- | ---: | ---: | ---: | ---: |
| articles judged | 190 | 198 | 200 | 200 |
| serious mistakes per article | 0.447 | 0.308 | **0.075** | 0.080 |
| articles with one | 33.7% | 27.8% | 6.5% | 7.5% |
| difference from the two Flash-Lite runs | | | −0.30 [−0.37, −0.22] | −0.29 [−0.37, −0.21] |
| severity 2 and 3 per article | 1.64 | 1.45 | 0.55 | 0.59 |
| passed / doubted / refused by compose's check | 171 / 16 / 4 | 190 / 4 / 6 | 196 / 4 / 0 | 197 / 3 / 0 |
| serious per article, passed answers only | 0.333 | 0.300 | 0.077 | 0.081 |
| seconds an article, median | 2 | 1 | 10 | 20 |
| price an article | free | $0.002 | $0.008 | $0.033 |

- **Flash and Pro cannot be told apart**: Pro − Flash is +0.01 [−0.04, +0.06] serious mistakes per article.
- **Compose's check does not close the gap.** Among the answers it lets through, Flash-Lite still makes about four times as many.
- **By kind**, the two Flash-Lite runs against Flash: false notes 27 and 28 against 9, missing meanings 14 and 13 against 4,
  unnatural examples 8 and 7 against 0, wrong meanings 6 and 4 against 0, filler notes (mild) 88 and 109 against 22. What is
  left on Flash and Pro is mostly false notes and missing meanings.
- **The two Flash-Lite runs differ by more than chance**, −0.14 [−0.26, −0.03], and one kind of mistake explains it. The free key's
  Flash-Lite defined 12 of 20 Spanish words in Spanish, where the vocabulary asks for English; Google Cloud's defined none so, from
  identical requests. Compose's check doubts such an answer and asks the next model. Without this kind the two runs agree
  (−0.03 [−0.12, +0.07]) and Flash is still 0.24 [0.17, 0.32] better. Why the two services differ is not known. In November
  the prompt had brought this mistake to 2% ([`definition-language/`](../definition-language/README.md)).
- **The judge agrees with itself.** `judged/interim/` is an earlier judgment of three of the runs. On 97% of its 590 articles both
  judgments say the same about whether there is a serious mistake; 82 of the 91 articles it flagged were flagged again.

**Read by the session**, in `interim`: all 13 serious findings on Flash, all 17 on Pro and the first 45 on Flash-Lite. Most hold in
the languages it can check (*arrivederLa*, сёстры, *grand frère*, *ten stół*). The doubtful ones are mostly true remarks called too
serious, and Pro has the largest share of them (*der Finger*, *le pull*).

## What a prompt change can show

Simulated from these mistakes, the share of times 200 words confirm a drop:

| | serious mistakes halved | down by a third | with milder ones: down by a third |
| --- | ---: | ---: | ---: |
| on Flash-Lite | 95% | 63% | 99% |
| on Flash | 33% | 16% | 75% |

**Flash makes too few serious mistakes for a prompt to be tuned on it with this list.** Measure a change on Flash-Lite, or on words
chosen because they had the mistake, and use Flash to see that nothing gets worse.

## Prompt changes (24 Dec 2026)

Each change was tried on 90 words (`lists/<change>.json`, drawn by `lists.py`): 60 whose starter first draft had a serious
mistake of the kind the change is about, and 30 with none of that kind, spread over the vocabularies, none of them test words.
Old prompt against new, on Flash-Lite and on 3.8 Flash, each pair from one service and judged together. Kept only if the mistake
gets rarer on Flash-Lite by more than chance and nothing else gets worse.

### 1. Notes: rejected after two rounds

Round 1 (`prompts/notes.md`) replaced the notes rule with a list of what a note may say (the preposition or case the word takes,
an irregular form, whether it can be counted, the word it is confused with, a false friend, a register warning), "never repeat
the meaning, a translation or the gender", and "write a note only when you are sure it is true". Round 2 (`prompts/notes-2.md`)
replaced the last sentence with "most words need one note or none" and "test it on each of your own examples … if any of them
breaks it, leave the note out".

| | Flash-Lite, free key: old → new | 3.8 Flash: old → new |
| --- | ---: | ---: |
| round 1, serious false notes | 15 → 17 | 7 → 0 |
| round 1, serious per article | −0.10 [−0.24, +0.03] | −0.07 [−0.16, +0.01] |
| round 1, filler notes (severity 2) | 40 → 30 | 11 → 13 |
| round 2, serious false notes | 18 → 18 | 5 → 4 |
| round 2, serious per article | −0.01 [−0.17, +0.16] | +0.04 [−0.03, +0.13] |
| round 2, filler notes (severity 2) | 38 → 16 | 13 → 10 |

- **Flash-Lite moved its notes into the allowed kinds and got those wrong instead**: *das Paar* "takes a plural verb", *esperar*
  "takes *por*", *miesiąc* "takes the genitive in expressions of time", *istemek* "takes the accusative" with no word of definite
  objects. Several are contradicted by the article's own examples, which round 2 asked it to check; it did not.
- **The same old runs judged twice differ** (15 and 18 on Flash-Lite, 7 and 5 on Flash), so Flash's 7 → 0 was partly the judge.
- **Filler notes halve**, but they are mild, and the serious ones did not move. A rule Flash-Lite cannot check (is this true?)
  does not change what it believes.

### 2. Missing meanings: rejected after two rounds

Round 1 (`prompts/missing-meanings.md`) added "A use a learner meets every week is a sense, not a note: `aller` + infinitive,
`estar` + gerund, `get` in "get home"." Round 2 (`prompts/missing-meanings-2.md`) gave a procedure in its place: "say to yourself
five everyday sentences with this word … if one uses it in a meaning none of your senses covers, add that sense", with *pasar*
and *fertig* as examples (words in no list). The free key's allowance ended a third of the way into round 1's first run
(`missing-meanings-lite-old`, kept, not compared), so Flash-Lite ran on Google Cloud from here on.

| | Flash-Lite, Google Cloud: old → new | 3.8 Flash: old → new |
| --- | ---: | ---: |
| round 1, serious missing meanings | 49 → 42; −0.08 [−0.19, +0.03] a word | 14 → 11; −0.03 [−0.13, +0.06] |
| round 1, serious per article | −0.06 [−0.21, +0.10] | −0.10 [−0.24, +0.02] |
| round 2, serious missing meanings | 48 → 36; **−0.14 [−0.23, −0.06]** | 11 → 15; +0.04 [−0.06, +0.17] |
| round 2, serious false notes | 8 → 16; +0.09 [0.00, +0.18] | 9 → 8 |
| round 2, serious per article | +0.06 [−0.11, +0.25] | 0.00 [−0.12, +0.12] |

- **Round 2 found the meanings and paid for them**: on Flash-Lite, articles grew from 1.69 to 1.87 senses and 1.37 to 1.48 notes,
  and the new false notes (mostly "do not confuse with …") ate the gain. Flash gained nothing.
- **What stays missing is a second everyday meaning of a common word**, not a construction: *alt* "former" and "years old",
  *telefon* "a phone call", *lleno* "full after eating", *free* "not busy".

### 3. The right word: passed on its list, rejected on the test words

`prompts/right-word.md` adds one rule before "One sense per genuinely distinct meaning": "Every sense and every example is this
exact word, in this part of speech: `Gabel` is a fork you eat with, never `Gabelung` (where a road forks), and an example for
`брать` says `брать`, never `взять`." The kinds counted: wrong meaning, an example of another meaning, an example without the word.

| | Flash-Lite, Google Cloud: old → new | 3.8 Flash: old → new |
| --- | ---: | ---: |
| pair 1, serious of these kinds | 13 → 8 | 1 → 2 |
| pair 1, serious per article | −0.17 [−0.34, 0.00] | −0.06 [−0.14, +0.04] |
| pair 2 (`-old2`, `-new2`), serious of these kinds | 11 → 5 | |
| pair 2, serious per article | −0.07 [−0.25, +0.10] | |
| **both pairs, serious of these kinds** | **−0.06 [−0.13, −0.01] a word; −0.09 [−0.18, −0.01] on the words that had one** | |
| both pairs, serious per article | −0.11 [−0.24, +0.01] | |
| both pairs, serious false notes | −0.03 [−0.11, +0.04] | 5 → 4 |

- **The second pair was added because the first was on the edge**: the same two prompts on the same words, judged apart, the
  differences averaged word by word. The rule was decided before the second pair was read.
- **These mistakes are rarer than the starters suggested**: 60 words had one in the starters' first drafts, but only about 12 have
  one in a fresh Flash-Lite draft on today's prompt, and one on Flash. What the rule removes is mostly an example of another meaning
  or an example without the word (6 → 0 in pair 2); wrong meanings themselves stay about level.

**Then the 200 test words** (`judged/final/`, one judgment): the change against the shipped prompt on Flash-Lite (Google Cloud)
and Flash, and 3.1 Pro with the change.

| | Flash-Lite: shipped → change | 3.8 Flash: shipped → change | 3.1 Pro, change |
| --- | ---: | ---: | ---: |
| serious mistakes | 59 → 75; +0.08 [−0.02, +0.18] an article | 10 → 19; **+0.045 [+0.005, +0.09]** | 8 |
| serious false notes | 27 → 32 | 5 → 13; +0.04 [+0.005, +0.08] | 6 |
| the kinds the change is about | 4 → 3 | 0 → 1 | 0 |
| serious per article | 0.298 → 0.375 | 0.050 → 0.095 | 0.040 |

- **The kinds it is about hardly occur in everyday words**: 4 in 200 Flash-Lite articles and none in Flash's, so the change has
  nothing to remove there. Flash got worse by just more than chance, mostly in false notes, which the rule does not touch: one draw
  each, so this may be noise, but there is no gain to set against it. **Rejected; the shipped prompt is unchanged.**
- **The model comparison stands.** In this judgment Flash-Lite makes 0.28 more serious mistakes an article than Flash with the
  same prompt [0.19, 0.38]. Pro with the change makes fewer than Flash with it (−0.055 [−0.10, −0.01]); on the shipped prompt the
  two were level (+0.01 [−0.04, +0.06], `judged/models/`), and Pro costs four times as much.
- **Re-judged, the old runs score lower than in `judged/models/`** (Flash 0.050 against 0.075, Flash-Lite 0.298 against 0.308):
  counts compare only within one judgment.

## Why the free key's Flash-Lite defines Spanish in Spanish (24 Dec 2026)

The 20 Spanish test words, re-sent on the free key (`runs/spanish-*`), counted by compose's check ("reads as Spanish"):

| request | defined in Spanish |
| --- | ---: |
| as compose sends it (`flash-lite-a`, yesterday) | 12 of 20 |
| as compose sends it, again (`spanish-as-is`) | 13 |
| without the dictionary block (`spanish-no-block`) | 6 |
| with "A dictionary line in the request may define the word in another language: never copy it." in the definition rule (`spanish-prompt`, `prompts/dictionary-language.md`) | 9 |
| as compose sends it, Google Cloud (`flash-lite-b`) | 0 |

- **The dictionary block is half of it.** Its lines carry each entry's first definition, and for Spanish one dictionary
  defines in Spanish: *bailar* "Mover el cuerpo de forma rítmica, generalmente…" came back word for word. Without the block, 9 words
  stop and 2 start (exact McNemar p = 0.07).
- **The other half is the service.** With nothing Spanish in the message, the free key still defines 6 of 20 in Spanish, where
  Google Cloud defines none with the block. The free key's model behaves differently.
- **The prompt line helps too little to keep** (4 stop, none start, p = 0.13). Compose's check already passes such an answer to
  the next model, and the block's shape was measured for transcriptions (`experiments/dictionary-evidence/`), so neither changes.
- So a free-key run carries a few such mistakes in the Spanish words of a list; a pair of runs from that one service still compares.

## Does the dictionary's entry help? (24 Dec 2026)

"Add to my words" on a dictionary entry sends that entry to compose as a reference, under one of two treatments: *close to the
source* or *fill in the gaps* (the default). (This is how it worked when it was measured.) 60 words (`lists/dictionary-reference.json`, picked by the session before anything was
written: 20 with many meanings, 20 slang words or idioms, 20 plain nouns; Spanish 24, Russian 12, English 12, German 6, French 6)
were written without the entry and under each treatment, on Flash-Lite and 3.8 Flash, both on Google Cloud. The text was built
with the app's own functions: every compiled dictionary's section for the word, which the server cuts at 8,000 characters
(6 of the 60 are longer). Each model's three runs are one judgment (`judged/ref-lite/`, `judged/ref-flash/`).

**The rule, fixed before writing:** a treatment is kept if it makes fewer mistakes than no entry by more than chance on one model
and is not worse on the other; failing that, the same for the many-meanings words alone.

| per article | without | close to the source | fill in the gaps |
| --- | ---: | ---: | ---: |
| Flash-Lite, serious | 0.48 | 1.10; **+0.62 [+0.28, +0.98]** | 0.83; **+0.35 [+0.10, +0.62]** |
| Flash-Lite, with milder | 2.42 | 3.87; **+1.45 [+0.82, +2.13]** | 2.70; +0.28 [−0.17, +0.73] |
| Flash-Lite, doubted by compose's check | 1 of 60 | 10 | 13 |
| Flash-Lite, meanings | 1.7 | 4.4 | 2.5 |
| Flash, serious | 0.23 | 0.42; **+0.18 [+0.02, +0.37]** | 0.20; −0.03 [−0.15, +0.08] |
| Flash, with milder | 1.12 | 2.17; **+1.05 [+0.68, +1.43]** | 1.05; −0.07 [−0.37, +0.25] |
| Flash, meanings | 1.8 | 2.7 | 2.3 |

- **Close to the source is worse on both models.** It carries over rare and regional senses (*bosser* "to raise an anchor", *currar*
  "to swindle" for Spain, *прикольный* led by "mooring") and has no notes.
- **Fill in the gaps is worse on Flash-Lite and level on Flash.** On Flash-Lite the harm is copied definitions: a Spanish word
  defined in Spanish where English was asked for (17 against 1). Without that kind the two are level (+0.08 [−0.15, +0.32]).
- **Many-meanings words, fill in the gaps**: on Flash 10 → 5 serious, −0.25 [−0.50, 0.00] a word, and on Flash-Lite 16 → 19. The Flash
  interval ends at zero, so by the rule it does not pass, and it is one of twelve splits by kind, so one near miss is expected.
  It is the only sign of a gain.
- **Plain nouns get worse on Flash-Lite** (3 → 16 serious) and longer on both models (1.1 → 2.1 and 1.6 meanings).

**Read blind by the owner** (`read_references.py`, `judged/ref-reading/labels.json`): ten words, the three versions 3.8 Flash
wrote, unlabelled and shuffled.

| | without | close to the source | fill in the gaps |
| --- | ---: | ---: | ---: |
| best of the three | 4 | 0 | 6 |
| worst of the three | 0 | **10** | 0 |

Six against four between the other two is what chance gives. **The entry is no longer sent.** The owner's reason, from use: a dictionary
lists far too many meanings, and the model picks the useful few better by itself.

Limits: one draw a version; the vocabularies are the starters', which define Spanish in English, so a vocabulary that defines a
language in itself would not suffer the copied definitions; the judge is shown one of the same dictionaries' senses as a hint, which may
favour or count against an article built from it.

## Limits

- One judge, one prompt, and one run each of Flash and Pro.
- The Flash-Lite runs came from two services, so their difference is not a clean measure of chance.
- The free key's run is 9 words short, because its daily allowance ended.
- Ten words a language are an anecdote. Both Flash-Lite runs are worse than both stronger models in 13 of 20 languages, and nothing
  finer can be read from them.
- The words are everyday ones. Slang, idioms and rare words are not tested.
- The prompt changes were tried on 90 words each, one draw a prompt (two for change 3 on Flash-Lite), so a change of a third
  or less in one kind could be missed.

## Using it

```bash
P=.venv/bin/python; B=experiments/article-benchmark/bench.py
$P $B run --name new-notes --model gemini-3.8-flash --provider vertex --prompt my-prompt.md --against flash
$P $B write --name flash --model gemini-3.8-flash --provider vertex --dry-run    # how many calls, about how much
$P $B judge --name models --run flash-lite-a --run flash-lite-b --run flash --run pro
$P $B report --name models --against flash-lite-a --against flash-lite-b
```

- `run` writes the articles, judges them in one shuffled judgment together with the `--against` runs, and reports.
- `--words FILE` takes another list in the shape of `words.json`. `lists.py` draws the prompt changes' lists into `lists/`:
  60 words whose starter first draft had a serious mistake of the change's kinds and 30 with none (marked `had`).
- `report --different-requests` compares runs that were sent different messages, when the message is what is tested. The code that wrote
  the `ref-*` runs left with the feature and is in commit `1107009d`.
- Every command resumes. Paid calls stop before `--max-usd` (default $15) over all runs in `spend.jsonl`.
- **Compare only within one judgment**, and only runs sent the same messages: `report` refuses runs whose messages differ,
  which happens when a dictionary is installed in between.
- The free key serves 500 calls a day at about 8 a minute, so one Flash-Lite run takes about 25 minutes. With `--provider vertex` it
  takes about a minute and costs $0.50. Compare Flash-Lite runs only from the same service.

Tests: `.venv/bin/python -m pytest experiments/article-benchmark`. Spent: $27.65 on Google Cloud ($8.57 for the models, $16.45 for the prompt changes and the final runs, $2.63 for the dictionary's entry); the judge ran on the subscription.
