# Languages · what is left to check

Twenty starter vocabularies in nineteen languages have been built, and with them articles, readings, pictures, voices, stories, loops
and dictionaries were made and checked in each ([`starter-vocabularies.md`](../features/starter-vocabularies.md)). Clips are the
corpus's side. Every script was looked at in the word list, an article, a story, a loop and on an Anki card, on an
Android emulator and at the iPad's size in WebKit, and what was wrong is fixed
([`articles.md`](../features/articles.md), "Other scripts"). No script needs a font of its own. This is left.

## 1 · What the look at every script left

- **A Japanese or Korean word quoted in an English note is drawn in Android's Chinese font.** A note says one language,
  its own, so nothing tells the font apart. A few characters (直, 骨, 角) then have the Chinese shape. The fix is to mark the
  runs of such letters inside a note with the word's language, as the headword is.
- **`♪` and `✎` come from the device's font**, against the rule that every sign the interface draws is in a font the app
  ships. Android's own has both, so nothing is missing today. Drawing them as icons would settle it.
- **One look on the real phone.** Its maker may ship other fonts than the emulator's. Open an Arabic, a Thai and a Japanese
  word and look for empty boxes and for marks cut off. In the Japanese word list the words should be bold: that rule came
  last and was not seen on Android.

## 2 · Persian and Hebrew starters

Both have dictionaries and readings, but no starter. Make one when somebody wants to learn the language.

## Known, and accepted

- **Thai has no "Rare" order.** The word-frequency library has no Thai list, and the app says so.
- **Korean, Greek, Hindi and Turkish have short lists**, so some everyday words have no figure and go last.
