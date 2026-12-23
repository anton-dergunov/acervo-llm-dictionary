# Swap a clip for another one

**Status:** not started.

An article's clip can only be removed today. When a clip is wrong, you should be able to see the other passages the corpus has for that
word and take one of them, the way a picture can be changed.

## The dialog

Opened from the clip, shaped like the picture dialog (`web/src/ImageDialog.tsx`):

- the clip, its channel and its translation;
- **the other passages found for this word**, any of which can take its place;
- **choose again**, which asks the model once more;
- **remove**, and never suggest this one again.

## What has to be built first

**A removed clip must stay removed.** A clip's id is made from its meaning and its passage, so if a new search picks the same passage, it lands on the
removed record and brings it back, with no error. Pictures had this problem and solved it with a `suppressed` field
([`../features/sense-images.md`](../features/sense-images.md)); clips need the same
([`../features/spoken-clips.md`](../features/spoken-clips.md) §2.4a).

That field changes the stored records, so it needs a throwaway converter (`scripts/throwaway/`), a new `LOCAL_SCHEMA_VERSION` and the transition
commands.

## Details

- **Search again for the other passages; do not store them.** A search calls no model, and storing them would keep text you never chose.
- **A passage you pick has no translation yet**, because the model translates only the one it chose. Picking one costs one small model call.
- The passage itself is never edited or trimmed. Where a passage starts and ends is the corpus's job (`spoken-usage-retrieval`).
- [`quality/5-clip-prompt.md`](quality/5-clip-prompt.md) improves which clip is chosen in the first place.
