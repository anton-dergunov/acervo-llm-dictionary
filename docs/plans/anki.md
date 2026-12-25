# Anki · better cards, and an app that looks right without it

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

## 2 · Strength bars on the word page, and none without Anki

- **The word page shows the same four bars as the word list**, with today's figures (stability, difficulty and the rest) one tap away. The
  bars keep their meaning, which is stability (`strengthOf` in `web/src/selectors.ts`). "Hardest" keeps using Anki's own
  difficulty, then lapses. A blended score of our own is not needed.
- **With no Anki on the server**, hide the bars, the "Hardest" sort and the "Hard" choice for loops and stories. Today every word is
  drawn as never reviewed. The server already says whether Anki is set up (`configured`, which Settings ▸ Anki reads), and the
  interface needs to know it offline too.
- **With Anki but no reviews yet**, a word shows empty bars, as now.

The [standalone Mac app](standalone-mac-app.md) has no Anki, so it needs the second part.
