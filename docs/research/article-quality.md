# Article quality · what good means, how to measure it, and what the literature says

This page is the background the work on quality relied on. The choice of clips was measured
in [`experiments/clip-selection/`](../../experiments/clip-selection/README.md), and what was considered and left out is in
[`../plans/README.md`](../plans/README.md). The checks as built are in [`../features/capture.md`](../features/capture.md), "Compose's checks".

## What a good article is

The criteria are written down in [`experiments/compose-judge/rubric.md`](../../experiments/compose-judge/rubric.md), which
also names the kinds of mistake. In short: a few everyday meanings, each defined truly and plainly; natural examples that
use the word in that meaning; notes that are true and say something the rest does not.

One distinction organises everything else:

- **A field with a right answer** (transcription, reading, gender, script, language) wants a source and a comparison: a rule,
  a dictionary, the spelling.
- **A field that is a matter of judgement** (definition, example, note) wants a rubric and a reader, with all the noise that brings.

Asking "which article is better?" about fields that have a right answer measures nothing.

## How an answer is checked while it is written

- **A failed check asks another model.** The check runs inside the chain, so a wrong answer moves on to the next model in the owner's
  order. That raises quality without a vote, and one model still wrote the record.
- **Four things a check can do:** correct the field where a right form exists; drop the field where it is decoration; prefer another
  model's answer where the judge can be wrong (a dictionary, a language identifier); refuse only where no article could be built.
- **Checking is not constrained decoding.** A schema guarantees the shape and never the content, which is a reason to check the content afterwards.
- **Showing the model a dictionary's transcriptions works** when it is told they may be wrong, but the check that uses the same dictionary is then no longer independent
  ([`experiments/dictionary-evidence/`](../../experiments/dictionary-evidence/README.md)).

## What measuring has taught

**About judges**

- **Do not ask which of two similar texts is better.** Given two samples from the same prompt, the owner still preferred one half the time,
  and agreement with a judge model was at chance ([`experiments/compose-lesson-line/`](../../experiments/compose-lesson-line/README.md)). Ask for
  serious mistakes instead, from a closed list plus a way to name a new kind.
- **If you must compare pairs,** offer "different, neither better", include unlabelled pairs from the same source, and shuffle the sides. People favour a side too.
- **A judge is noisy.** About a third of its findings come and go between runs. Compare only within one judging run, on the same words.
- **Check a judge against known mistakes before using it.** Recall ranged from 0.39 to 0.68 across models and rubrics
  ([`experiments/writer-faults/`](../../experiments/writer-faults/README.md)). On articles, Claude Sonnet 5.6 named 29 of 30
  ([`experiments/article-benchmark/`](../../experiments/article-benchmark/README.md)).
- **A second reading finds more.** Reading 200 corrected articles again, the judge raised something serious in 15, mostly a mistake it had
  missed the first time, so a rate from one reading is a floor ([`experiments/own-words/`](../../experiments/own-words/README.md)).
- **Let one model judge and another correct,** and let the corrector reject a claim. Then look for a rule behind the findings: the judge
  called one mechanical fault serious, mild or nothing, and a rule found every case.
- **Use a judge from another family than the writer.** Then read its disagreements: half of the second judge's were its own mistakes
  ([`experiments/second-judge/`](../../experiments/second-judge/README.md)).

**About experiments**

- **Measure the noise first.** Run the baseline twice. An effect smaller than the difference between the two is not an effect.
- **Write down what would count as success before running**, and report the bars that were missed.
- **Try the model before the prompt.** For stories, four prompt rounds changed nothing measurable, and a stronger model halved the mistakes.
- **Ground truth before comparisons.** Two versions that share a mistake look equal: both wrote `/ˈaska/` for *el asco*.
- **A mistake no metric names cannot be reported.** A prompt rewrite made a model copy passages instead of translating them, and the experiment had no column for it
  ([`experiments/clip-translation/`](../../experiments/clip-translation/README.md)).
