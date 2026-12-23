# The article test

**Question.** How many serious mistakes does a given model, with a given prompt, make in the articles of
200 fixed words? First use: which model should write articles?

**Answer (23 Dec 2026).** On today's prompt, **3.8 Flash makes about a fifth of 3.5 Flash-Lite's serious mistakes**: 0.08 per
article against 0.38, the mean of two Flash-Lite runs. 3.1 Pro also makes 0.08 and costs four times as much as Flash. What to
recommend to users waits for the new prompt ([`docs/plans/quality/3-compose-prompt.md`](../../docs/plans/quality/3-compose-prompt.md)).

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

## Limits

- One judge, one prompt, and one run each of Flash and Pro.
- The Flash-Lite runs came from two services, so their difference is not a clean measure of chance.
- The free key's run is 9 words short, because its daily allowance ended.
- Ten words a language are an anecdote. Both Flash-Lite runs are worse than both stronger models in 13 of 20 languages, and nothing
  finer can be read from them.
- The words are everyday ones. Slang, idioms and rare words are not tested.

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
- The free key serves 500 calls a day at about 8 a minute, so one Flash-Lite run takes about 25 minutes. With `--provider vertex` it
  takes about a minute and costs $0.50. Compare Flash-Lite runs only from the same service.

Tests: `.venv/bin/python -m pytest experiments/article-benchmark`. Spent: $8.57 on Google Cloud; the judge ran on the subscription.
