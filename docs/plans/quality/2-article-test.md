# Session 2 · Build the article test, and compare models with it

**Goal.** One command that says how many serious mistakes a given model, with a given prompt, makes in 100 fixed words.
Its first use: which model should write articles?

**Why.** Every article is written by the first model in the owner's text order that answers, today a free Flash-Lite.
In stories and loops, moving to a stronger model halved the mistakes, while four rounds of prompt changes did nothing for the stories.
Articles are what Acervo is for, and nobody has made that comparison for them. We also have no way to tell whether a
prompt change helped, so session 3 cannot start without this test.

## Left to do

The test is built and three of the four runs are written and judged (23 Dec 2026):
[`experiments/article-benchmark/README.md`](../../../experiments/article-benchmark/README.md). It has 200 words, not 100. What is missing
is the rest of Flash-Lite: 9 words of `flash-lite-a` and all of `flash-lite-b`, because the free key's daily allowance ran out.

1. Write them, on the free key after its reset at 08:00 GMT (each command resumes, about 25 minutes in all):

   ```bash
   P=.venv/bin/python; B=experiments/article-benchmark/bench.py
   $P $B write --name flash-lite-a --model gemini-3.5-flash-lite
   $P $B write --name flash-lite-b --model gemini-3.5-flash-lite
   ```

2. Judge all four runs in one new judgment, about 15 minutes, and report:

   ```bash
   $P $B judge --name models --run flash-lite-a --run flash-lite-b --run flash --run pro --workers 6
   $P $B report --name models --against flash-lite-a --against flash-lite-b
   ```

3. Put the final numbers in the README, with how far the two Flash-Lite runs differ, and how often `models` and `interim` agree on
   the same article (the judge's own consistency).
4. Add the row to `experiments/README.md`. Update [`3-compose-prompt.md`](3-compose-prompt.md) (tune on 3.8 Flash and on Flash-Lite; the
   command; a change under about a third cannot be seen; look first at Flash-Lite defining Spanish words in Spanish),
   [`6-dictionary-reference.md`](6-dictionary-reference.md) (the command's name), [`README.md`](README.md), [`../README.md`](../README.md) and
   `docs/features/starter-vocabularies.md`. Then delete this file.

## Steps

1. **Pick 100 words** from the starters: 5 for each of the 20 vocabularies, at random with a fixed seed. Track the list.
2. **Write them** with a command that takes a model and a prompt file, and sends exactly what Acervo sends.
3. **Judge them blind.** Claude gets the article without knowing which model or prompt wrote it, and lists serious mistakes only.
4. **Report** serious mistakes per article, by kind and by language, with the difference between two runs and its
   uncertainty. Count transcription and reading mistakes apart, because rules already cover those.
5. **Check the judge first**: give it 40 starter first drafts whose mistakes are already known, and see how many it finds.
6. **Compare** with today's prompt: 3.5 Flash-Lite twice, 3.8 Flash and 3.1 Pro. The two Flash-Lite runs show how much
   the result moves by chance.

**Done when** the numbers are in `experiments/article-benchmark/README.md` and we know which model session 3 should tune
the prompt on. Recommending a model to users waits for the end of session 3, which compares them again with the new prompt.

**Cost.** About $5 of the Google credits for Flash and Pro, with a hard cap of $10. Flash-Lite runs on the free key and
Claude on the subscription. The owner's `providers.local.json` has both accounts.

## Details

- **What Acervo sends** is built by `compose_parts` in `src/acervo/services/capture/compose.py`: the prompt, the message and the check.
  Each file in `data/starter/<id>/compose/` holds the request it was asked with (`request`), the first draft (`draftBefore`, or
  `draft` where nothing was corrected) and the corrected one (`draft`).
- **Count both** the raw answer and whether compose's own check would have refused it.
- **Reuse:**
  - `experiments/compose-judge/rubric.md` for what counts as a mistake, and `render` in `judge.py` to show an article to the judge.
    Leave out the corrected entry it also asks for: here only the list is needed.
  - `experiments/writer-faults/judge_claude.py` to run Claude with nothing of the laptop's setup loaded.
  - `bootstrap` and `per_input` in `experiments/writer-faults/compare.py` for the comparison.
- **What is known already:** besides transcription and readings, 3.1 and 3.5 Flash-Lite are equal: 19.0% and 19.3% of articles
  with a serious mistake (`experiments/compose-judge/runs/full/faults.jsonl`). The owner's September words, mostly written by 3.7 Flash,
  have visibly better notes, but that is an impression.
- **Traps:**
  - Call each model directly, never through the chain, or one model's answer is counted as another's.
  - Compare only articles judged in the same run. Judges differ, and one judge differs from itself: about a third of its
    findings come and go.
  - Gemini 4 Argon, the starters' judge, does not run on the credits project: batches stall and direct calls are refused.
- Leave the owner's own words out: the test is tracked and public.
