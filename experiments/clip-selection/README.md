# Which prompt chooses the best clip?

**Status:** measured 29 December 2026. $18.30 on Google Cloud, and about $20 at list price for the judge, on the Claude subscription.

When a word is saved, the clip corpus returns 20 passages in which somebody really says it, and one model call picks at most one for each meaning, or none. This experiment asks which prompt picks best.

| `gemini-3.8-flash`, words nothing was tuned on | Words | Points before | **Points now** | Difference, with 95% interval | Good clips among the chosen |
| --- | ---: | ---: | ---: | --- | --- |
| Spanish | 32 | 0.681 | **0.755** | +0.074 (0.000 to +0.160) | 88% → 97% |
| English | 12 | 0.632 | **0.670** | +0.038 (−0.045 to +0.142) | 77% → 87% |
| Chinese | 8 | 0.740 | **0.833** | +0.094 (+0.016 to +0.188) | 78% → 88% |
| 16 other languages | 64 | 0.449 | **0.493** | +0.044 (−0.002 to +0.094) | 72% → 74% |
| All of them | 116 | | | +0.055 (+0.022 to +0.093) | |

- **The new prompt is better on the stronger model**, a little in every group. In Spanish alone the interval ends on the line: with other random draws its lower end is between 0.000 and +0.004.
- **On `gemini-3.5-flash-lite` nothing is shown**: +0.017 (−0.058 to +0.094). In Spanish it scored lower (−0.031, −0.122 to +0.066) and chose more wrong clips, 8% instead of 1%.
- **The model matters more than the prompt.** On the same unseen words Flash-Lite chooses 8 to 23% wrong clips except in Chinese, and Flash at most 3%.
- **What helped:** showing what is said before and after a passage, and not telling the model that refusing is usually right. **What did not:** a written verdict on every candidate, and fewer candidates.

## What counts

The judge is that of the corpus's [judged clips](https://github.com/anton-dergunov/spoken-usage-retrieval/blob/main/evaluation/clips-v1/README.md): Claude Opus 5.6 grades every clip good, usable or bad, and says which meaning it shows. Every clip is judged twice, and a third time where the two differ.

| Chosen for a meaning | Points |
| --- | ---: |
| A good clip of this meaning | 1 |
| A usable one | 0.25 |
| Nothing | 0 |
| A bad one, or one of another meaning | −1 |

The points of a word are the mean over its meanings, because a word is the unit of evidence. Two prompts are compared on the same words, and the interval is a paired bootstrap over them.

**Words.** 164 from the starter vocabularies, drawn with a fixed seed, three in four with several meanings. 48 to work with (28 Spanish, 12 English, 8 Chinese), 52 of the same languages for one final look, and 4 in each of 16 other languages. The Spanish ones include the 40 judged before. The candidates come from a copy of the server's index of 29 December 2026 (383 Spanish videos, 152 English, 98 Chinese, 10 to 21 in each other language), through Acervo's own corpus client.

**The requests are the shipped ones.** `build_request` and `parse_reply` are Acervo's, one model is asked at a time, and what ships was compared with what was tested: the same request for all 164 words.

## The versions

On the working words, points and the difference from the old prompt:

| | `gemini-3.8-flash` | `gemini-3.5-flash-lite` |
| --- | --- | --- |
| Old prompt | 0.611 | 0.558 |
| `new`: right language first, then understood alone, the meaning, and how well it shows the word | 0.600, −0.011 (−0.045 to +0.020) | 0.570, +0.012 (−0.046 to +0.073) |
| `context`: `new`, and what is said before and after | 0.589, −0.021 (−0.058 to +0.012) | 0.569, +0.011 (−0.042 to +0.063) |
| `checked`: `context`, and a written verdict on every candidate first | 0.580, −0.030 (−0.086 to +0.017) | 0.477, −0.081 (−0.171 to −0.002) |
| `no-provenance`: `context` without channel, speech style, kind of caption, reason for the cut | 0.618, +0.007 (−0.034 to +0.048) | 0.587, +0.029 (−0.027 to +0.086) |
| `definition-only`: `context` without translations of the meaning | 0.572, −0.039 (−0.089 to +0.006) | 0.621, +0.063 (+0.012 to +0.123) |
| `ten`: `context` with 10 candidates | 0.568, −0.043 (−0.101 to +0.006) | 0.537, −0.021 (−0.080 to +0.038) |
| `keen`: `context`, and refusing is no longer called the usual answer | 0.636, +0.026 (−0.016 to +0.068) | 0.570, +0.012 (−0.059 to +0.084) |
| **`final`**: `keen` and `no-provenance` together (**ships**) | **0.645**, +0.034 (−0.023 to +0.100) | 0.569, +0.010 (−0.067 to +0.089) |

`checked`, `no-provenance`, `definition-only`, `ten` and `final` ran once on Flash, everything else twice.

- **The stronger model was already careful.** With the old prompt 90% of its clips were good. It lost points by refusing: for 27% of the meanings that had a good clip it chose none, or a lesser one. The old prompt called nothing "very often the right answer", which was true of the corpus it was written for.
- **Context makes the model stricter.** On Flash 97% of the chosen clips were good, and fewer were chosen. Together with `keen` the strictness costs less.
- **The written verdict** took Flash 32 seconds instead of 20 and made Flash-Lite clearly worse.
- **Ten candidates were too few.** 40 were not tried: a good clip was usually among the 20, and the model did not take it.
- **The order of the candidates sways Flash-Lite.** Asked twice in the same order it gives the same answer for 85% of the meanings, in another order for about 60%. The points do not change. This was not tested on Flash.

