# Quality · what is still missing

Whether what Acervo's models write is right. This page says where each part stands and what to do next.
Each numbered file is one Claude Code session, and can be read on its own. The background, meaning what a good
article is, how to measure one and the papers behind it, is
[`../../research/article-quality.md`](../../research/article-quality.md).

## Where things stand

Numbers from the owner's server are from 23 Dec 2026.

| Part | What we know | What is missing | Session |
| --- | --- | --- | --- |
| **Facts in an article**: script, gender, pronunciation, readings | Checked by rules and dictionaries on every word, Japanese readings and Vietnamese tones included ([`capture.md`](../../features/capture.md), "Compose's checks") | Nothing | |
| **Which model writes articles** | 3.8 Flash, first in the order: about a fifth of Flash-Lite's serious mistakes, and 3.1 Pro no fewer at four times the price ([`capture.md`](../../features/capture.md), "Which model to put first") | Nothing | |
| **Meanings, notes and examples** | In the starters, 19% of first drafts had a serious mistake here, most often a false note; the starters were corrected. Three prompt changes aimed at false notes, missing meanings and the wrong word were measured and none is kept ([`article-benchmark/`](../../../experiments/article-benchmark/README.md), "Prompt changes") | Nothing planned: a stronger model is the lever | |
| **The owner's own words** | 9.8% of 1,535 articles taught something false; all corrected on 24 Dec 2026 ([`own-words/`](../../../experiments/own-words/README.md)) | Nothing | |
| **Clips** | 413 clips, on 340 of 957 Spanish words | How many are good, and whether better search and a better prompt would find more | [5](5-clip-prompt.md) |
| **"Add to my words"** from a dictionary | Sends the word alone: the dictionary's entry made no article better ([`capture.md`](../../features/capture.md), "A dictionary's entry is not sent") | Nothing | |
| Stories, loops, pictures, voices | Measured, and closed | Nothing | |

## Order

Session 5 is the only one left, at any time.

When a session is done, its result goes into the feature's own document and its file here is deleted.

## Not planned, and why

- **Sending a dictionary's entry to compose again**, for words with many meanings or from better dictionaries. An article wants the few most
  useful meanings, and the models choose those better than a complete list does.
- **Better stories.** The model decides, not the prompt: four prompt rounds changed nothing measurable, and a
  stronger model halved the mistakes ([`../../features/stories.md`](../../features/stories.md), "What to expect
  from the writer"). Come back only if stories disappoint in use.
- **More prompt rounds for articles.** Rules on notes, missing meanings and the right word moved little on Flash-Lite: it
  wrote its false notes in the allowed kinds instead, and a rule it cannot check (is this true?) does not change what it believes.
  Flash makes a fifth as many mistakes ([`experiments/article-benchmark/`](../../../experiments/article-benchmark/README.md)).
- **A study of translation lengths across languages**, to catch a clip translation that stops early. Only 1 of 413
  stored translations was cut short, and an exact rule catches it (session 5).
- **A clip-selection prompt written by the owner.** Settings ▸ Rules already reaches the clip selector.
- **A second judge over all the starters.** On a sample of 200, the first judge was wrong about 1% of the time
  ([`experiments/second-judge/`](../../../experiments/second-judge/README.md)).
- **Models voting on an answer, or reviewing their own.** No decision waits on it.
- **Listening to word and example recordings automatically.** You are there when they are made, and "Record again"
  is next to them ([`../../features/pronunciation.md`](../../features/pronunciation.md)).
- **Japanese pitch accent.** It is looked up and not written by a model ([`../../features/articles.md`](../../features/articles.md), "Japanese").
