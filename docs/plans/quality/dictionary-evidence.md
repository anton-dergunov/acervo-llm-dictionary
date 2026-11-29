# Wiktionary as evidence for compose's IPA

**Status:** designed, not run.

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
