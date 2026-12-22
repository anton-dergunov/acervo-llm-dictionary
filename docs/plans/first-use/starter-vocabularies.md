# Starter vocabularies · what is left

**Status:** open. The twenty vocabularies are released (`vocabularies/catalogue.json` names the
release) as words and pictures, and listed in Settings ▸ Data ▸ Import. Everything for the next
release is made and heard: the recordings of all twenty, and their stories and loops, collected in
`data/starter/showcase/`, every text correction made, every story part read in directed voices. The
owner listened to all twenty on the tablet, in a listening account on their server (2026-12-22). What
is left is reading four vocabularies again in a better voice, and the release. How they are designed
and made is [`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md).

**The owner installs the starters once, from the release in step 2.** A rebuilt starter installs only
under another name (the feature doc, "The package").

The runs below go in the owner's terminal. Every paid call goes to the digest Google Cloud project,
through the `vertex` row of `providers.local.json`.

## 1 · Russian, Arabic, Thai and Japanese read again

What the owner heard: WaveNet misplaces Russian stress often. Arabic (unwritten short vowels), Thai
(only a Standard voice) and Japanese (kanji readings, pitch) have the same weakness. They are read
again by a Gemini voice, headwords and examples, every take heard by Whisper (feature doc,
"Recordings"). About 5,200 clips, ~$3, ~5 hours at the voice's per-minute allowance:

```bash
caffeinate -i nice -n 15 .venv/bin/python scripts/starter/record.py run \
  --chain vertex:gemini-3.1-flash-tts-preview --only ru,ar,th-TH,ja-JP --replace --workers 2
```

- **Watch:** it prints every 100 clips; `record.py plan --chain vertex:gemini-3.1-flash-tts-preview
  --only ru,ar,th-TH,ja-JP --replace` says what is left, spending nothing.
- **Resume:** if it stops ("Stopped: … Run the same command again"), run the same command; a clip
  already in the Gemini voice is skipped. A trial on 2026-12-22 recorded the first 44 Russian clips.
- **When it ends**, each vocabulary prints how many takes were heard saying more and recorded again,
  and how many were kept saying more: those are the `"readded"` lines of
  `data/starter/<id>/heard.jsonl` (tracked, like the rest of the builder's record). Read them; a wrong one is recorded again by deleting its
  file and its `clips.json` entry and running the command once more.
- **The owner listens to ten random Russian sentences** (`data/starter/ru/audio/*/example-*.ogg`),
  since nothing automatic judges stress.

## 2 · The release

1. **Re-bundle:** `cd web && npx tsx scripts/starter-bundle.ts`. The other sixteen zips come out byte for
   byte as they are; ru, ar, th-TH and ja-JP change, and so does tr-TR (the Turkish loop's *angry*,
   heard as «F you!», recorded again on 2026-12-22 and collected, not yet bundled). id-ID and nl-NL
   (story parts read again) are bundled already.
2. **Deploy** (`./deploy.sh`): the reader now marks an Arabic word behind its article (`الكلب`), so the
   Arabic stories' words light up. Marks are found when a story is shown, so this is not in the zips.
3. **The owner's go-ahead**, then `npx tsx scripts/starter-bundle.ts --tag vocabularies-2026.12.2`,
   `gh release create vocabularies-2026.12.2 vocabularies/out/*.zip vocabularies/out/SHA256SUMS`, and
   one download link checked (`vocabularies/README.md`, "How they are made").
4. **Text:** in `vocabularies/README.md`, the "Importing costs nothing" paragraph says the recordings
   arrive with the words ("Recordings are made only when you play a word" goes), and "Each one is the
   vocabulary's folder plus its pictures" names the recordings, stories and loops. The feature doc's
   "~125 MB" a zip becomes ~165–175 MB (the zips of 2026-12-22 are 163–174 MB).

The listening account on the owner's server can be deleted after the release.
