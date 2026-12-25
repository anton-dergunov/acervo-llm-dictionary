# Session 3 · The character card, and measure words

**Goal.** Tap a character in a Chinese word and see what it is made of, and which of your words share it. And see beside a noun the
measure word it takes.

**Why.** For a European learner the characters are the hard part. A dictionary already explains any character; what it cannot
do is explain it through *the words you chose*. A measure word is to a Chinese noun what gender is to a Spanish one:
一**本**书, 两**条**腿. It has to be learned with the word, and today it is only mentioned in some notes.

## The character card

Most characters are a part for meaning and a part for sound: 妈 *mother* is 女 *woman* beside 马 *mǎ*, which is there only for
its sound. Seeing that is the nearest thing Chinese has to the roots European languages share.

The card shows, for one character:

- its parts, each with its meaning and reading, and **which one carries the meaning and which the sound**;
- **your other words with it** (电 → 电脑, 电话, 电影), each opening its article;
- **Write**, which opens the sheet on that character;
- later, its picture ([`../character-pictures.md`](../character-pictures.md)). The card does not wait for it.

## Measure words

`书 · 本 běn`, on the line under the headword where a Spanish noun shows its gender. Where the dictionary lists several, show the first
two or three. Where it has none, show nothing.

- **Looked up, never asked of a model**, as the Japanese pitch accent is. It reaches every word already saved.
- **No new field**, so no schema change and no converter.
- Mandarin only: CC-CEDICT lists Mandarin's, and Cantonese often uses others.

## Steps

1. **Make the two tables**, each by a script beside it, from a pinned source:
   - parts, meaning part and sound part per character, from Make Me a Hanzi's `dictionary.txt`;
   - measure words per noun, from CC-CEDICT's `CL:` notes.
2. **Check the parts before showing them.** Compare the meaning and sound parts of 100 common characters with the "Glyph origin" of their
   Wiktionary entries.
3. **Design both in the prototype**, on the tablet and the phone, and show the owner before building.
4. **Build**, with the credits in Settings ▸ About.

**Done when** both show on the owner's Chinese words, offline too, and the design is in
[`articles.md`](../../../features/articles.md).

## Details

- **Ship both tables inside the web build**, loaded when first needed, rather than through the server. They are small enough:
  CC-CEDICT has 1,556 entries with a measure word, about 64 KB, and the parts should come to a few hundred KB. Then they need no route and no
  store on the device, and work offline from the start.
- **Do not show the origin hints of `dictionary.txt`.** For characters it calls pictures or ideas they are often folk
  stories: checked against Wiktionary for the character pictures, 192 of 584 turned out to be sound-and-meaning characters
  instead. Show the parts alone for those. The verdicts already made are in `experiments/character-pictures/results/full/argon/`.
- **Coverage of the Chinese starter's 571 characters:** 561 have parts, 291 of them a meaning part and a sound part, and 164 are in two or
  more of its words. Of its 315 nouns, 198 have a measure word in CC-CEDICT, and for only 24 of those is it just 个.
- **Match a measure word on the reading too**, not only the characters: three headwords have more than one entry with one.
- **CC-CEDICT's download address always serves the newest file**, so a digest pinned to it breaks at the next release. Commit
  the small extracted table with its date instead.
- **Licences:** Make Me a Hanzi's `dictionary.txt` is LGPL 3 or later, pinned in `experiments/character-pictures/pin.json`;
  CC-CEDICT is CC BY-SA 4.0.
- **The headword's text must stay the word**: the readings over it are generated content for that reason. And no
  character may move when the measure word appears.
- **Code:** `web/src/Reading.tsx`, `web/src/LexemeArticle.tsx` (`openWriting`, and the line with the gender),
  `web/src/writing/`, `web/src/selectors.ts` for the words that share a character.
- **Left alone:** the notes that already mention a measure word, and Anki.
