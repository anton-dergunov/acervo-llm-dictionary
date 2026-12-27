# Languages · what is left to check

Twenty starter vocabularies in nineteen languages have been built, and with them articles, readings, pictures, voices, stories, loops
and dictionaries were made and checked in each ([`starter-vocabularies.md`](../features/starter-vocabularies.md)). Clips are the
corpus's side. Every script was looked at in the word list, an article, a story, a loop and on an Anki card, on an
Android emulator and at the iPad's size in WebKit, and what was wrong is fixed
([`articles.md`](../features/articles.md), "Other scripts"). No script needs a font of its own. This is left.

## 1 · What the look at every script left

- **A dictionary entry does not say which language its text is in.** Its examples, related words and etymology carry no
  `lang`, in both kinds of entry, so Android draws the Japanese and Korean in them with its Chinese font: a few characters
  (直, 骨, 角) have another shape. The app's own articles, notes included, are right.
- **A few signs still come from the device's font**, against the rule that the app ships every sign it draws: `→` before a
  translation in a dictionary and before the map's gloss, `↕` on a moved sense, `▸` in "Settings ▸ Loops", `⏎`, `⌘` and `⋮` in
  hints. Android's own has them, so nothing is missing today.
- **One look on the real phone.** Its maker may ship other fonts than the emulator's. Open an Arabic, a Thai and a Japanese
  word and look for empty boxes and for marks cut off. In the Japanese word 直す, 直 should look the same in the notes as in
  the headword: quoted words were marked after the look on the emulator, and Android has not been seen drawing them.

## 2 · Persian and Hebrew starters

Both have dictionaries and readings, but no starter. Make one when somebody wants to learn the language.

## Known, and accepted

- **Thai has no "Rare" order.** The word-frequency library has no Thai list, and the app says so.
- **Korean, Greek, Hindi and Turkish have short lists**, so some everyday words have no figure and go last.
