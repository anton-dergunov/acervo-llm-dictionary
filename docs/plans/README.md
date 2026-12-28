# Plans

What is still to do, in the order to do it. A plan leaves this directory when it is built, with its reasoning moved
into the feature's own document, or when it is no longer wanted. Git keeps what it said.

## To build

| Plan | What it gives | Waits for |
| --- | --- | --- |
| [Settings ▸ Clips](clips-settings.md) | The page says what the corpus is doing: a graph of new videos per night, its size and speed as settings, Update where one looks for it, and no false error | Nothing. It begins with a small addition to `spoken-usage-retrieval`, before or together with its Plan 39 |
| [First-run guide](first-run-guide.md) | A new user gets from an empty app to a first word | Nothing: Acervo Desktop brings the first new users |
| [Anki](anki.md) | Better cards, and strength bars on the word page | [The owner's review of the cards](for-me/anki-cards.md) |
| [Languages](languages.md) | One look at other scripts on a real phone; Persian and Hebrew starters | Nothing: low priority |
| [An API for agents](agent-api.md) | A coding agent can read and add words | Nothing: low priority |

## Waiting

| Plan | What it gives | Waits for |
| --- | --- | --- |
| [Clip prompt](clip-prompt.md) | Better clips, and a test that shows it | The corpus's Plans 38, 39 and 26 (below) |
| [Character pictures](character-pictures.md) | A picture on the character card | The owner choosing the pictures |

**Why the clip prompt waits.** `spoken-usage-retrieval` is about to change where a passage starts and ends (its Plan 38), which makes
new passages. Then its Plan 39 gives each passage a sentence or two of context, for the learner and for this prompt. After that, its Plan 26 collects one set of judged clips, for its own ranking and for this prompt, so that the owner labels only once.

## For the owner

- [Review the Anki cards](for-me/anki-cards.md)
- [Find better dictionaries](for-me/better-dictionaries.md)

## Later

- [Writing practice as a queue](writing-practice.md)
- [Word discovery](word-discovery.md), as an auto-research project

## Considered and left out

So that they are not proposed again without a new reason.

**Capture and accounts**

- **Share sheets, a browser extension, an iOS Shortcut, a Telegram bot.** Copying a word and pasting it into Acervo is
  enough in daily use.
- **A hosted Acervo.** Everything assumes one small database and one owner's provider accounts. A server is right for a
  few people who know each other; a public service would be another architecture.

**What the models write**

- **Sending a dictionary's entry to compose**, for words with many meanings or from better dictionaries. An article wants
  the few most useful meanings, and the models choose those better than a complete list does.
- **More prompt rounds for articles.** Rules on notes, missing meanings and the right word moved little on Flash-Lite. A
  stronger model makes a fifth as many mistakes
  ([`experiments/article-benchmark/`](../../experiments/article-benchmark/README.md)).
- **Better stories by prompt.** Four rounds changed nothing measurable, and a stronger model halved the mistakes
  ([`stories.md`](../features/stories.md), "What to expect from the writer").
- **A second judge over all the starters.** On a sample of 200, the first judge was wrong about 1% of the time
  ([`experiments/second-judge/`](../../experiments/second-judge/README.md)).
- **Models voting on an answer, or reviewing their own.** No decision waits on it.
- **Listening to word and example recordings automatically.** The owner is there when they are made, and "Record again" is
  next to them ([`pronunciation.md`](../features/pronunciation.md)).
- **A study of translation lengths across languages.** Only 1 of 413 clip translations was cut short, and an exact rule
  catches it ([`clip-prompt.md`](clip-prompt.md)).
- **A clip-selection prompt written by the owner.** Settings ▸ Rules already reaches the clip selector.

**Chinese, Japanese and Korean**

- **A stored relation between characters and words.** What a character is made of is the same for every owner, so it is
  shipped data, like the strokes. Which words share a character is read off the headwords.
- **Measure words as a field of the word.** It would cover Japanese, Korean and Thai too, but almost nothing could check
  what a model wrote there: the installed Wiktionary dictionaries mention one for 22 of 312 Japanese nouns, 14 of 312
  Korean and 17 of 310 Thai. Come back when someone is learning one of them in earnest.
- **Taiwan's stroke order** for Traditional characters. It needs a second dataset, and is worth it only when someone learns
  Traditional in earnest.
- **Showing compose the dictionary's Jyutping** before it writes one. Readings are checked afterwards, and the model would
  copy the dictionary's own mistakes (阿姨, 姐姐). Come back if Cantonese readings turn out wrong in use.
