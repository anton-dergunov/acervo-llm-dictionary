# Session 6 · Does copying from a dictionary make a better article?

**Goal.** Decide whether "Add to my words" should send the dictionary's entry to the model.

**Why.** There are two ways to add a word. Usually you type it, and the model writes the article from what it knows. But when you
are reading a word in an installed dictionary, you can press **"Add to my words"**, and then the model also receives that
dictionary's entry and is told to base the article on it.

The hope was that the model would invent less and forget fewer meanings. You have used it and dislike the articles. That may be
because dictionary entries are long, uneven and full of rare meanings. The two ways are now compared, below.

## Measured

60 words three ways on two models ([`article-benchmark/`](../../../experiments/article-benchmark/README.md), "Does the
dictionary's entry help?"). *Close to the source* is worse on both models. *Fill in the gaps* is worse on Flash-Lite and level on
3.8 Flash. The one sign of a gain is *fill in the gaps* for words with many meanings on Flash, where the interval ends at zero.

## What is left

1. **You read** ten words side by side, without knowing which is which:
   `.venv/bin/python experiments/article-benchmark/read_references.py serve`, then `… score`.
2. **Then decide:**
   - **Remove it** (what the measurement says): "Add to my words" adds the word without sending the entry, the two treatments and the
     prompt sections go, and what you ask for in your own words stays, as the capture's note.
   - **Keep it only for words with many meanings, under *fill in the gaps***: first confirm the gain on 40 new such words, on Flash
     (about $1).

**Done when** the decision is made, built, and written into [`../../features/capture.md`](../../features/capture.md), "Grounding on a reference".

## Details

- **Code:** `reference_of` in `src/acervo/services/capture/coerce.py` (cuts an entry at 8,000 characters); the two treatments in
  `build_user_message` in `compose.py`; the section "A reference entry, when one is given" in `prompts/acervo_compose.md`; the
  dialog in `web/src/ExternalArticle.tsx`, which also offers a custom instruction. The chat about a dictionary entry can start the same capture
  (`services/chat.py`).
- **Do not confuse it with** the pronunciations Acervo already shows the model from dictionaries (`evidence.py`). Those were measured, they help, and
  they are sent for every word. Keep them the same in all three versions.
- **Expect a mixed answer:** a dictionary that disagrees with what a model knows can do more harm than an irrelevant one
  ([`../../research/article-quality.md`](../../research/article-quality.md)).
- **Better dictionaries may change the result** ([`../dictionaries.md`](../dictionaries.md), task 1). This tests what is installed today; running
  it again later costs a dollar.
