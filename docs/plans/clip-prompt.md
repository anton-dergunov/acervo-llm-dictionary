# Clips again, when the corpus is larger

**Goal.** Clips for the words saved before the corpus could serve them, and a choice that is known to work in more languages.

**Why wait.** The prompt was measured in December 2026 ([`experiments/clip-selection/`](../../experiments/clip-selection/README.md)). For 227 of the 616 Spanish words
without a clip the corpus had no passage at all, and for 293 of the 574 English ones. Most languages had 10 to 20 videos. A word is searched for once, so searching too early is work done twice.

**When.** About March 2027, or when Spanish has about 1,500 videos and a few other languages have some hundred.

## Steps

1. **Measure again.** "Run it again" in the experiment's README: a fresh copy of the index, new words, more of the languages that have grown. The owner checks about 50 clips in one more
   language they know (English or Russian), because the judge's agreement with a person was only measured in Spanish.
2. **Ranking and prompt together**, for the corpus's Plan 41, track 0: old and new ranking with old and new prompt.
3. **Search once more for the words without a clip**, by hand and in one run, Spanish and English. A clip removed by hand stays removed, and a meaning that has a clip is left alone.
4. **Decide about the clips chosen before December 2026.** 425 were chosen from passages cut the old way. Look at a sample before replacing any.
5. **Decide about the starter vocabularies**: whether a starter should come with clips.

## Details

- **The free models choose worse.** On unseen words `gemini-3.5-flash-lite` took a wrong clip in up to one of four choices, and `gemini-3.8-flash` in at most 3%. Step 3 should run on the stronger model: about $0.015 a word.
- **An idea for the smaller model:** without the translations of a meaning it chose better (+0.063, +0.012 to +0.123), and the stronger model did not. This is one of nine comparisons, so test it on new words first.
- **Nothing is collected meanwhile.** What the small model picks says little about quality, and a stronger model can judge new clips at any time. The clips the owner replaces or removes are in the database already.
- **Later, only if needed: let the model move the start or end into the context.** The model would answer with word numbers, never with text; Chinese could be cut only between caption lines. It would change the rule that the passage is stored word for word.
