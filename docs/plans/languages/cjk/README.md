# Chinese, Japanese and Korean · what is still missing

Each numbered file is one Claude Code session, and can be read on its own. When a session is done, its reasoning
goes into the feature's own document and its file here is deleted.

## Where things stand

| Part | What is built | What is missing | Session |
| --- | --- | --- | --- |
| **Readings** | Tones over characters, Jyutping, furigana with pitch accent, Korean as it is said; search by Pinyin; a new word's reading checked ([`articles.md`](../../../features/articles.md), "Readings"; [`capture.md`](../../../features/capture.md), "Compose's checks") | Nothing | |
| **Rare** (word frequency) | All three ([`loops.md`](../../../features/loops.md)) | Nothing | |
| **Tap a word while reading** | Works without spaces, and measured: the right word for 96% of Chinese taps and 90% of Japanese ([`look-up.md`](../../../features/look-up.md)) | Nothing | |
| **Photos** | All three, printed across or down, and measured ([`photo-capture.md`](../../../features/photo-capture.md), "How well it reads") | Nothing | |
| **Characters** | The Write sheet, for Mandarin ([`writing.md`](../../../features/writing.md)) | What a character is made of | [3](3-character-card.md) |
| **Measure words** | A mention in the notes of about half the Chinese starter's nouns | Shown for every noun a dictionary has one for | [3](3-character-card.md) |
| **Writing Japanese** | Nothing | The Write sheet for kanji and kana | [4](4-japanese-writing.md) |
| **Clips** | Search finds words in all three | Nothing here: which channels are indexed is the corpus's side | |

## Order

3, then 4. Neither depends on the other, apart from one line in session 4: the character card for Japanese comes after
the card itself. Session 4 is proposed, not yet agreed.

## Later

- **Writing practice as a queue.** A Write tab beside Loops and Stories: the owner's characters, each drawn from memory
  when it is due. Worth building once the sheet has been used on the iPad enough to be missed. It needs attempts
  recorded. An attempt is made once and never edited, so it can wait on the device the way a play does
  ([`sync.md`](../../../architecture/sync.md)). It would be per *character* rather than per word, since characters recur
  across words, and the schedule would be read from the attempts rather than stored. It is a new replicated record, so
  a schema change with a throwaway converter. **Recognising a character** on its own, without the word around it,
  would be a second kind of question in the same queue.
- **Pictures over pictographic characters** have a plan of their own ([`../character-pictures.md`](../character-pictures.md)).
  They go on session 3's card once they are chosen.

## Not planned, and why

- **A stored relation between characters and words.** What a character is made of is the same for every owner, so it is
  shipped data, like the strokes; which words share a character is read off the headwords.
- **Measure words as a field of the word**, as gender is. It would cover Japanese, Korean and Thai too, but almost
  nothing could check what a model wrote there: a search of the installed Wiktionary dictionaries finds a mention for 22 of
  312 Japanese nouns, 14 of 312 Korean and 17 of 310 Thai. Come back when someone is learning one of them in earnest.
- **Taiwan's stroke order** for Traditional characters. It needs a second dataset, and is worth it only when someone
  learns Traditional in earnest.
- **Showing compose the dictionary's Jyutping** before it writes one. Readings are checked afterwards already, and the
  model would copy the dictionary's own mistakes (阿姨, 姐姐). Come back if Cantonese readings turn out wrong in use.
