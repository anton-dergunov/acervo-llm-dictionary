# Word discovery · an auto-research project

**Later, and only if it is still interesting.** Words met while reading matter more to the owner than words a model suggests, so
the feature has to earn its place. The project is also a way to practise auto-research: an agent that improves a method on its
own, against a fixed score.

## The question

Given the words a person has chosen so far, which method best predicts the words they would choose next?

The difficulty is interest, not ignorance. It is easy to list words somebody does not know. Most of them, such as the names of
medical equipment, they will never want.

## The experiment

- **The data** is the owner's own vocabulary, where every word was chosen by hand and has a date. The starters are left out.
- **The split is by date.** Older words are what a method may see. Newer ones are hidden, and are what it tries to propose. The
  newest of all are a **final set**, opened once at the end.
- **The score**: of the hidden words, how many are among the first N a method proposes. Report it by language, and count a
  different form of the same word as a match.
- **The loop.** The agent writes down an idea, builds it, runs it, reads the score, and keeps or drops it. Then it starts again,
  until a fixed budget of runs and money is spent. It leaves a log of every idea and its result.

**Rules that keep it honest**

- The agent cannot change the scoring, the split or the budget, and cannot read the hidden words.
- A gain smaller than the difference between two runs of the same method is not a gain.
- **The score is unfair to good suggestions.** A word the owner would have liked but never happened to save counts as a miss. So
  the owner also judges the best two or three methods and the baseline blind: want it, or not.

## Where to start

- **The baseline** is one model call: a topic, or an area typed in ("kitchen", "arguing politely"), with a sample of the words
  held, asking for about 20 at the same level. Words already held are removed. Everything else has to beat this.
- **More ideas** are in the project's own repository, `interest-aligned-vocabulary-recommendation`. It has no code yet, but
  holds a survey of approaches and the design of a first prototype. Grouping words by meaning, and ranking by how common a word is, are
  the obvious first two.
- The work happens there, on an exported copy of the vocabulary. Nothing in it writes to Acervo.

## If a method wins

**Suggest words** in Acervo: choose a topic or type an area, get about 20 words with short meanings, and answer each with Add (to
the Inbox) or Skip. If only the baseline does well, that is still a small screen to build. If the owner wants few of the
words, stop there.
