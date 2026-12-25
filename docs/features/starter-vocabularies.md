# Starter vocabularies · words already there

A new user opens an empty Acervo, and every word costs model calls, pictures and recordings before it
is pleasant to study. Twenty **starter vocabularies**, each about 500 everyday words with their full
articles and pictures, let someone try the app the day they install it. They are demos first, and
useful second: a learner should be able to study one for real.

The files people read and download are in [`../../vocabularies/`](../../vocabularies/README.md).

**A starter is an ordinary bundle and becomes an ordinary vocabulary.** It is an `acervo-export/1`
bundle ([`export.md`](export.md)) with no format of its own, it comes in through the one import, and
there is no kind of vocabulary that marks it ([`../architecture/data-model.md`](../architecture/data-model.md)).
Only its name tells it apart: `<Language (Variety)> · Everyday words`, a vocabulary beside the owner's
own words of that language. It is listed in Settings ▸ Vocabularies and installed from Settings ▸
Data ▸ Import ("Reaching them from the app"), or several at once from the laptop with the same
import run headless ([`../operations/deployment.md`](../operations/deployment.md), "Installing the starter vocabularies").
The import queues nothing and spends nothing.

---

## What decides the shape

**Pictures are shared, voices are per language, text is cheap.** A picture shows a meaning, not a
sentence ([`sense-images.md`](sense-images.md) §01), so one picture serves that meaning in every
language. A recording is per target language. Text costs least.

**The concept list is the shared core** (`scripts/starter/concepts.yaml`, 521 concepts in 16 topics).
A concept is one meaning, labelled in English. Where languages cut a meaning differently, the concepts
are cut finer (`fish-animal` / `fish-food` for Spanish *pez* / *pescado*; `know-fact` / `know-person`
for *saber* / *conocer*). A word in any language then has senses, each matched to a concept or to
none, and a matched sense takes the concept's picture. A concept may need two words (Japanese 着る
and 履く for *wear*), and one word may serve two concepts (Russian рука, *arm* and *hand*). Each word
is filed under its concepts' topics. Concept ids are frozen: the pictures and every stored match are
keyed by them.

**The target language is the master.** A vocabulary "Spanish for English speakers" is made once, in
Spanish. The same vocabulary for another support language is a translation of its definitions, glosses
and notes: the same words and senses, with no new compose. The translation sees the target word and
its sense, never the English alone: *conocer* glossed *know* would become Russian знать, which is
wrong. Recordings belong to the target language
only, and anything in the support language is spoken on demand. Loops are the exception: a loop is
audio, so it would ship rendered.

**Starters are defined in the support language**, because a beginner cannot read a definition in the
language they are beginning.

**A2 is the core level, with a little B1.** A2 is "survival plus everyday life", where a shared
picture works in every language. The few B1 abstract words show what the pictures do for an
abstraction (sense-images §01, the *venom* example). Above A2, vocabulary diverges between languages
and fewer pictures can be shared. The demand behind the level and the languages is in
[`../research/starter-vocabularies.md`](../research/starter-vocabularies.md).

