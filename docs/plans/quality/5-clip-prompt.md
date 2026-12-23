# Session 5 · Find and choose better clips

**Goal.** Better clips from Acervo's side: what it searches for, and the prompt that chooses. And a test that can be run again
whenever the clip corpus improves.

**Why.** When a word is saved, Acervo asks the clip corpus (`spoken-usage-retrieval`) for sentences where real people say it,
and a model picks at most one per meaning, or none. Nobody has measured whether the picks are good. 340 of 957 Spanish words
have a clip, and for the other 617 we do not know whether the corpus had nothing or Acervo missed something good.

The corpus itself will improve a lot soon, in its own repository. This session is about the other half, which that work will not fix.

## Steps

1. **See where we are.**
   - Claude judges the 413 stored clips: is it the right meaning, can you follow it, is it natural, is it useful?
   - You label 60 of them without seeing Claude's answer, to check Claude.
   - Sort the 617 words without a clip: the corpus found nothing, it refused the search, or the model declined every candidate.
2. **Build the test.** Take 40 Spanish words, most with several meanings. Save the candidates the corpus returns for each, so every prompt sees the
   same ones. Two numbers: how many chosen clips are good, and how often a good candidate was missed.
3. **Search.** Acervo searches for the dictionary form only and takes 20 results. Try what step 1 points to, then 10 and 40 results.
4. **Prompt.** Change one thing at a time: how it is told to refuse, then what it sees about each candidate, then what it sees about each meaning.
5. **Add one exact rule:** a translation that ends in "..." when the passage does not was cut short, so ask the next model. Replace the one stored
   translation this finds.

**Done when** the best search and prompt ship with their numbers, and the test runs with one command. **Run it again after each release of the
corpus**, with fresh candidates, to see what the release changed.

**Cost.** The choosing runs on the free Gemini key, and the judging on the Claude subscription.

## Details

- **Code:** `src/acervo/services/clips.py` (`find_clips`: search, choose, save), `src/acervo/clips/corpus.py` (`CANDIDATE_LIMIT = 20`; the corpus allows
  50), `src/acervo/clips/select.py` (`build_request`, `parse_reply`), `prompts/acervo_clip_select.md`.
- **Reuse:** `experiments/clip-translation/run.py` already calls the shipped `build_request` and `parse_reply`. Labelling in goldset:
  `experiments/said-otherwise/goldset_task.py`.
- **What earlier readings found** ([`clip-selection-rounds.md`](../../research/clip-selection-rounds.md), eight words):
  - telling meanings apart works well;
  - the model prefers tidy, scripted channels, though most of the corpus is ordinary speech. Watch for this;
  - refusing is the right answer for most words. A poor clip is worse than none.
- **Suspect the translations of a meaning.** In pictures, an English gloss pulled the model towards the English word. Test whether the definition alone is better.
- **Cut-short translations, measured on the 413:** the typical translation is as long as its passage (ratio 1.02). One was cut, at 0.42, and
  it is the only one ending in "..." where the passage does not. So no length limit is needed; one would have to be set separately for each script.
- **Fixed whatever the tests say** ([`../../features/spoken-clips.md`](../../features/spoken-clips.md) §2): the passage is stored word for word, one clip
  per meaning at most, and one call per word covering all its meanings.
- **Searches the corpus refuses** (more than five words) are marked as done and never tried again.
- **Trap: words already searched are not searched again.** Better clips reach the existing words only through a new search. A search
  never puts back a clip removed by hand, and never touches a meaning that has one, so replacing poor clips needs a step of its own.
- **English has no clips** because the corpus indexes only Spanish on this server. Its 574 words are not marked as searched, so they can be once
  English is indexed. Then add 20 English words to the test.
