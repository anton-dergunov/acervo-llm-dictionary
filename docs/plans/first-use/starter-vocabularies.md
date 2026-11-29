# Starter vocabularies · what is left

**Status:** open. All twenty vocabularies are written, corrected, pictured and bundled, and nothing is
published yet. How they are designed and made is
[`../../features/starter-vocabularies.md`](../../features/starter-vocabularies.md); the folder is
[`vocabularies/`](../../../vocabularies/README.md). Items leave this list as they are done.

## Before the preview

The Wiktionary pass (3) comes first; then:

1. **Read the matches where a picture lands**, per vocabulary: the uncovered concepts
   (`build.py status` counts 1–12 a vocabulary), the words with no matched sense, and a sample of the
   senses matched to no concept.
2. **Publish the preview pre-release.** Build with `--tag vocabularies-YYYY.MM.N-preview`, commit, and
   create the release with the zips and `SHA256SUMS`
   ([`vocabularies/README.md`](../../../vocabularies/README.md) has the commands). Check that one link
   there downloads, and import that zip by hand in a fresh profile.

## Before the final release

3. **The Wiktionary pass, mechanical and free** (measured and applied 29 Nov 2026: 148 transcriptions, missing
   ones and lemmas, and the Russian *отель* is now *гостиница*,
   [`experiments/starter-wiktionary/`](../../../experiments/starter-wiktionary/README.md)), before the preview, since a preview would put the
   worst transcriptions in people's hands and nothing can replace an installed starter yet (5). Two
   sessions, **measure** and **apply**, with the owner's decision on the rules between them.

   *What it checks.* Every starter word's IPA and gender, by compose's own checks
   (`dictionary_check.ipa_verdict`, the phone error rate; `gender_verdict`), against the served
   dictionaries and the ten compiled for the judge only (`data/dictionaries/judge/`: tr, pl, el, nl,
   ko, th, ar, hi, vi, id). Compose never checked those ten, and they hold the worst transcriptions
   (vi-VN 43% of articles with an IPA fault, tr-TR 25%, ar 18%, th-TH 17%).

   *Measure.* A new directory under `experiments/` with its results. It reads the starter drafts as
   corrected (`data/starter/<vocabulary>/compose/*.json`, `draft`). For Wiktionary's side it streams each
   cached source once (`data/dictionaries/src/kaikki.org-dictionary-<Language>.jsonl`) and keeps the
   starter words' raw records (`keys_for` the headword), because a record there holds what the artifact
   leaves out: the etymology, and which variety each transcription is for. Variety is in `sounds[].tags`,
   `note` and, for Chinese, `raw_tags`:

   | Source | Transcriptions with a tag | What the tags say |
   |---|---|---|
   | Portuguese | 99.8% | `Brazil`, `Portugal`, with regions inside each |
   | English | 70% | `General-American`, `US`, `Received-Pronunciation`, `UK`… |
   | Vietnamese | 65%, the rest in `note` | `Hà-Nội`, `Huế` |
   | Chinese | 100% | Mandarin, Cantonese, Hokkien, Wu… |
   | German | 5% | `Germany`, `Austria`, `Switzerland` |
   | Arabic | 4%, dialects | untagged is mostly the standard language |
   | Spanish, Thai, Japanese | almost none | Spanish lists its varieties without saying which |

   Compare within the word's part of speech, and count what that changes against all of a headword's
   articles together, which is what compose does: if it is better, it is a change to propose for compose.
   A transcription tagged `plural` is not the headword's ([`../issues.md`](../issues.md)).
   An Arabic key without its vowels holds every word spelled so, so there a record is the word's only
   when its own vowelled spelling (`forms`, `head_templates`) is. Count the disagreements per language
   and read a sample, to learn where the false alarms are (variety, broad vs narrow transcription, tone
   notation) and which are real. The same report answers
   [`../quality/dictionary-checks-languages.md`](../quality/dictionary-checks-languages.md) for
   Russian, German, French, Italian, Portuguese and Japanese. It ends with rules per language, for
   the owner to decide.

   *Apply.* Take Wiktionary's transcription where the two clearly disagree and Wiktionary has one for
   the vocabulary's variety, and require tone in vi and th. The Japanese readings the corrections
   filled in (187 words) are compared with the dictionary's kana the same way (JMdict's `reading`); that
   comparison is new, since `reading_verdict` reads only Pinyin. Wiktionary is CC BY-SA: a starter that
   carries its transcriptions says so. Then bundle again. This settles the 877 articles whose only
   severity-3 claim is IPA. **Left of it:** the 671 words with an IPA and no Wiktionary transcription to compare
   (a rule-based pronouncer as the second source, [`../quality/dictionary-evidence.md`](../quality/dictionary-evidence.md)).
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
