# Small fixes

Four things to tidy, in one session. A small defect found later is added here, and each is deleted once fixed.

## 1 · Topics with no words in this vocabulary

**Now.** Topics belong to the account, not to a vocabulary. Importing a starter adds its topics, and the rail then lists
them in every other vocabulary too, empty.

**Wanted.** The rail lists only the topics that have words in the open vocabulary. A switch in Settings ▸ Topics, **Show
empty topics**, brings the rest back; it is off at first. The Topics page itself always lists every topic, or an empty one could
not be edited or removed.

**Where.** `topicOptions` in `web/src/selectors.ts` already counts the words per vocabulary. The Topics page
(`TopicEditor` in `web/src/settings/Configuration.tsx`) uses the same function, so filter in the rail
(`web/src/App.tsx`) and not in the function.

**Watch for**

- The open topic can become empty, when its last word is moved or the vocabulary is changed. Go back to All.
- A topic's count leaves out words set aside. A topic whose words are all set aside still has words to show, so it stays.

## 2 · Clip channels, grouped by language

**Now.** Settings ▸ Clips ▸ Channels is one long page of sections, "Spanish · News", "Spanish · Comedy", and so on for
every language.

**Wanted.** One group per language, which opens and closes, with today's sections inside it. Each language says how many of
its channels are on ("3 of 30 on"). All are closed at first.

**Where.** `grouped` and `Channels` in `web/src/settings/ClipPanel.tsx`.

## 3 · Remove a clip channel

**Now.** A channel can be added and switched off, but not removed.

**Wanted.** Remove, on each channel, after a confirmation. Clips already saved on words stay.

**This one starts in the other repository.** The corpus service has routes to list, add, change and switch a channel, and
none to delete one. So: a delete route in `spoken-usage-retrieval`, a release, the new pin here, then the route in
Acervo's allow-list (`src/acervo/api/routes/speech.py`) and the button. Take it with that repository's next release. The
other three do not wait for it.

## 4 · Search without typing accents

**Now.** Search treats an accent as spelling. `cafe` does not find *café*, `duong` does not find *đường*, and `istanbul`
does not find *İstanbul*.

**Wanted.** Plain letters find the accented word, and a word that matches exactly as typed comes first, so that `año` is
not lost among `ano`.

**Where.** `searchKey` in `web/src/selectors.ts`, which the word list, the loop and story lists and the map all use.

**Watch for**

- *đ*, *ł* and *ø* are letters of their own, so removing combining marks does not reach them. They need a short table.
- Turkish İ and ı change unexpectedly when lowercased.
- Marks that make a different letter in other scripts must stay: Japanese が is not か, and Cyrillic й is not и.

This changes a rule in [`articles.md`](../features/articles.md), "Finding a word by how it is typed", which says any other
accent is spelling.
