# Anki · better cards

Cards go out by themselves a minute after the vocabulary changes, and review state comes back every hour
([`../features/anki.md`](../features/anki.md)). Two things are left.

## 1 · Change the cards

**Starts from the owner's notes** in [`for-me/anki-cards.md`](for-me/anki-cards.md). There is nothing to do before they
exist.

- The look is in `templates/anki/`: the faces, one stylesheet and one script. A change there reaches the devices with an
  ordinary sync.
- **A new field or card type forces a full sync**, so collect every such change and make them together.
- Content written only for Anki, such as a shorter sentence, is a new prompt that needs measuring. Do it only if the notes ask for
  it.
- Render the changed cards with `scripts/preview_anki_cards.py`, for a phone and a tablet, before the owner sees them.

## 2 · Strength bars on the word page

- **The word page shows the same four bars as the word list**, with today's figures (stability, difficulty and the rest) one tap away. The
  bars keep their meaning, which is stability (`strengthOf` in `web/src/selectors.ts`). "Hardest" keeps using Anki's own
  difficulty, then lapses. A blended score of our own is not needed.
- **With Anki but no reviews yet**, a word shows empty bars, as now.
- **On a server without Anki** the word page shows none, as the word list does (`useFeatures`).
