# Settings ▸ Clips: say what the corpus is doing

**Goal.** The page is conceptually simple and should look it: how much is there, what came last night, how fast it grows, and which
clips are wanted. All of that on one page, and quickly.

**Raised by the owner** on 28 December 2026, after using the page:

- **Update** is under Channels, where nobody looks for it.
- Nothing shows how many videos each night brought, or whether YouTube refused.
- The target and the nightly number can only be changed in `deploy/acervo/compose.yaml`, with a deploy.
- The page often says that the corpus is not answering, and works a moment later.
- "Translated in the player: deployment-default" and "Only passages that stand on their own" are not understandable.

## The page

A mock-up in `design/ui-prototype/settings.html` first, with a screenshot for the owner, before any code.

1. **Clip corpus**
   - Videos, languages, and the last update with its result: "Last night: 200 new videos".
   - **Update now** is here. While one runs, the row says so.
   - **A graph of new videos per night**: one bar per night with its number, the total under it. Nights where YouTube refused or a language failed
     look different, and say why when tapped. Several updates in one day are added up. It scrolls sideways for older nights on a phone.
2. **Growth**
   - *New videos per night*, and *Videos per language*. One line says what that means: "About 10 per language each night; 1,500 in about 140 nights".
   - A hint next to the first: more at once makes it likelier that YouTube refuses, and then the update waits for the next night.
3. **Choosing clips**
   - The two switches, in words that say what happens. For example "Look for clips when I add a word", and "Only clips that make sense on their own", with
     the hint "Skips passages that need what was said before. Fewer clips. For words added from now on."
   - *Translated in the player* appears only when it is off, because only then is there something to do. `deployment-default` is a placeholder
     (`src/acervo/speech/provider.py`): the translation is written by the owner's own text models, and the corpus cannot know which one answered.

**Channels** stays a sub-page and holds only the channels.

## Slow, and a false error

`STATUS_TIMEOUT_SECONDS` in `src/acervo/services/clips.py` is 4 seconds. The activity log has `corpus unanswered ... timed out` on 26 December and twice on 28
December 2026 (12:42 UTC). No update was running then.

- **Measure first**, on the server: a first request after a quiet night, and a second one. The counts are not it: they took 0.02 seconds for 555 videos. Suspects: the
  corpus loads the language splitters to check that the index can be searched (`check_ready`), and its memory was moved to disk.
- Fix the cause in the corpus if it is there. A status should not load anything.
- Wait 20 seconds instead of 4. Meanwhile show the last known numbers, as other pages do ([`settings.md`](../features/settings.md) §4). A corpus that is slow is "still loading"; the error is
  for one that does not answer at all.

## Needed first from `spoken-usage-retrieval`

Small additions to its API. Either before its Plan 39 or as part of it, because both change the API and need a release:

- `POST /corpus/operations` accepts an optional target and nightly limit for that update. Without them its own settings count.
- A short history: one small record per update (when, new videos, videos in all, seconds, why each language stopped, refused or not), kept for a year. Today it keeps the last 50 updates
  with every detail (`reports/corpus-operations.json`, `GET /corpus/operations`, operator token). The history starts with those, so the graph is not empty: the nights since 15 November 2026 are in it.

The rest is Acervo's and can be built at the same time as the corpus's Plan 39 or 26.

## Here

- The two numbers belong to the whole server, not to one account, because there is one corpus. They are stored in the database and sent with every update, by the nightly run and by **Update now**. Unset, the
  values in `compose.yaml` count. A column or table needs its step in `src/acervo/db/steps/`.
- `clips/corpus.py` reads the history (the only file that knows the corpus's wire shape), `services/corpus.py` starts updates with the numbers, `api/routes/clips.py` offers both, `web/src/settings/ClipPanel.tsx` draws the page.
- Show only what the owner can act on. This is not a health dashboard (the comment at the top of `ClipPanel.tsx` says why).
- Update [`spoken-clips.md`](../features/spoken-clips.md) §2.10, which describes today's page.

**Done when** the owner can see last night's result and change the speed without a deploy, a slow corpus shows no error, and the page is checked with screenshots on a phone's width.
