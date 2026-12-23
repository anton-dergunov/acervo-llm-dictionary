# The article test

**Question.** How many serious mistakes does a given model, with a given prompt, make in the articles of
200 fixed words? First use: which model should write articles?

**Answer so far (23 Dec 2026, provisional).** On today's prompt, **3.8 Flash makes about a sixth of 3.5 Flash-Lite's
serious mistakes**: 0.07 per article against 0.38. 3.1 Pro makes 0.09, no different from Flash, and costs four times as much.
A second Flash-Lite run, which shows how far the result moves by chance, is still to be written
([`docs/plans/quality/2-article-test.md`](../../docs/plans/quality/2-article-test.md), "Left to do").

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

## Results: three models on today's prompt (`judged/interim/`)

| | 3.5 Flash-Lite | 3.8 Flash | 3.1 Pro |
| --- | ---: | ---: | ---: |
| articles judged | 190 | 200 | 200 |
| serious mistakes per article | 0.384 | **0.065** | 0.085 |
| articles with one | 32.1% | 6.5% | 8.5% |
| difference from Flash-Lite | | −0.32 [−0.41, −0.23] | −0.30 [−0.40, −0.20] |
| severity 2 and 3 per article | 1.56 | 0.53 | 0.59 |
| passed / doubted / refused by compose's check | 171 / 16 / 4 | 196 / 4 / 0 | 197 / 3 / 0 |
| serious per article, passed answers only | 0.298 | 0.066 | 0.086 |
| seconds an article, median | 2 | 10 | 20 |
| price an article | free key | $0.008 | $0.033 |

- **Flash and Pro cannot be told apart**: Pro − Flash is +0.02 [−0.03, +0.07] serious mistakes per article.
- **Compose's check does not close the gap.** Among the answers it lets through, Flash-Lite still makes over four times as many.
- **By kind**, Flash-Lite against Flash: false notes 25 and 9, missing meanings 13 and 4, wrong meanings 5 and 0, unnatural
  examples 7 and 0, filler notes (mild) 86 and 21. What is left on Flash and Pro is mostly false notes.
- **Flash-Lite defines Spanish words in Spanish again**: 12 of 20, where the vocabulary asks for English; Flash and Pro never.
  Compose's check doubts such an answer and asks the next model. The November fix had brought this to 2%
  ([`definition-language/`](../definition-language/README.md)). The cause is not known. Two things differ from that
  measurement: the message now lists dictionary lines, some with Spanish definitions, and this test sends no meaning hint.
  Without this kind of mistake the difference between Flash and Flash-Lite is still −0.25 [−0.33, −0.17].

**Read by the session.** All 13 serious findings on Flash, all 17 on Pro and the first 45 on Flash-Lite. Most hold in the
languages it can check (*arrivederLa*, сёстры, *grand frère*, *ten stół*). The doubtful ones are true remarks called too
serious, and Pro has the largest share of them (*der Finger*, *le pull*), so the two strong models are, if anything, judged harshly.

## Limits

- One judge, and one run each of Flash and Pro.
- Ten words a language are an anecdote. Flash-Lite is worst in 15 of 20 languages, and nothing finer can be read from them.
- The words are everyday ones. Slang, idioms and rare words are not tested.
- Flash-Lite's run is 9 words short, because the free key's daily allowance ended.

## Using it

```bash
P=.venv/bin/python; B=experiments/article-benchmark/bench.py
$P $B run --name new-notes --model gemini-3.8-flash --provider vertex --prompt my-prompt.md --against flash
$P $B write --name flash --model gemini-3.8-flash --provider vertex --dry-run    # how many calls, about how much
$P $B judge --name models --run flash-lite-a --run flash-lite-b --run flash --run pro
$P $B report --name models --against flash-lite-a --against flash-lite-b
```

- `run` writes the articles, judges them in one shuffled judgment together with the `--against` runs, and reports.
- `--words FILE` takes another list in the shape of `words.json`.
- Every command resumes. Paid calls stop before `--max-usd` (default $15) over all runs in `spend.jsonl`.
- **Compare only within one judgment**, and only runs sent the same messages: `report` refuses runs whose messages differ,
  which happens when a dictionary is installed in between.
- The free key serves 500 calls a day at about 8 a minute, so one Flash-Lite run takes about 25 minutes.

Tests: `.venv/bin/python -m pytest experiments/article-benchmark`. Spent: $8.11 on Google Cloud; the judge ran on the subscription.
