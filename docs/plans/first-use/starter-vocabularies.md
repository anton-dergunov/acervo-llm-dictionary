# Starter vocabularies · what is left

**Status:** open. All twenty vocabularies are written, corrected, pictured and bundled, and nothing is
published yet. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md); the folder is
[`vocabularies/`](../../../vocabularies/README.md). Items leave this list as they are done.

## Before the preview

First the first two parts of (3), since a preview puts the transcriptions in people's hands and nothing
can replace an installed starter yet (5); then:

1. **Read the matches where a picture lands**, per vocabulary: the uncovered concepts
   (`build.py status` counts 1–12 a vocabulary), the words with no matched sense, and a sample of the
   senses matched to no concept.
2. **Publish the preview pre-release.** Build with `--tag vocabularies-YYYY.MM.N-preview`, commit, and
   create the release with the zips and `SHA256SUMS`
   ([`vocabularies/README.md`](../../../vocabularies/README.md) has the commands). Check that one link
   there downloads, and import that zip by hand in a fresh profile.

## Before the final release

3. **What the Wiktionary pass left** (measured, read blind and applied:
   [`experiments/starter-wiktionary/`](../../../experiments/starter-wiktionary/README.md)).
   - **Words that nothing has checked**: 41 Thai words (eSpeak NG cannot speak Thai, and no other pronouncer has been
     tried), and whatever eSpeak cannot see in the 469 words of the others it agrees with: tr stress and vowel quality,
     ru reduced vowels, id ə/ɛ. The eSpeak pass read its 162 disagreements blind and applied 13 errors and 14 fills; it caught
     fewer than half of the errors known beforehand
     ([`experiments/starter-wiktionary/`](../../../experiments/starter-wiktionary/README.md), "Round 4").
   - **536 words have no IPA**: ja 328 and ko 203, left empty on purpose because Wiktionary has only a narrow form there
     (the owner's decision), and 5 others: id *orang dewasa* and *rekan kerja* (the two readers split on e against ə)
     and th สีเหลือง, สีเขียว, พาสต้า.
   - **Seven phrases transcribed in part** (listed in the experiment's README): fix or leave, the owner's decision.
   - **Words that agree with Wiktionary can still be wrong**: both readers marked 2 of 304 sampled, so
     somewhere between 0.2% and 2.4% of 7,405. Nothing compares them with anything else; the pronouncer
     would, as a third source, and only the words where it disagrees with both need reading.
   - The readers were one model, so their 97% agreement is steadiness and not correctness. The owner can
     check es, en and ru in `results/fixes.json`, and гостиница, which the judge never saw.
   - Thai *ช็อกโกแลต* has no note any more: the one it had contradicted the corrected transcription.
4. **A second judge from another family** (Claude), on the severity-3 claims only: about 2,100
   corrected articles, 2,567 claims, most in ja-JP (269). The first judge is the composer's own
   family, and whoever corrects does not judge the corrections
   ([`../quality/article-quality.md`](../quality/article-quality.md) §5). It sees the original, the
   correction and each claim, and answers per claim: true, and fixed rightly; or not true, so the
   original part stands; or fixed wrongly, with the right text. Its answers are applied like the
   session's own (`experiments/compose-judge/apply.py`, a run of its own), and what it rejects is a
   measure of the first judge's error rate.
5. **Replacing an installed starter** with a rebuilt one, which 3 and 4 will call for. An import leaves
   a word already held as it is, and a vocabulary's words cannot be deleted together, so today the
   corrected one installs only under another name. Whatever does it must leave alone any word the owner
   added to that vocabulary.
6. **The language audit** ([`../languages/language-support.md`](../languages/language-support.md) §1)
   for the starter languages the owner cannot check (all but Spanish, English and Russian): they are
   machine-checked and labelled so, and each ships as final only once it passes. Check in it which
   variety the Vietnamese voices speak, since `region` cannot say Hanoi.
7. **A licence** for the text and the pictures, stated in `vocabularies/README.md`. Google does not
   claim what Gemini generates, and machine-made content may carry no copyright at all, so the licence
   mostly says what is allowed: CC BY 4.0 is the likely choice, or CC BY-SA if Wiktionary
   transcriptions are folded in (3).
8. **The final release**, and "preview" out of `vocabularies/README.md`.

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

- **Support-language variants:** translate definitions, glosses and notes. The translation sees the
  target word and its sense, never the English alone: *conocer* glossed *know* would become
  Russian знать, which is wrong.
- **Recordings** for every headword and example in the target language, made once, with clear voices,
  in an account with the starters installed, and carried in the bundle; an import never records
  anything. They come free under WaveNet's 4M characters a month.
- **Three stories and three loops per vocabulary**, once bundles carry them. The release zip then
  becomes an export of those vocabularies.
- **The audio lives in the release, never in Git**: it is per language (twenty copies, where a picture
  is one) and regenerable. Measured rates give, per vocabulary, headwords ~3 MB (5.7 KB each), examples
  +17–34 MB (34 KB each), three stories ~7 MB, three loops ~13 MB (4½ min of MP3 at 128 kbps each).
  With the pictures that is ~150–180 MB a zip, and the audio of all twenty is ~0.4–1 GB.
- **B1 sets per language**, which share fewer pictures, and perhaps Egyptian Arabic as a variety pair
  with the standard one.

## Money

What is left that costs anything is the second judge, the stories (about $2 for ten shared ones) and
any more pictures. The $280 on the `digest` Google Cloud project is **trial credit**: used or lost,
lasting roughly until mid-February 2027 but possibly less, so spend it early. **Do not ask Google for
a higher quota, or contact Google about these credits at all**: they are on a reduced tier, and a
request risks a review that takes them away. Throughput is whatever the default quota gives, about one
picture a minute.
