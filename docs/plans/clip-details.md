# Say more about clips and their channels

**Goal.** Two small changes for a learner who does not know the channels, the varieties of the language, or the language codes. Both need only what the client already receives.

## 1. What kind of speech a clip is

**Why.** The search list and the player name only the channel and the video. A beginner cannot hear yet whether a speaker is from Taiwan or the mainland, or tell a slow lesson from a fast
conversation, and has to try each clip. The corpus knows this for every channel and already sends it.

**Show** beside the channel name, quieter than it: the variety, then the kind of speech, such as "Mainland China · vlog, slow speech, beginner".

- **In the search list:** the `.src` line of `ClipSearch` in `web/src/ClipDialog.tsx`. `searchClips` in `web/src/clips.ts` drops the fields today: carry over `row.video.varieties` and `row.video.speech_style`.
- **Under the player**, for a clip already on a word too: from `view.clip.video`, so nothing new is stored in the graph. A clip the corpus no longer holds shows none.
- **Missing labels are normal.** A channel added by hand in Settings has none. Show nothing then, not a placeholder.
- **The labels are free text in English.** Settings ▸ Clips ▸ Channels already joins the same two lists into its hint (`web/src/settings/ClipPanel.tsx`); use one function for all three places. Two or three
  labels are enough in the list, where the line is short on a phone.
- **`speech_style` may be out of date** for videos downloaded before a label was corrected. The corpus fixes that in its own Plan 37.

## 2. Languages in Settings ▸ Clips ▸ Channels

**Why.** They are in the order of their codes, which nobody sees: Chinese comes last because its code is `zh`.

- Sort them by their English name and show a flag before it. `languageOf(code)` in `web/src/languages.ts` gives both.
- The change is in `grouped()` and the language row of `web/src/settings/ClipPanel.tsx`.
- The list of indexed languages on the Clips page (`languages.map(...)` in the same file) gets the same order.

## Done when

- Tests cover a passage with labels, one without, and the order of the languages (Arabic first, Chinese before Dutch).
- Both are looked at on a phone's width, and `docs/features/spoken-clips.md` says what is shown.
