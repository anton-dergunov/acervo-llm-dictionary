# Session 4 · Are the articles already in your vocabulary correct?

**Goal.** Know how many of your own articles teach something false, and correct them if there are too many.

**Why.** You have 1,531 Spanish and English words. In September a model wrote an article for most of them: definitions,
translations, examples and notes. Later, when we made the starter vocabularies, a second model read every starter article
looking for mistakes, such as a note with a false grammar rule, a wrong meaning or an unnatural example. About one
first draft in five had a serious one, and we corrected them.

**Nobody has done that for your words**, so you may be learning from mistakes without knowing it. A stronger model wrote most
of them, so they are probably better than the starters' first drafts, but that is a guess. This session finds out.

## Steps

1. **Read a sample.** Claude reads 150 of your articles, picked at random (75 Spanish, 75 English), and lists only serious mistakes, each
   with the words at fault and the reason.
2. **You confirm.** You go through that list and mark each item real or not. The result is a rate, such as "4 in 100 of
   my articles teach something false".
3. **Decide.**
   - Under about 5 in 100: correct the ones found and stop.
   - More: judge all 1,531. Claude is the first choice, for quality. A strong Google model on the credits is the other, before they expire on 9 Feb 2027.
4. **Correct.** Each correction is shown as old text beside new, and only those you accept are saved.
5. **Fix the small known mistakes.** A free rule already found two kinds:
   - 92 words that should have no gender have one, nearly all adjectives (*abrumado* is stored as masculine).
   - about 20 transcriptions include the article (*los apuntes* as `/los aˈpũtes/`), while the rule is to transcribe the word alone. Look at each: many are
     long phrases, such as *el argumento de la película*.

**Done when** the rate is known, and every accepted correction is saved.

**Cost.** Claude runs on the subscription. Google credits only if you choose that route for the full set.

## Details

- **Never changed:** your own sentences (`attestations`, and examples made from them) and anything you edited by hand.
- **Not in scope:** filling in fields that older words lack, such as a sense's `domain`. This session corrects mistakes only.
- **Reading the words:** read-only from the server, the way `experiments/dictionary-checks/extract_remote.py` does it. This session needs more fields
  than that script takes: senses, examples, notes.
- **Judging:** `experiments/compose-judge/rubric.md`, run with Claude as in `experiments/writer-faults/judge_claude.py`. The rubric is written for a
  beginner's everyday words. Yours include rarer ones (*abyss*, *affront*), so say that a rare meaning is not a mistake here.
- **Saving:** take a backup and do a dry run first. Save through the server's ordinary route with the revision each word was read at, so a word edited
  meanwhile is refused rather than overwritten. The script is used once and then deleted.
- **What the free rules found clean:** no word written in two scripts, no definition in the wrong language, no highlighted word missing from its example.
- **One question for you:** 564 of the 574 English words have notes in English, but that vocabulary is now set to write notes in Russian, so new words
  will differ from old ones. Which do you want?
- **Privacy:** the repository is public. Your words may be tracked; read the result files for personal details before the first commit.
