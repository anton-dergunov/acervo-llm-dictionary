# Wiktionary as evidence for compose's IPA

**Status:** agreed by the owner, next to run. Not started.

## What exists already

- The labels: `experiments/starter-wiktionary/results/labels{,2,3}/`, with `key.jsonl`, `key2.jsonl` and
  `key3.jsonl` saying which of A and B was the draft's; `score.py` and `score2.py` show the join. The readers
  were one model (97.3% agreement), so these are leads, not a gold standard, and the owner checks es, en and ru.
- Labels made in round 1 predate the rule that `ipa` transcribes the headword: use rounds 2 and 3 where they
  overlap, and drop *los pantalones*, *pieniądze* and *отель* from round 1 and 2.
- The drafts have been corrected since the labels: the old value of a fixed word is `from` in
  `results/fixes.json`, never the draft. `results/rows.jsonl` and `records/` are rebuilt, not committed
  (`extract.py`, then `measure.py`, a minute each), and a rebuild reflects today's drafts.
- The candidates come from `extract.py`'s records with `measure.py`'s `arm_c` (part of speech, variety, vowelled
  Arabic) or, as the app would, from `articles_for`, whose articles carry no variety tag. Arms 2–4 should use
  what the app can have, so the second; say so if the first is measured as well.
- A phrase is looked up without its first word too: its candidate may be of the last word only (*anh họ* gave
  *họ*, *com medo* gave *medo* "Median"). Those are trap words, and must not be dropped from the set.
- The prompt is `prompts/acervo_compose.md`, through `compose_parts`; `tests/integration/test_compose_live.py` runs
  after any change to it. An experiment changes a copy, never the prompt.
- Paid calls go to the `digest` trial credits through `providers.local.json`; never ask Google for quota.

## Why

Compose writes `ipa` from memory. Wiktionary's value is an independent source, but not a better one
everywhere: of the starter disagreements read blind, Wiktionary alone was right 64 times and the draft 22
([`experiments/starter-wiktionary/`](../../../experiments/starter-wiktionary/README.md)). About half of those 22 were
Wiktionary's own mistakes; the rest were the wrong homograph, variety or fragment, which is choosing the
record, and a program does that badly. The model knows which meaning, form and variety is wanted, so it should
choose, and the evidence should reach it.

## The risk, and how it is measured

Shown a value, a model mostly copies it, and then the vocabulary simply is Wiktionary, mistakes and all. The
prompt has to say that the candidates come from a community dictionary and may be wrong, of another form or
variety, or in a narrower notation, and ask for the broad transcription of *this* word. Whether it
listens is measured, not assumed:

- **The trap set**: words where the starters' labels say Wiktionary is wrong or the wrong record (the 22, plus
  the round 2 and 3 items where both readers side with the draft), and the same words with a candidate
  corrupted by hand: another word's transcription, a dropped or swapped vowel, a moved stress. **Copy rate on the
  trap set is the headline number**, per model.
- **The gain set**: the errors both readers confirmed (the list in `results/fixes.json`), composed afresh with no
  hint from the old draft. How many come out right.
- **The neutral set**: 200 words where draft and Wiktionary agree. Nothing may get worse.

## Arms

1. Today's prompt.
2. Candidates in the prompt, worded as fact.
3. Candidates in the prompt, worded as fallible, with the instruction above.
4. Arm 3, and the model must answer with its own transcription *before* the candidates appear in its reply (two
   fields: `ipaUnaided`, then `ipa`): does committing first reduce copying?
5. No model: a deterministic pick (one etymology, the vocabulary's variety, a broad form, else none).

Flash-Lite (both), the cheap head model and one stronger. The words are the starters', so the dictionaries are the
served ones, and the judge is the labels; new disagreements are read blind as before. Cost: a few dollars.

## What decides

Adopt arm 3 or 4 if copy rate on the trap set is clearly below arm 2's, the gain set improves over arm 1, and the
neutral set does not move. Adopt arm 5 for a language only if it beats arm 3 there. If none is better than
today, stay. A second source for languages whose spelling says the sound (es, it, pl, tr, id, vi, ko), a rule-based
pronouncer such as eSpeak NG, is the other evidence worth adding; it is also what checks the 671 starter words
Wiktionary has no transcription for ([`../first-use/starter-vocabularies.md`](../first-use/starter-vocabularies.md), 3).