**Never carried:** spoken clips from the corpus (other people's audio), and anything from the owner's
own vocabulary or standing rules.

## The vocabularies

Twenty, each built from the whole concept list. Each is for English speakers, with definitions,
glosses and notes in English, except English, which is for Spanish speakers.

| Learn | Variety (`region`) | What building it tests in Acervo |
| --- | --- | --- |
| Spanish | Mexico (MX) | the baseline the owner can check |
| Spanish | Spain (ES) | a variety pair with Mexico: *coche* / *carro*, *vosotros* |
| English | US (US) | the reversed direction: definitions in Spanish |
| French | France (FR) | gender, liaison, nasal vowels in IPA |
| German | Germany (DE) | three genders, cases, capitalised nouns; the owner's own test as a learner |
| Italian | Italy (IT) | double consonants, gender |
| Portuguese | Brazil (BR) | nasal vowels; close to Spanish, so Spanish must not leak in |
| Russian | — | stress, aspect pairs, cases; the owner can check it |
| Mandarin, simplified | mainland (CN) | tones and Pinyin; no spaces between words |
| Japanese | Tokyo (JP) | furigana, segmentation, Rare refused until MeCab ([`../plans/languages/cjk/1-rare-and-taps.md`](../plans/languages/cjk/1-rare-and-taps.md)) |
| Korean | Seoul (KR) | pronunciation that differs from spelling; MeCab |
| Arabic | Modern Standard (none) | right-to-left in every view; vowels unwritten; root morphology |
| Hindi | standard (IN) | Devanagari conjuncts in fonts; gender, postpositions |
| Turkish | Istanbul (TR) | stacked suffixes for search; the dotless ı / İ in case conversion |
| Vietnamese | Hanoi (VN) | tones as stacked accents; Unicode normalisation; spaces between syllables, not words |
| Indonesian | — (ID) | the simple case: no inflection, reduplication (*anak-anak*) |
| Polish | — (PL) | seven cases, a Slavic language in Latin script |
| Dutch | Netherlands (NL) | close to German and English, so mix-ups show; *de* / *het* |
| Greek | — (GR) | its own alphabet, written stress, final ς |
| Thai | — (TH) | no spaces between words at all; five tones; vowels above and below |

- **Standard Arabic**, not Egyptian: courses teach it first, everything written is in it, and a
  dictionary can check it. The variety is a preference, so notes can still name the Egyptian word.
- **`region` is a country**, so it cannot say Hanoi or Standard Arabic. The word-list writer is told
  the variety in words (`variety` in `scripts/starter/vocabularies.yaml`).
- **Who checks it:** the owner checked the word lists of Spanish, English and Russian. The articles
  are machine-written and machine-checked, no native speaker reads them, and the README says so and
  lists what nothing has checked.

## How the articles are made

The builder is a laptop tool, not part of the shipped app: `scripts/starter/build.py`, whose docstring
holds the commands, the free keys and their pacing. Each step is skipped where its work is done, so a
run picks up wherever the last one stopped.

1. **Words.** One call per topic and vocabulary picks the word or words for each concept, merged into
   `words.json`. That list is then reviewed by hand, and a vocabulary is composed only once its list
   is marked reviewed. The review makes minimal changes: consistency inside the vocabulary (one form,
   register and spelling) and good everyday words. It is not a hunt for the closest translation, and a
   kept word whose meaning differs from its concept gets its sense rewritten.
2. **Compose.** One call per word. The builder asks exactly what compose asks and judges the answer
   with compose's own checks (`compose_parts`, [`capture.md`](capture.md), "Compose's checks"), so
   building the starters tests the shipped prompt in twenty languages. Resolve is skipped because the
   word list gives headword, lemma and part of speech. The concept's meaning goes in as the learner's
   note, so the sense the picture is for is not left out.
3. **Translate.** Every definition compose's check doubts for its language is written again in the
   vocabulary's definition language, seeing the word, its glosses and its other senses.
4. **Match.** One call per topic maps each sense to a concept or to none; a later call matches senses
   added since.
5. **Judge and correct.** Gemini 4 Argon listed each article's serious faults (a closed set of kinds,
   no score) and returned it corrected. A correction replaces its draft only if it passes compose's
   check; the few the check refused, and those the judge never answered, were corrected by hand
   ([`../../experiments/compose-judge/`](../../experiments/compose-judge/README.md)). A judge of
   another family (Claude) read a sample of 200 of the 2,563 serious non-IPA claims: it disagreed
   with 10, and only 2 of those were real errors of the first judge, so the corrections stand and no
   full second pass was made ([`../../experiments/second-judge/`](../../experiments/second-judge/README.md)).
6. **Pronunciations and genders.** Each IPA and gender was compared with Wiktionary's, and an IPA
   Wiktionary lacks with eSpeak NG's; two blind readers decided the disagreements, and only errors
   both found were corrected, each asserted on its old value
   ([`../../experiments/starter-wiktionary/`](../../experiments/starter-wiktionary/README.md)). What
   neither can check is left labelled rather than checked further: Thai, which eSpeak NG cannot say,
   and Japanese and Korean, whose words carry no IPA because Wiktionary gives only a narrow form.

When compose's checks change, `build.py revet` applies them to what is already composed: their
coercions land in the drafts, and a word whose reply they now refuse is set aside with its topic's
match file, to be composed and matched again. A corrected article and a hand-fixed one are left alone,
since their draft is newer than the reply: a correction carries `corrected`, and **a hand fix must be
marked in its compose file**, as an entry of `handFixed` (`field`, `from`, `to`, `why`, `at`).

