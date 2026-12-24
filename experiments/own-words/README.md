# The owner's own words: how many articles teach something false?

**Question.** The owner's 1,535 articles were mostly written in September 2026, before compose checked its answers. How many
teach something false, and what corrects them?

**Answer (24 Dec 2026).** **151 of 1,535 (9.8%) taught something false**, and 55 lacked an everyday
meaning. All were corrected or added the same day.

| | Articles | Teach something false | Lack an everyday meaning |
| --- | ---: | ---: | ---: |
| Spanish | 957 | 99 (10.3%) | 50 (5.2%) |
| English | 574 | 50 (8.7%) | 5 (0.9%) |
| Chinese | 4 | 2 | 0 |

An article is counted when the judge found a serious mistake and the corrector agreed. One article can be in both columns.

## Method

- **Words.** Every live word of the Spanish, English and Chinese vocabularies. The installed Japanese starter had been reviewed already.
- **Free fixes first**, so that the judge does not report them: 91 genders on words that take none, `θ` to `s` in 115 Spanish
  transcriptions (the vocabulary is Argentine), and the article taken out of 23 transcriptions.
- **Judge.** Claude Sonnet 5.6 with [`rubric.md`](rubric.md), one article a request, through [`article-benchmark/`](../article-benchmark/README.md)'s calls. The
  rubric is that experiment's for an advanced learner who chose the words: a rare, slang or regional meaning is not a mistake.
  Only text a model wrote is judged. The owner's sentences and the clips are shown as context.
- **The changed rubric was checked** on the 40 calibration drafts: as read by the session, it names 27 or 28 of 30 known mistakes and raises
  nothing serious in the 10 clean drafts.
- **Corrector.** Claude Opus 5.6 with [`correct.md`](correct.md): for each serious finding, agree or reject, and the smallest replacement. The model that
  judges is not the one that corrects. An edit that does not fit the article is refused by rule and asked again.
- **Second reading.** The judge read all 200 corrected articles again. What it found joined the list and was settled the same way.
- **Read by people.** The session read every correction, and the owner spot-checked them before anything was saved.

## Results

- **False notes lead**: 71 of the 151 articles, then a cut `primaryGloss` (34), wrong glosses (16), transcriptions (12) and wrong meanings (8).
  Many false notes are about where a word is used: Spain for a word only Argentina uses, or the reverse.
- **A cut `primaryGloss` is a rule's work.** An early script had kept one word of a longer gloss: *quinientos* as "five", *acostarse* as
  "bed". The judge called some serious, some mild, and missed others. `cut_gloss` found 52 still left, and the corrector completed 47 of them.
- **The rate is a floor.** On the second reading the judge raised something serious in 15 of 200 articles, mostly a mistake it had missed the
  first time.
- **The corrector rejected 17 findings**, mostly true remarks called too serious, or usage that holds in another region.
- **Missing meanings are a Spanish matter**, usually a common Argentine one: *la cueva*, *la peña*, *salado*. 63 were added to 56 words.
- Milder findings are in `judged/all/faults.jsonl`, on 656 articles. They were not corrected.

## Limits

- One judge and one run. The corrector sees the judge's claim, so its agreement is not independent evidence.
- Four Chinese words are no rate.
- The rate does not compare with the starters' or with the article test's: another rubric, other words.

## Files

`own_words.py` (every step, and the rules), `rubric.md`, `correct.md`, `test_own_words.py`. `judged/` (findings), `corrections.jsonl`,
`recheck.jsonl` and `rules.jsonl` (the answers, with old and new text). `out/`, which holds the owner's whole graph, is ignored. The script that
saved the corrections was used once and removed.

The judge would have cost $14.84 at list price. Both models ran on the subscription.
