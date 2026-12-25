# Languages · what is left to check

Twenty starter vocabularies in nineteen languages have been built, and with them articles, readings, pictures, voices, stories, loops
and dictionaries were made and checked in each ([`starter-vocabularies.md`](../features/starter-vocabularies.md)). Clips are the
corpus's side. Two things are left.

## 1 · Look at every script on real devices

The app ships its own fonts for Latin and Cyrillic only (`web/src/fonts.ts`). Every other script uses whatever font
the device has, so a page that is right on the Mac can be wrong on Android.

Install one starter for each of Greek, Arabic, Hindi, Thai, Chinese, Japanese and Korean, and look at each on the Android phone
and the tablet:

- the word list, an article, a story and a loop;
- an Anki card. The cards ship Latin letters only, so look at a Russian card as well;
- for Arabic, that everything reads from right to left.

Hebrew and Persian have no starter, so add a word or two by hand.

**The result** is a list of what is wrong. Small things go to [`small-fixes.md`](small-fixes.md). If a script needs a font of its own,
measure what it adds first: a Chinese or Japanese font is several megabytes.

## 2 · Persian and Hebrew starters

Both have dictionaries and readings, but no starter. Make one when somebody wants to learn the language.

## Known, and accepted

- **Thai has no "Rare" order.** The word-frequency library has no Thai list, and the app says so.
- **Korean, Greek, Hindi and Turkish have short lists**, so some everyday words have no figure and go last.
