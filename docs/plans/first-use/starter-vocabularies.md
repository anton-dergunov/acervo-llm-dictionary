# Starter vocabularies · what is left

**Status:** open. All twenty vocabularies are written, corrected, pictured and bundled; what is left
before they ship is the release. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md); the folder is
[`vocabularies/`](../../../vocabularies/README.md). Items leave this list as they are done.

## The release

The checks end here: the starters ship machine-written and machine-checked, labelled as such, and the
owner reads only the result. There is no preview pre-release; a scratch server does its job.

1. **Re-bundle** (`web/scripts/starter-bundle.ts`) and run `build.py status`; its counts of
   uncovered concepts (1–12 a vocabulary) go into `vocabularies/README.md`.
2. **`vocabularies/README.md`**: "preview" out; the licence, **CC BY-SA 4.0** for the text and the
   pictures (Wiktionary's transcriptions are folded in, and share-alike covers them; Google claims
   nothing of what Gemini makes); one line that the articles were written and checked by models and
   not reviewed by a native speaker; and what nothing has checked: the IPA of 41 Thai words (eSpeak
   NG cannot speak Thai), 536 words with no IPA (ja 328 and ko 203 on purpose, as Wiktionary has only
   a narrow form there; id *orang dewasa*, *rekan kerja*; th สีเหลือง, สีเขียว, พาสต้า) and the seven
   phrases transcribed in part
   ([`experiments/starter-wiktionary/`](../../../experiments/starter-wiktionary/README.md)).
3. **Install a changed bundle headless on a scratch server**, then, with the owner's go-ahead,
   `starter-bundle.ts --tag vocabularies-YYYY.MM.N` and the release with the zips and `SHA256SUMS`
   ([`vocabularies/README.md`](../../../vocabularies/README.md) has the commands). Check that one link
   there downloads.

## Install from inside the app

Built with the first-run guide ([`first-run-guide.md`](first-run-guide.md), step 2) and the standalone
app. Until then a person downloads a zip from the release and uses Settings ▸ Data ▸ Import. The
design, so it adds a source and not a second import:

- The browser cannot fetch a release asset (github.com's redirect carries no CORS header), so the
  server does. `GET /starters` answers the shipped `vocabularies/catalogue.json` and which zips it
  holds; a `fetch-starter` job downloads the zip the catalogue names (the catalogue is the
  allow-list), checks its SHA-256 and keeps it under `<data>/starters/` as a cache, with its failure
  sentence in `admin log`; `GET /api/acervo/starters/{file}` serves it (bearer, `FileResponse`).
- The import panel lists the catalogue as a second source, "Start from a ready vocabulary". Choosing
  one fetches through the server, then shows the same confirmation — as a new vocabulary, or added
  to one of the owner's of its language — and runs the same `importThroughServer`. An import spends
  nothing: no job, no model call, and its senses without a picture stay without one
  ([`../../features/export.md`](../../features/export.md), "Import").
- Pictures then travel server → device → server (~125 MB each way). If that is slow on a tablet,
  the picture route can take "from starter X, path P" instead of the bytes: the same route.

## Other work in the app

- **Bundles that carry stories and loops**, with their pictures and audio
  ([`../../features/export.md`](../../features/export.md) lists what a bundle holds; today it holds
  neither). It is useful beyond starters: it is how a story or loop moves between servers.
- **A part of speech for conjunctions and prepositions.** The app's list has none, so *but* and
  *with* are filed as `expression`.

## Later

- **Replacing an installed starter** with a rebuilt one. An import leaves a word already held as it
  is, and a vocabulary's words cannot be deleted together, so today a rebuilt one installs only under
  another name. Whatever does it must leave alone any word the owner added to that vocabulary. Not
  needed while no starter is installed anywhere.
- **Support-language variants:** translate definitions, glosses and notes. The translation sees the
  target word and its sense, never the English alone: *conocer* glossed *know* would become
  Russian знать, which is wrong.
- **Recordings** for every headword and example in the target language, made once, with clear voices,
  in an account with the starters installed, and carried in the bundle; an import never records
  anything. They come free under WaveNet's 4M characters a month. Check which variety the Vietnamese
  voices speak, since `region` cannot say Hanoi.
- **Three stories and three loops per vocabulary**, once bundles carry them. The release zip then
  becomes an export of those vocabularies.
- **The audio lives in the release, never in Git**: it is per language (twenty copies, where a picture
  is one) and regenerable. Measured rates give, per vocabulary, headwords ~3 MB (5.7 KB each), examples
  +17–34 MB (34 KB each), three stories ~7 MB, three loops ~13 MB (4½ min of MP3 at 128 kbps each).
  With the pictures that is ~150–180 MB a zip, and the audio of all twenty is ~0.4–1 GB.
- **B1 sets per language**, which share fewer pictures, and perhaps Egyptian Arabic as a variety pair
  with the standard one.

## Money

What is left that costs anything is the stories (about $2 for ten shared ones) and
any more pictures. The $280 on the `digest` Google Cloud project is **trial credit**: used or lost,
lasting roughly until mid-February 2027 but possibly less, so spend it early. **Do not ask Google for
a higher quota, or contact Google about these credits at all**: they are on a reduced tier, and a
request risks a review that takes them away. Throughput is whatever the default quota gives, about one
picture a minute.