**All three layers are kept** in `data/starter/`: the raw model output, the corrections with the draft
each replaced and the faults behind it, and the owner's own corrections. Hand fixes go into the
builder's files, never into the bundle text, so the layers stay separate. Together they are the
labelled dataset the article test's judge is checked against
([`experiments/article-benchmark/`](../../experiments/article-benchmark/README.md)),
with the same concepts across twenty vocabularies.

## Pictures

497 of the 521 concepts have one shared picture; the other 24 are grammar words and a few that no
picture can carry. Together they reach 95% of the words and two thirds of the 14,971 senses.

- **How they are drawn.** A concept becomes a one-sense English article, so the app's own brief writer,
  template and style table take it unchanged. Each picture was chosen by hand on a review page that
  also catches lettering, since a shared picture is shown under twenty languages
  ([`../../experiments/starter-pictures/`](../../experiments/starter-pictures/README.md)).
- **A sense with no concept has no picture.** Drawing those ~4,800 senses would cost about $160, and
  many are abstract or grammatical. An import draws nothing, so each is drawn only by hand.
- **One picture of a meaning per word.** Two senses of a word matched to one concept show it once, on
  the first.

## Recordings

Every headword and every example is recorded once, in the target language, and carried in the zip the
way any export carries recordings (`audio/<lang>/<slug>/clips.yaml`, [`export.md`](export.md)), so the
import puts each back on the record that says its words and a starter plays offline from the first
day. Definitions are in the support language and are spoken on demand, like any selection.

- **Made on the laptop, not by an import.** `scripts/starter/record.py` reads the builder's final
  drafts and asks the pronunciation package to say each text, with the providers in the gitignored
  `providers.local.json`; no account and no server. Its files go to `data/starter/<id>/audio/`,
  ignored, and reach only the release: they are per language, megabytes each, and regenerable.
  Run twice, it records only what is missing, and drops the recording of a sentence a draft no
  longer says.
- **One clear voice per vocabulary, in its variety.** The plain order's voices (WaveNet, then Standard,
  given as `--chain`), because a headword's recording is a reference ([`pronunciation.md`](pronunciation.md),
  "Two orders, four uses"). The vocabulary's `region` picks the voice through `Provider.voice_options`,
  as on the server: Mexico gets a US Spanish voice, the nearest Google offers, and Thai, which has no
  WaveNet voice, a Standard one. The first voice is pinned for the whole vocabulary: a busy provider is
  waited out rather than passed to a backup, so a voice never changes partway through. `record.py plan`
  prints each vocabulary's voice and what is left, spending nothing.
- **Russian, Arabic, Thai and Japanese are read by a Gemini voice** (`gemini-3.1-flash-tts-preview`,
  `--replace`), headwords and examples alike, because their writing leaves out how a word is said and
  WaveNet guesses it word by word: Russian stress (the owner, a native speaker, heard it misplaced
  often), Arabic's unwritten short vowels and case endings, Japanese kanji readings and pitch, and
  Thai, which had only a Standard voice and no spaces between words. A Gemini voice reads the
  sentence and places them from context. It may also say something other than its text, which WaveNet never
  does — a sentence of its own, or one word as a longer one («пол» as «половину») — so each take is heard
  by Whisper and such a one is recorded once more (`record.py`'s docstring,
  [`experiments/said-otherwise/`](../../experiments/said-otherwise/README.md)); `heard.jsonl` beside the vocabulary's audio lists every check. Chinese stays on
  WaveNet: its risk is a character with several readings recorded alone, where context does not help.
  About 5,200 clips and 96,000 characters, ~$3; the voice's per-minute allowance makes it ~18 clips a
  minute.
- **Vietnamese is meant to be Hanoi's**, and `region: VN` cannot say so. Google labels no `vi-VN` voice
  by region; a third-party voice directory lists all four WaveNet voices as northern. Nobody who
  speaks Vietnamese has listened to them.
- **The bundle writer names them.** `record.py` keys a word's clips by the builder's word key and the
  text spoken; `starter-bundle.ts` gives each the name an export would (`spokenFields`, `wordClips` in
  `transfer.ts`), so the layout has one writer.
