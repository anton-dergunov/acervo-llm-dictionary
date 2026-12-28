# Find and choose better clips

**Goal.** Better clips from Acervo's side: what it searches for, and the prompt that chooses. And a test that can be run again
whenever the clip corpus improves.

**Why.** When a word is saved, Acervo asks the clip corpus (`spoken-usage-retrieval`) for sentences where real people say it,
and a model picks at most one per meaning, or none. Nobody has measured whether the picks are good. 340 of 957 Spanish words
have a clip, and for the other 617 we do not know whether the corpus had nothing or Acervo missed something good.

The corpus itself is improving in its own repository: better cuts (its Plan 38), then better ranking (its Plan 27), and three times as many
videos. This session is about the other half, which that work will not fix. It probably matters most, because the model makes the final choice and
only it can refuse.

**Waits for** the corpus's Plan 39, which gives every passage a sentence or two of context, and its Plan 26: one set of judged clips, which its ranking uses too. The two sessions may run in parallel, but each keeps the
other's half fixed, or nobody could tell which one helped. A joint run at the end checks them together (step 8 of its Plan 27).

## What a good clip is

The owner's own description, after judging 44 clips in December 2026. It belongs in the prompt, and the judged clips follow it:

- You hear it once and understand, even abstractly, what is going on and how the word is used. If you can imagine the situation, nothing is missing.
- One or two complete sentences, about 15 words as a guide. Rather a bit more than a bare phrase that only says the word.
- Real, untidy speech is welcome. Mumbled or rushed speech, a speaker who is hard to follow, and text that the captions misheard are not. The model
  cannot hear, so it has to judge by the text: words that make no sense together are a sign.
- The word may stand anywhere, also first or last, and the passage may begin with *y* or *porque*.

## Steps

1. **See where we are.** Sort the 617 words without a clip: the corpus found nothing, it refused the search, or the model declined every candidate.
   The 413 stored clips are not judged one by one: many come from passages that the new cuts replace.
2. **Build the test** on the corpus's set (`evaluation/clips-v1/` there): 40 Spanish words with their meanings, up to 30 saved candidates each, and for every
   candidate which meaning it shows and whether it is good. Claude judged them all, and about 80 labels of yours say how far to trust that. Nothing more
   to label here. Two numbers: how many chosen clips are good, and how often a good candidate was missed. Work with 28 of the words and look at the other
   12 once, at the end.
3. **Search.** Acervo searches for the dictionary form only and takes 20 results. Try what step 1 points to, then 10 and 40 results.
4. **Prompt.** Change one thing at a time: the description of a good clip above, how it is told to refuse, then what it sees about each candidate, then what it sees about each meaning.
   **The first thing to add to a candidate is its context**: what is said just before and after the passage, in fields of its own. The prompt says that it is there to understand the passage and is not part of the clip, so a passage
   that only makes sense with it is still refused, and the translation leaves it out. Compare with and without: good clips chosen, good ones missed, and the time and tokens it costs.
5. **Add one exact rule:** a translation that ends in "..." when the passage does not was cut short, so ask the next model. Replace the one stored
   translation this finds.

**Done when** the best search and prompt ship with their numbers, and the test runs with one command. **Run it again after each release of the
corpus**, with fresh candidates, to see what the release changed.

**Cost.** The choosing runs on the free Gemini key, and the judging was done with the corpus's set.

## Details

- **Code:** `src/acervo/services/clips.py` (`find_clips`: search, choose, save), `src/acervo/clips/corpus.py` (`CANDIDATE_LIMIT = 20`; the corpus allows
  50), `src/acervo/clips/select.py` (`build_request`, `parse_reply`), `prompts/acervo_clip_select.md`.
- **Reuse:** `experiments/clip-translation/run.py` already calls the shipped `build_request` and `parse_reply`. Labelling in goldset:
  `experiments/said-otherwise/goldset_task.py`.
- **What earlier readings found** ([`clip-selection-rounds.md`](../research/clip-selection-rounds.md), eight words):
  - telling meanings apart works well;
  - the model prefers tidy, scripted channels, though most of the corpus is ordinary speech. Watch for this;
  - refusing is the right answer for most words. A poor clip is worse than none.
- **Suspect the translations of a meaning.** In pictures, an English gloss pulled the model towards the English word. Test whether the definition alone is better.
- **Cut-short translations, measured on the 413:** the typical translation is as long as its passage (ratio 1.02). One was cut, at 0.42, and
  it is the only one ending in "..." where the passage does not. So no length limit is needed; one would have to be set separately for each script.
- **Later, only if needed: let the model move the start or end into the context.** Worth a test if step 4 shows many passages refused only because of their cut. The model would answer with word numbers, never with text; Chinese could be cut
  only between caption lines. It would change the first of the fixed rules below, and the moved times would have to be stored.
- **Fixed whatever the tests say** ([`../features/spoken-clips.md`](../features/spoken-clips.md) §2): the passage is stored word for word, one clip
  per meaning at most, and one call per word covering all its meanings.
- **Searches the corpus refuses** (more than five words) are marked as done and never tried again.
- **Trap: words already searched are not searched again.** Better clips reach the existing words only through a new search. A search
  never puts back a clip removed by hand, and never touches a meaning that has one, so replacing poor clips needs a step of its own.
- **The learner gets the same context.** The corpus's Plan 39 also shows it in the player, dimmed, with a button to hear it. It comes with the next
  version pin, in `web/src/ClipDialog.tsx`, and makes a passage cut a little too tightly much less of a problem.
- **English has no clips** because the corpus indexes only Spanish on this server. Its 574 words are not marked as searched, so they can be once
  English is indexed. Then add 20 English words to the test.
