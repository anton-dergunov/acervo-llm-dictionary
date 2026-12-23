# Session 6 · Does copying from a dictionary make a better article?

**Goal.** Decide whether "Add to my words" should send the dictionary's entry to the model.

**Why.** There are two ways to add a word. Usually you type it, and the model writes the article from what it knows. But when you
are reading a word in an installed dictionary, you can press **"Add to my words"**, and then the model also receives that
dictionary's entry and is told to base the article on it.

The hope was that the model would invent less and forget fewer meanings. You have used it and dislike the articles. That may be
because dictionary entries are long, uneven and full of rare meanings. Nobody has compared the two ways, so we do not know whether the
entry helps, hurts, or helps only for some words.

## Steps

1. **Pick 30 words** the installed dictionaries hold: 10 with many meanings (*picar*), 10 slang words or idioms, 10 plain nouns (*el cuchillo*).
2. **Write each one three ways**, with the same model and the same prompt:
   - without the dictionary entry, as when you type the word;
   - with it, set to **Close to the source**;
   - with it, set to **Fill in the gaps** (what the button does by default).
3. **Count the mistakes** with the article test ([`experiments/article-benchmark/`](../../../experiments/article-benchmark/README.md)):
   `bench.py judge` works as it is. `write` sends only the first of the three requests and needs an option for the other two
   (`request_for`), and `report` refuses runs that were sent different messages, which here is the point (`same_requests`). Also count the meanings in each article. More meanings is a warning, not a success:
   the known risk is a clear article turning into a long list.
4. **You read** ten of the words side by side, without knowing which is which.

**Then decide:**

- **It helps:** keep it as it is.
- **It helps only for words with many meanings:** send the entry only for those.
- **It does not help:** "Add to my words" adds the word without sending the entry, and that part of the prompt is deleted.

**Done when** the decision is made, built, and written into [`../../features/capture.md`](../../features/capture.md), "Grounding on a reference".

**Cost.** About $1. Run it after session 3, on the prompt and model that session chose.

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