- **What it took:** 26,770 clips and 607,000 characters for the twenty, inside Cloud TTS's free
  monthly allowance. es-MX: 1,405 clips, 20 MB, under two minutes.

## Stories and loops

Each starter carries three stories and three loops, so its Stories and Loops lists show what the app
makes on the first day. **Their words are chosen by us, not drawn by the app**, because they are made
to show the starter at its best; everything else is the app's own, and each selection goes in exactly
as a person's would. The choice is `scripts/starter/showcase.yaml`, settled with the owner.

- **Five of the six are the same in all twenty**, so the starters can be compared: two stories (a
  funny one at a wedding, and a nature one on why bees dance, each in a picture style its kind suggests)
  and three loops, one of each kind (a drill, a radio lesson, a story), over the food on a table,
  getting around a town, and feelings. The scenes are concepts, so each language says them in its own
  words.
- **The third story is the language's own**: a custom, a myth or a piece of history from where it is
  spoken (Día de Muertos, the dacha, Urashima Tarō, Wigilia). This is what shows a language at its
  best, and it replaced the plainest shared story, an everyday one. It carries a **note**, the dialog's
  "Anything else?" box, because the kind alone leaves the writer free to pick any custom.
- **Every word has a picture, and no word is in two of a starter's six**, so the six cover 54 words
  and each one is shown at its best. A word is named by its lemma; the few lemmas that two words share,
  a noun and a verb (Hindi खाना, Turkish *yemek*), are named with their part of speech.
- **Six words to a story and twelve to a loop.** A story takes one to eight; six carry it without
  forcing it, in the default four parts. Twelve is the loop dialog's default.
- **Where a language lacks the word, the next concept stands in.** A scene's concepts come with
  spares. A starter with no pictured word for a concept, or whose word for it is already used (Vietnamese
  *buồn* is both *sad* and *bored*), takes the next spare. One was taken for what a loop says aloud: a
  loop speaks a word's `primaryGloss`, and Russian *скучать*'s is "to miss", so Russian's feelings
  loop has *спокойный*, "calm", in place of "bored".

### How they are made

`scripts/starter/make_showcase.py` asks for each selection through the routes the story and loop
dialogs call, so a starter's stories and loops are what the app makes, not something built beside it.
Nothing is deployed and no account is made on the owner's server: the script starts the app's own
server and LexiBeat on 127.0.0.1 against a scratch directory (`data/starter/showcase-run/`, ignored),
makes an account there, and installs each starter into it with the app's own import, headless
(`web/scripts/install-bundle.ts`). The jobs are the app's: the runner, its pacing, its rests, its
checks (Whisper judges a directed passage, as in use).

- **Two providers, each for its own orders, and checked to be the ones named.** The scratch server
  holds only two providers of `providers.local.json`, added through `POST /providers` (which checks each
  with a call that spends nothing): the Google Cloud credentials for pictures and voices, and the Gemini
  API key for the writing. Every order is pinned to the one meant for it, every model in the provider's
  own order. The run takes the
  Google account and project it must be as arguments and never writes them in a tracked file. It refuses
  to start unless the credentials' type, quota project and account agree with them, where the account is
  what the file says or, failing that, what Google says of a token it gives for them (neither: refused,
  never guessed); unless the server then reports the same providers, account and project, passing
  checks, and every order reaching only its own provider; and unless every started process has an
  environment with no other credential in it (no Google variable, no other provider's key, an empty
  gcloud configuration), so that nothing can fall through to another account. After each vocabulary the
  call log is read: a call to any other provider stops the run. A scratch directory begun for one account,
  credentials file and writing key refuses another, so a set is never made half under each.
- **Judged by what exists, not by the job.** A refused picture still ends a story's job `done`, so a
  story is whole when every part has its picture and its narration, and a loop when it has its track
  and is the format that was asked for: a radio lesson that fell back to a drill because a writer or a
  multilingual voice was missing is a failure, since the showcase would otherwise hold two kinds of
  loop. A failed one is queued again only on request, by the route the app's Try again uses.
