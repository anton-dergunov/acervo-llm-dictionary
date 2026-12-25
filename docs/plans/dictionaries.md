# Dictionaries · show more, and install from Settings

The design as built is [`../features/dictionaries.md`](../features/dictionaries.md). Finding better sources is the owner's
task, in [`for-me/better-dictionaries.md`](for-me/better-dictionaries.md). The sessions below do not wait for it. Each stands
alone.

## 1 · Synonyms, antonyms and etymology

Wiktionary has them and our converter drops them (`WIKTEXTRACT_DROP` and `SENSE_DROP` in
`src/acervo/dictionaries/converters.py`), because the first reader had nowhere to show them.

- **Synonyms and antonyms** go beside the definition they belong to. They take about 3.5 MB in the Spanish source.
- **Etymology** is real prose, about 10 MB there. It goes in a fold. Another build of the same Wiktionary, `wty-es-en`,
  already shows it, so today two dictionaries with the same content disagree.

## 2 · Word forms

A verb's conjugation or a noun's cases, in a fold on the word's article.

- **From dictionary data only.** A learner cannot check a table a model wrote, so a word the dictionary has no forms for shows
  none.
- **The main forms, not all of them.** Forms are 235 MB of the Spanish source. The session chooses, for each language, the
  few tables worth showing, and measures what they add to a dictionary's size.
- **Which dictionary answers.** An article is read offline, and a dictionary may not be on the device. The session decides whether the
  table is absent then, or is fetched when the fold is opened.
- **Finding a word by one of its forms** (*piqué* finds *picar*) is a separate gain with a separate cost: `wikdict-de-en` has
  1.4 million search keys for 77 thousand entries. Decide it on its own.

## 3 · Install a dictionary from Settings

Today a dictionary is compiled by a command on the laptop and travels with a deploy. Someone without a shell cannot add
one, and the [standalone Mac app](standalone-mac-app.md) needs a way. Without a dictionary, a language also loses the checks
on what a model wrote ([`capture.md`](../features/capture.md), "Compose's checks").

The choice to make first:

- **Compile on the user's machine.** The builder already reports progress to a caller, so this is a job and a row in
  Settings. The downloads are large: 3.2 GB for English, 1 GB for Spanish.
- **Download a compiled file.** Small and quick (Spanish is about 23 MB), but it means publishing the files. Most sources are
  share-alike, so each licence needs checking, and the attribution has to travel with the file.

Whichever is chosen, offer the dictionary when a vocabulary in its language is added.

## Any change to what an entry holds

The artifact format is described twice, in `src/acervo/dictionaries/container.py` and `web/src/dictionary.ts`. Change both, then
rebuild the dictionaries it affects. Do sessions 1 and 2 close together, so that they are rebuilt once.