- **Look at real traffic before designing a study.** 413 stored clip translations answered a question for which a study over public corpora had been planned.

**About asking a model again**

- **Asking the same model again does not reveal a confident mistake.** Flash-Lite wrote `/ˈaska/` 6 times of 6, so agreement with itself proves nothing.
  Two other models were right every time.
- **A silent miss looks like an empty source.** The dictionary look-up once missed every noun stored with its article (*la azafata*), and nothing failed.

## The papers

| paper | what it says | what it means here |
| --- | --- | --- |
| [2601.01842](https://arxiv.org/abs/2601.01842) · Towards Automated Lexicography | Judges learner's-dictionary definitions on truthfulness, coverage, sense specificity and house rules | Where the rubric's criteria for definitions come from |
| [2410.03182](https://arxiv.org/abs/2410.03182) · Bilingual example sentences | Examples get worse in languages with less data; human raters agree little | Expect disagreement about examples, and measure per language |
| [2404.06224](https://arxiv.org/abs/2404.06224) · Dictionary example sentences | Generated examples are often preferred to a published dictionary's | Measure before improving |
| [2310.01798](https://arxiv.org/abs/2310.01798) · LLMs cannot self-correct reasoning yet | Revising with no outside feedback can make an answer worse | Do not ask a model to review its own article |
| [2305.11738](https://arxiv.org/abs/2305.11738) · CRITIC | Revising from what a tool reports does help | A repair should start from a failed check |
| [2309.11495](https://arxiv.org/abs/2309.11495) · Chain-of-Verification | Questions answered without seeing the draft catch more | Ask "how is *asco* said?", not "is this right?" |
| [2305.14251](https://arxiv.org/abs/2305.14251) · FActScore | Splits a text into single facts and scores each | Judge a note or a gloss, not a whole article |
| [2303.08896](https://arxiv.org/abs/2303.08896) · SelfCheckGPT | Invented answers differ between samples | `/ˈaska/`, 6 of 6, is a counterexample |
| [2306.13063](https://arxiv.org/abs/2306.13063) · Can LLMs express their uncertainty? | Stated confidence is poorly calibrated | Do not ask a model how sure it is |
| [2404.13076](https://arxiv.org/abs/2404.13076) · Evaluators favour their own generations | Judges recognise and prefer their own text | A judge is never one of the writers |
| [2410.21819](https://arxiv.org/abs/2410.21819) · Self-preference bias | Judges prefer text that looks familiar to them | A judge may measure fluency, not truth |
| [2305.05176](https://arxiv.org/abs/2305.05176) · FrugalGPT | Cheap model first, stronger one when needed | What the chain does once checks can fail an answer |
| [2406.04692](https://arxiv.org/abs/2406.04692) · Mixture-of-Agents | Several models together beat one | The case for combining models |
| [2502.00674](https://arxiv.org/abs/2502.00674) · Self-MoA | Several samples of one strong model often beat a mix | The case against. Writing wants the best model; checking wants an independent one |
| [2408.02442](https://arxiv.org/abs/2408.02442) · Let Me Speak Freely? | Strict output formats make reasoning worse | Agrees with the decision against constrained decoding |
| [2504.13079](https://arxiv.org/abs/2504.13079) · Conflicting evidence in RAG | A source that contradicts the model hurts more than an irrelevant one | How a dictionary entry can make an article worse |
| [2312.10997](https://arxiv.org/abs/2312.10997) · RAG survey | An overview, including retrieval that harms | Background for the same question |
| [2606.11639](https://arxiv.org/abs/2606.11639) · IPA transcription bias | Scores a transcription while tolerating similar sounds | `/ˈas.ko/` and `/ˈasko/` are both right |
| [1708.01464](https://arxiv.org/abs/1708.01464) · Multilingual G2P | Derives pronunciation from spelling | The alternative where no dictionary holds a word |