- **Stories first, then loops.** A vocabulary's loops are asked for only once its stories are whole.
  Asked together, the first story was read while the three loops rendered, the two ran the Gemini
  voices out of their quota, and the story fell through to a plain voice: 14 of the first 39 stories
  were read in part or whole by Wavenet, most changing speaker between parts. Such a story is still
  *whole*, so the run names it after its vocabulary ("read by a plain voice in part 1, 2"), with the
  argument that makes it again.
- **A whole one that is not wanted is made again, not mended.** `--remake ID:IDEA` deletes the story
  or loop through the app's own route and asks for it afresh, once: the scratch directory remembers
  what was remade, so repeating a stopped command resumes it (`--remake-again` remakes one once more).
  Recording a story's parts again cannot
  replace its voice, since a story keeps the voice its first part was read in
  ([`stories.md`](stories.md)), and Try again re-derives what is missing, which for a whole story is
  nothing.
- **Words are found before anything is asked for.** Each word is named by lemma (and part of speech
  where two share one) and must be found exactly once in the starter, and a loop's must have its
  `primaryGloss`; `--check` installs the starters and finds every word without asking for a story, so a
  misnamed word costs nothing.
- **Taken out, then carried.** `web/scripts/starter-showcase-collect.ts` takes each whole vocabulary's
  stories and loops out of the scratch server with `storiesIn` and `loopsIn`, the code export runs, and
  `web/scripts/starter-bundle.ts` carries them into the starter. A story or loop names its words by
  word file, and the scratch account's numbering of two words with one slug is its own, so the builder
  finds each word again by lemma and part of speech (`web/src/starterShowcase.ts`) and refuses one that
  names none or several, or a file that was not collected.
