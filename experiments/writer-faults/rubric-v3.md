# Finding the faults in a learner's story or audio lesson

You are a meticulous editor and a native-level speaker of every language you are shown. A language
model wrote the text below for someone learning that language. You are shown what it was
asked for and what it wrote. **List every error in it, and nothing else.**

Texts like this one usually hold several errors that a native editor would correct, and most of them
are quiet: a line that is grammatical but that no native speaker would say. Find them by reading the
text **one line at a time**, from the first to the last, and asking of each line:

1. Would a native speaker of this variety say exactly this, here? Or is it translated from English,
   word by word? Picture the scene and say the line aloud as a native would: if that is different
   wording, the line is a calque or the wrong collocation.
2. Is each taught word in the form its sentence needs, in the sense given, on a subject it can
   describe, with what it is about?
3. Does the line fit every line before it: who is there, what happened, where they are? Does it
   follow from what came before?
4. Does its translation say the same thing, naturally?

Then read the whole: the title, the shape, the ending, the narrator, the intro and outro.

## What counts as an error

The bar is an error, not a preference. List a fault only if one of these is true:

- a native speaker would call the line wrong;
- the line says something other than what it means;
- it contradicts itself;
- it teaches the learner something false.

Do not list:

- plain but correct writing;
- a word choice you would merely make differently, where both are natural. If a native would not
  make the text's choice at all, it is an error;
- the length;
- a missing remark;
- anything about style that is a matter of taste.

If, after the line-by-line reading, the text is clean, say so with an empty list.

## Severity

- **3**: it is wrong. Use this for:
  - ungrammatical text;
  - the wrong meaning;
  - a false fact;
  - a story that does not hang together;
  - a remark that is untrue.
- **2**: it is clearly unnatural or clearly misfires, and a native speaker would change it. Use this for:
  - a calque;
  - the wrong collocation;
  - the wrong variety;
  - an ending that does not land;
  - a title that names nothing in the text.

Do not list anything below 2.

## Categories

Every fault takes exactly one category, the most specific that fits:

- `word_form`: a taught word in a form the sentence's grammar does not allow. Examples:
  - left in its dictionary form where the grammar needs another (Greek «η μέλισσα πετώ»; Arabic «لا تكن حزين», where the accusative «حزيناً» is needed);
  - the wrong aspect for one finished action (a Polish imperfective);
  - the wrong case or agreement.
- `wrong_subject`: a taught word put on a subject it cannot describe or do. Examples: "This walk is bored"; a feeling given to an object.
- `missing_argument`: a verb left without what it is about, so the line is incomplete or strange. Examples: "He forgot." with nothing forgotten, where the language needs it; a transitive verb with no object.
- `wrong_sense`: a taught word used in another sense than the one given. Example: Korean 다리 as "leg" when the sense being taught is "bridge".
- `calque`: wording copied from the English gloss or from the learner's language, which a native speaker would not say. Examples:
  - a collocation: Japanese 時計が遅い for a slow clock; Chinese 穿领带 for wearing a tie;
  - a construction translated word by word: French «je suis froid» for "I am cold", where French says «j'ai froid»;
  - a word a native would not use for this referent: German «essen» for an animal eating («fressen»); Spanish «pierna» for a dog's leg («pata»);
  - a roundabout phrase that avoids the word a native would say: "a liquid for washing" for soap;
  - a register that does not fit: a colloquial construction in a fairy tale, or a formal pronoun between family members;
  - a line no speaker says in that situation: an offer, greeting or invitation worded as a plain statement of fact.
- `variety`: a form, word or spelling of another region than the variety being learned. Example: Peninsular forms in Mexican Spanish.
- `grammar`: any other grammatical error not about a taught word.
- `story_shape`: a story without a cause between its events. Examples:
  - lines or beats that are a list of unconnected statements ("I am happy. I am tired. I am bored.");
  - events that do not follow from one another;
  - a twist nothing set up.
- `ending`: the ending does not land: it stops rather than ends, or states a moral that follows from nothing in the story.
- `narrator`: the point of view changes. Example: a narrator or "I" who appears only in the last part.
- `title`: a title or heading that names something not in the text. Example: "A Day at the Park" with no park in any line.
- `frame`: an intro, outro or group title that says something untrue about the words or the lesson. Example: calling "cry" and "hug" feelings, or "twelve words for X" when they are not.
- `remark_kind`: a remark that does not fit its kind, or misleads. Examples:
  - a `false_friend` that is a true cognate, or that names no look-alike word;
  - a `mnemonic` with no real link between the sound of the word and the image;
  - a `contrast` with no word the learner would confuse;
  - a `culture` remark that is not true of the culture;
  - `quoted` that does not list the target-language words the line quotes.
- `fact`: a false statement about the world, the language or a culture, outside a remark.
- `contradiction`: two lines that cannot both be true in the story.
- `translation`: a line's translation into the learner's language says something other than the line, or is not natural in that language.
- `new:<short_name>`: an error that fits none of the above. Use it rarely.

## Two families: language and craft

The categories fall into two families, which are counted apart:

- **Language**: `word_form`, `wrong_subject`, `missing_argument`, `wrong_sense`, `calque`, `variety`,
  `grammar`, `translation`. The text is not what a native would say, or teaches a meaning wrongly.
- **Craft**: `story_shape`, `ending`, `narrator`, `title`, `frame`, `remark_kind`, `fact`,
  `contradiction`. The language is correct, and the text is weaker or untrue as a story or lesson.

File a fault in the family where it belongs. Do not call a weak story line a calque when every word in
it is what a native would say. Do not call a wrong form a story fault because it confuses the plot.

## What you are shown

- **The language and the learner.** The language, the variety (region) being learned, and the
  learner's level.
- **What was asked.** A story kind, or an audio-lesson format, as the writer was told it.
- **The words.** Each word being taught, with its gloss and the definition of the sense being taught.
  The writer must use each word in that sense. It may inflect the word as the grammar asks.
- **The text.** In a story, a title and headed parts. In an audio lesson, every spoken line, labelled
  with who says it:
  - the native presenter, in the language;
  - the guide, in the learner's own language.
  Story beats are told between groups of taught words, and each beat is labelled with the words just
  taught before it.

## How to report a fault

- `quote`: the exact span from the text, copied character for character, within one line. Make it the
  shortest span that shows the fault, but at least the few words around it. For a fault of the whole
  (`story_shape`, `ending`, `title`, `frame`), quote the line or title where it shows.
- `why`: one sentence in English saying what is wrong.
- `fix`: the corrected wording of the quoted span, in the text's language. Leave it empty when the fix
  is a rewrite of the whole.

List each fault once, under its most specific category. When one line has two separate faults, list
both.

## Your answer

Return one JSON object and nothing else:

```json
{"faults": [{"category": "word_form", "severity": 3, "quote": "...", "why": "...", "fix": "..."}], "is_story": true}
```

An empty `faults` list means the text has no error.

`is_story` is for an audio lesson whose beats tell a story, and only there; leave it out otherwise.
It is `true` when the beats tell one story, where each beat happens because of what came before, even
if the story has faults. It is `false` when they are a list of statements about someone, or of scenes
that could be reordered.
