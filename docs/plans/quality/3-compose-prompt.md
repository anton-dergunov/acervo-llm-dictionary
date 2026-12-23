# Session 3 · Improve the article prompt: false notes and wrong meanings

**Goal.** Fewer serious mistakes in new articles, by changing `prompts/acervo_compose.md`; then a recommendation of which model to use.

**Why.** A judge read all the starter articles and found the same few mistakes again and again. We corrected the
starters, but the prompt that produced the mistakes is unchanged, so every new word can still get them.

**Why after session 2.** A prompt change cannot be judged without the test. A prompt is also tuned for one model, so we first need
to know which. Session 2 compares the models on the old prompt, so this session ends by comparing them again on the new one.

## Steps

Try three changes, one at a time:

1. **Notes.** List what a note may say: the preposition or case a word takes, an irregular form, whether it can be
   counted, the word it is confused with, a false friend, a warning about register. Add: never repeat the meaning or the
   gender, and leave a claim out unless you are sure it is true of this language.
2. **Missing meanings.** "A use a learner meets every week is a sense, not a note."
3. **The right word.** "Every sense and every example is this exact word, in this part of speech."

For each change:

- Write about 60 words that had the mistake and 30 that had none, with the old prompt and the new, on Flash-Lite and on
  the best model from session 2.
- Keep the change only if the mistake becomes rarer by more than chance, and nothing else gets worse.

Then run session 2's full comparison with the final prompt.

**Done when** each change is kept or rejected with its number, and [`../../providers.md`](../../providers.md) ("Orders") and
[`../../features/capture.md`](../../features/capture.md) say which model to put first for articles. Stop after two rounds that change
nothing: in stories, four rounds taught no more than two would have.

**Cost.** About $10 of the Google credits, the second comparison included.

## Details

- **What the judge found** in 10,172 first drafts (severity 3: a learner would learn something false, or miss an everyday meaning):

  | mistake | severity 3 | typical case |
  | --- | ---: | --- |
  | false note | 955 | *parce que* "becomes *parc'qu'*"; "unlike Spanish, *snow* is uncountable" |
  | unnatural example | 351 | a sentence no native speaker would say |
  | wrong meaning | 350 | *Gabel* (fork) given the meaning of *Gabelung* (a fork in a road) |
  | missing meaning | 198 | *aller* + infinitive, *estar* + gerund, left in a note |
  | example without the word | 97 | an example of брать that says *взять* |

- **Which words had each mistake:** `experiments/compose-judge/runs/full/report.json`, under `keys[<kind>][<vocabulary>]`.
- **Filler notes** (half of all articles) are mild, but change 1 should reduce them too. Count them.
- **The prompt is written for Flash-Lite to follow literally.** Say exactly what to write; do not add general advice. It is
  already 15,900 bytes, so prefer replacing words to adding them.
- **Not worth prompt space:** meanings split too finely, a `shortGloss` that does not match, marginal meanings. All are mostly mild.
- Run `RUN_LIVE_COMPOSE_TESTS=true` after each kept change.