**Translations are as complete as before.** The same call also translates the clip it chose, so both prompts went through the [translation test](../clip-translation/README.md) again: 13 passages and languages, twice.
No translation lost a large part. Every part was there in 17 of 20 with the new prompt and 20 of 22 with the old one on Flash, and in 23 of 23 and 19 of 22 on Flash-Lite.

## The language question

The owner's first wish is that a clip is correct language. The judge had been told that untidy speech is no fault, so two answers were added to its reply: is the language `correct`, does it have `slips`, or is it `broken`; and is the word `shown`, `used` or `barely` there.

**Adding them did not move the grades.** On the 50 random clips the owner had judged for the corpus, good or usable against bad, the kappa is 0.63, as before. With its own old answers the judge agrees at 0.82.

**But the owner and the judge do not agree on what is broken.** The owner answered the new questions for 40 Spanish clips, half of them `broken` for the judge. A kappa of 0.5 was needed; it was 0.15. The question was then reworded, so that one wrong ending is a slip and loose pieces without a sentence are broken. The kappa was 0.01.

So the rule fixed beforehand applies: **broken language is reported and does not decide.** In the first plan it counted as wrong.

- With it, the result would look better: +0.097 (+0.053 to +0.146) for Flash over all unseen words.
- By the judge's answer, the share of chosen clips with broken language fell from 4% to 1% in Spanish and from 10% to 3% in the 16 other languages. This is an indication, not a measurement.
- The owner called their own labels noisy, and the judge's readings of one clip often differ too. "Broken" may simply be hard to say of a transcript of free speech.
- Rewording was to use one half of the labels and be checked on the other. All disagreements had been read before, so that check was weaker than planned. It failed anyway.
- For `shown` against the rest the kappa is 0.47.

## Clips that changed

Spanish test words, `gemini-3.8-flash`:

| Word | Before | Now |
| --- | --- | --- |
| *dulce* | *me gusta desayunar algo dulce* | *m pensé que esta manzana sería muy ácida pero está muy dulce* |
| *farmacia* | *Sobre esa farmacia circulaba una historia.* | *En la actualidad, por supuesto que hay clínicas, farmacias y hospitales en Cabo Verde, pero tradicionalmente las personas consumen muchísima medicina herbal.* |
| *cansado* | *Pero estaba un poco cansado, entonces dormí otros 10 minutos.* | *Bueno, estamos muy cansados porque hemos caminado mucho por diferentes barrios.* |
| *amable* | *Es muy amable y siempre me regala algo.* | *Aida estaba durmiendo. No me parece muy amable por tu parte.* (**worse**) |

## Why words have no clip

616 of the owner's Spanish words had none. Searched in the same index, with today's ranking:

| Candidates found | Spanish | English |
| --- | ---: | ---: |
| None | 227 | 293 |
| 1 to 4 | 160 | 199 |
| 5 to 19 | 134 | 72 |
| 20 | 93 | 9 |
| The search was refused (more than five words) | 2 | 1 |

So the corpus is the limit for most of them, and 227 Spanish words now have five passages or more to choose from. English was never searched before.

## Limits

- **The judge does not hear**, and its agreement with a person was measured in Spanish only. For the other languages the numbers say what the judge thinks.
- **Few words.** 32 Spanish words and 12 or 8 of a language cannot show a small difference. 25 of the 32 Spanish words scored the same with both prompts.
- **Nine versions were compared** on the working words, so the best looks better there than it is. The test words are free of this, and are used up now: the next round draws new ones.
- **The test words were not quite untouched.** While planning, Claude had seen some labels and one text of *aceite*.
- **Pooling all unseen words was not planned.** The rule asked for Spanish.
- **Beginner's words.** They come from the starter vocabularies, with definitions in English (in Spanish for English words). The owner's own words are rarer.
- Flash-Lite was asked through Google Cloud. The free key may answer differently.

## Run it again

After the corpus has grown. A new round needs new words, so copy this directory's scripts and prompts to a new one, and change the seed in `config.json`.

```text
speech-retrieval serve --data-dir <this directory>/data --port 8797 --no-web     # over a copy of the server's index

P=.venv/bin/python; D=experiments/clip-selection
export SPOKEN_USAGE_RETRIEVAL=<checkout of the corpus's repository>      # its judged clips and labelling page
$P $D/prepare.py words
$P $D/prepare.py candidates --unwanted <private word list>
$P $D/judge.py candidates                                      # --dry-run counts the calls first
$P $D/choose.py --arm final --split work                       # an arm of arms.json; --dry-run as well
$P $D/choose.py --arm final --split few --repeats 1
$P $D/judge.py chosen
$P $D/report.py                                                # and --test shipped final, --show, --save
```

Everything goes on after an interruption and asks only for what is missing. `report.py` and `owner_task.py report` ask no model.

| File | Content |
| --- | --- |
| `config.json`, `arms.json`, `arms/` | seeds, sizes, points, cap; the versions and their prompts |
| `words.json`, `candidates.jsonl` | the words with their meanings, and up to 40 candidates each |
| `judge-prompt.md`, `judgements.jsonl`, `judge-replies.jsonl` | the judge's prompt, its answers in every pass, and the raw replies |
| `judge-prompt-2.md` | the reworded language question, asked only for the owner's 40 clips |
| `check.json` | that the added questions did not move the grades |
| `owner-labels.json` | the owner's 40 answers |
| `runs/` | every reply of every version, with what was chosen, tokens, time and cost |
| `results.json`, `words-without-a-clip.json` | every number above |
