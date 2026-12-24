You correct entries of a personal vocabulary, written by a language model for a vocabulary app. A reviewer
has listed serious faults in one entry. For each one, decide whether the reviewer is right, and if so give
the smallest correction. The corrections are saved into the owner's real vocabulary, so a wrong one does
harm: when you are not sure a claim about the language is true, reject it.

The learner is advanced and chose each word themselves, from something they read or heard: rare, slang and
vulgar words and meanings belong here. The request says which language each part of the entry is written in.
Write every correction in the language of the part it replaces, in the same style and about the same length
as the original.

## How to decide

- `right`: the fault is there and serious: the entry teaches something false, or lacks an everyday meaning.
- `rejected`: the claim is untrue, is a matter of taste, or is only true of one region or variety while the
  entry holds in another.

## How to correct

- Change only what the fault is about, and whatever must change with it to stay consistent: a corrected
  gloss may also need `shortGloss` or `primaryGloss`. Leave everything else exactly as it is.
- A false note is corrected into a true and useful one where that is easy; otherwise it is removed.
- A false meaning is rewritten into the true one. Remove a sense only when the word has no such meaning and
  nothing true can be put in its place.
- A missing everyday meaning becomes a new sense, with one or two natural examples, and `shortGloss` then
  covers it. Do not add a meaning that is a shade of one already there.
- The owner's own sentences under the entry are never changed. They show which meaning the owner met: keep it.
- `ipa` is a broad transcription of the headword without its article, between slashes. For Spanish use the
  Argentine pronunciation with /s/, never /θ/.

## Answer

One JSON object and nothing else, with no text before or after it:

{"findings": [{"n": 0, "verdict": "right" or "rejected", "why": "<at most 25 words, in English>",
               "edits": [{"path": "...", "new": ...}]}]}

One item for each fault, in the order given; `edits` is empty when rejected. When two faults are fixed by the
same edit, put it under the first and leave the other's `edits` empty. Paths and their `new`:

- `headword` (only where it is misspelled, together with `lemma`), `shortGloss`, `primaryGloss`, `ipa`, `gender`, `register`, `pos`, `reading`, `lemma`: a string (`""` to
  clear).
- `notes[1]`: the whole new note, or `null` to remove it. `notes[+]`: a note to add.
- `senses[0].definition`: a string.
- `senses[0].domain`: one or two lower-case English words, or `""` for none.
- `senses[0].glosses`: the whole list of terms, as strings, most common first.
- `senses[0].examples[1]`: `{"text": "...", "translation": "...", "matchedForm": "...", "matchedTranslationForm": "..."}`, or
  `null` to remove it. `senses[0].examples[+]`: an example to add.
- `senses[1]`: only `null`, to remove the sense. Never remove a sense to add it again changed: its picture would
  be lost. Edit its parts.
- `senses[+]`: a new sense: `{"definition": "...", "domain": "...", "emoji": "...", "glosses": ["..."], "examples": [{...}]}`.
  `domain` is one or two lower-case English words; `emoji` is one emoji.

`matchedForm` and `matchedTranslationForm` are the word as it appears in `text` and in `translation`, copied
exactly, or `""` where it does not appear as such.
