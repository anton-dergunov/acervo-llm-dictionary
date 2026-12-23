# Quality · what is still missing

Whether what Acervo's models write is right. This page says where each part stands and what to do next.
Each numbered file is one Claude Code session, and can be read on its own. The background, meaning what a good
article is, how to measure one and the papers behind it, is
[`../../research/article-quality.md`](../../research/article-quality.md).

## Where things stand

Numbers from the owner's server are from 23 Dec 2026.

| Part | What we know | What is missing | Session |
| --- | --- | --- | --- |
| **Facts in an article**: script, gender, pronunciation, readings | Checked by rules and dictionaries on every word | A Japanese word may have no reading; Vietnamese tones are not checked | [1](1-readings-and-tones.md) |
| **Which model writes articles** | For stories and loops, a stronger model makes half the mistakes. For articles nobody has measured it | A test we can repeat, and the comparison | [2](2-article-test.md) |
| **Meanings, notes and examples** | In the starters, 19% of first drafts had a serious mistake here, most often a false note. The starters were corrected; the prompt that made the mistakes was not | A round of prompt changes | [3](3-compose-prompt.md) |
| **The owner's own words** | 1,531 Spanish and English words, written before any of today's checks | Nobody has looked for mistakes in them | [4](4-own-words.md) |
| **Clips** | 413 clips, on 340 of 957 Spanish words | How many are good, and whether better search and a better prompt would find more | [5](5-clip-prompt.md) |
| **"Add to my words"** from a dictionary | Built, and the owner dislikes the articles it makes | Whether the dictionary entry helps or hurts | [6](6-dictionary-reference.md) |
| Stories, loops, pictures, voices | Measured, and closed | Nothing | |

## Order

1. **Session 1** first: a small code change that depends on nothing.
2. **Sessions 2, 3, 6** in that order. Session 2 builds the test that 3 and 6 use.
3. **Sessions 4 and 5** at any time.

When a session is done, its result goes into the feature's own document and its file here is deleted.

## Not planned, and why

- **Better stories.** The model decides, not the prompt: four prompt rounds changed nothing measurable, and a
  stronger model halved the mistakes ([`../../features/stories.md`](../../features/stories.md), "What to expect
  from the writer"). Come back only if stories disappoint in use.
- **A study of translation lengths across languages**, to catch a clip translation that stops early. Only 1 of 413
  stored translations was cut short, and an exact rule catches it (session 5).
- **A clip-selection prompt written by the owner.** Settings ▸ Rules already reaches the clip selector.
- **A second judge over all the starters.** On a sample of 200, the first judge was wrong about 1% of the time
  ([`experiments/second-judge/`](../../../experiments/second-judge/README.md)).
- **Models voting on an answer, or reviewing their own.** No decision waits on it.
- **Listening to word and example recordings automatically.** You are there when they are made, and "Record again"
  is next to them ([`../../features/pronunciation.md`](../../features/pronunciation.md)).
- **Japanese and Korean pronunciation.** That is a feature, planned in [`../languages/readings.md`](../languages/readings.md).