- **Corrections are made through the app, never in the JSON.** A story's and a loop's text is spoken,
  so a correction is a new text read again. `scripts/starter/revisions.yaml` (tracked) lists, for each
  starter and idea, `{from, to, why}` replacements, and `--revise` makes them: a story part's words are
  replaced (`PUT /stories/{id}/parts/{part}`) and the part read again in the story's own voice, with
  `form: [old, new]` where a taught word changes its form so the reader still marks it, and a `form:
  [word, form]` on its own, with no `from` or `to`, where the text uses a form the writer's report lost
  (it is added to the part whose text has it, nothing is read again); a loop's script
  is corrected (`PUT /loops/{id}/script`) and the loop rendered again in its own style and seed, so only
  the lines change; `quoted` names the words of the language being learnt that a corrected intro, outro
  or remark quotes, since only a loop's own words are found without it, and a word left out is read by
  the guide's voice. Loops render one at a time: the first Russian run rendered two at once, ran the
  Gemini voices out of their per-minute quota, and 21 lines fell through to a plain voice. A `from` matches whole sentences, in any of a part's four fields or any line of a
  script but a `direction`. One already replaced reads as `already` and one found nowhere is reported;
  what is pending (a part to read, a loop to render) is remembered, so a stopped run finishes it. The
  vocabulary is then collected again, and the report (each correction and its `why`) is the owner's
  list to check by ear. The bar is an error, not a preference: wrong grammar, a calque, a wrong fact
  or remark, a contradiction (with a neighbour or the picture), a translation that says something
  else, a word forced in, a line left incomplete (Russian «Миша всем рассказывает» said nothing of
  what), and a joke that does not land (a dog "who was the groom's best friend, simply a little late"
  was heard as a drunk guest). A `to` keeps the word the item teaches, in its dictionary form where the language says it naturally (Russian «Ребёнок счастливый»,
  a long form as a predicate, became «Утром Миша — счастливый мальчик», not the short «счастлив» that
  hides the word). What the text cannot fix stays: a few pictures disagree with their story in
  details (a gift box holding a large cake, a bumblebee doing a honeybee's dance), in Greek and
  Turkish the taught "cake" is a plain loaf cake (κέικ, kek) while the wedding pictures show a tiered
  one, and two story titles are off (Arabic "Iftar in Mecca", Vietnamese "The service dog"), since a
  title is not revisable.
- **The loops without a correction are rendered again too** (`--render-again`). The first run's
  tracks were made before a loop take waited for the directed voices, so some lines fell to a plain
  voice. Each is rendered in its own style and seed, the same music, and costs only the lines a
  directed voice never read, because the take cache answers the rest (`loops.md` §2.5). Which ones
  need it is read from the scratch server's jobs, so nothing is kept: a loop is left alone when its
  last job is a change of music finished since the wait was in place.
- **A story part read badly is read again** (`--reread ID:IDEA:N[,N]`, the text unchanged), in the
  story's own voice. Every run ends by naming such parts, from the call log rather than the row: when
  the directed voices run out partway through a part, its remaining passages are read by a plain voice
  while the part keeps its directed pin ([`stories.md`](stories.md)), and a passage that said more than
  its text twice is kept. After `--revise`, three stories had a passage in Wavenet (the Gemini voices'
  per-minute quota) and one a passage reading its direction aloud.

## The package

The package is the top-level [`vocabularies/`](../../vocabularies/README.md), which says how to rebuild
and publish it. It is kept apart from the builder's record in `data/starter/`.

- **One writer.** `web/scripts/starter-bundle.ts` reads each word's final draft and its senses'
  concepts, places the pictures and the recordings, and writes the bundle with `bundleFiles` and
  `wordClips`, the functions export uses. It reads every bundle back through `readBundle` and refuses
  one that does not parse or describes fewer recordings than it carries. The recordings and their
  `clips.yaml` are in the zip only.
- **What is tracked:** the shared pictures (`pictures/`, with `pictures.json`: brief, style, template
  checksum, and the models that wrote the brief and drew it) and each vocabulary's bundle text,
  unzipped, one file per word, readable on GitHub. The pictures are the only original content: chosen
  by hand and drawn without a seed, so they are never treated as a cache. They ship at full size.
- **What is not:** the zips, rebuilt byte for byte from the tracked files (and the recordings, and the
  showcase's pictures, narration and tracks under `data/starter/`, which are ignored like them) and attached to a GitHub
  release (`vocabularies-YYYY.MM.N`, a series apart from the app's), because twenty of them at
  ~165–175 MB, pictures and recordings, do not belong in Git. `catalogue.json` names the release and each
  zip's size and SHA-256.
- **A release** is built with `--tag`, which changes the links and not the zips' bytes. A changed
  bundle is first installed headless on a scratch server (the import spends nothing, ~25 s a
  vocabulary); there is no preview release.
- **Licence: CC BY-SA 4.0** for the text and the pictures. Wiktionary's transcriptions are folded in,
  and share-alike covers them; Google claims nothing of what Gemini makes.
- **A rebuilt starter installs only under another name.** An import leaves a word already held as it
  is, and a vocabulary's words cannot be deleted together, so a person with a starter installed keeps
  their copy when a new release comes out.
- **Placement is by bundle path**: `media/<lang>/<slug>-<n>.webp` is the nth sense of
  `<lang>/<slug>.yaml`, as for any exported picture, so nothing is matched again after import.
  `placement.json` says which shared picture each path takes.

## Reaching them from the app

**Settings ▸ Vocabularies lists the starters, below *Add a vocabulary…*, each a link to its zip on the
release.** That is where someone looking for words to start with looks, rather than at Data. The person
taps one, the browser downloads it, and *Import a downloaded starter…* under the list opens Settings ▸
Data ▸ Import, where they choose it with the panel's picker: the one import, with no route of its
own. The app never downloads a zip itself, because github.com answers an asset with a redirect that
carries no CORS header, so a script cannot follow it, while a link can. The list is
`catalogue.json` compiled into the web build (`web/src/starters.ts`), so showing it makes no network
call and a new release reaches the app with the next build; the README's table builds its links with
the same function.

**The starters of the languages you keep come first**, in your vocabularies' order, and within a
language the one of your vocabulary's variety, so someone learning Mexican Spanish sees Mexico before
Spain. The rest wait under *More languages*. Someone who keeps no vocabulary yet sees all twenty. Each
row says which language it is defined in, since one is not English (English (US) is defined in
Spanish), and its size, since every one is over 100 MB.

## What they cost

The articles were written on free keys: 14,281 calls, $22.92 at list price and nothing charged. The
judge and corrector cost $28.92, pilots included. A shared picture costs about $0.024 in a batch job.
The stories and loops are made on the laptop at about 28 minutes a starter (the first run made 16 in
~7.5 hours, with $7.16 of model cost in its call log); a corrected story part is read again in about a
minute and a corrected loop rendered again in about five.
