# Capture · getting a word in

Capture is make-or-break: past a few seconds you stop doing it, and every other feature is moot. A
word arrives as a scrap of text — a word, or a sentence containing it — and leaves as a complete
article the owner reads before it is saved.

---

## One server pipeline, several thin transports

> **DECISION: one capture pipeline on the server. Every way in is a thin client against it.**

Transports have very different lifespans and platform constraints, while what they submit is the same:
some text, optionally the sentence around it, a source URL and title, a headword hint. Keeping the
intelligence on the server means a new transport is an afternoon and losing one costs nothing.
**Adding a transport must not add a second pipeline**: every path goes through
`services/capture/pipeline`.

| Transport | Route | What it is for |
|---|---|---|
| **Add ▸ Text**, in the app | `POST /capture`, then the ordinary save | the floor — a word you *heard* has no source to share from |
| **Add ▸ Photo** | `POST /photo/read`, `POST /capture/resolve`, then `/capture` | a word met on a printed page or a sign ([`photo-capture.md`](photo-capture.md)) |
| **A word tapped while reading** | `POST /capture/resolve`, then `POST /captures` into the Inbox | a word met in a story, a loop or an article ([`look-up.md`](look-up.md)) |
| **"Add to my words"** on a dictionary entry | `/capture` with the entry as `reference` | promoting an external entry ([`dictionaries.md`](dictionaries.md)) |
| **A notes file**, `scripts/ingest_vocabulary_file.py` | `POST /captures`, a job | walking a messy vocabulary file into the Inbox |

The share sheets, a browser extension, an iOS Shortcut and the rest are surveyed, with the experiments
that decide between them, in [`../plans/capture-transports.md`](../plans/capture-transports.md). An iOS
Shortcut cannot end in Acervo's review screen — iOS has no deep link into an installed home-screen web
app, whose storage is separate from Safari's, and no share target for one — so on iOS a transport
either posts and walks away into the Inbox or confirms inside Shortcuts first.

**Capture is online by nature.** Building an article means calling a model on the server, so there was
never a capture that worked on a plane; online-only writes take away nothing it had.

## Resolve, then compose

Two model calls, assembled on the server from tracked prompts (`prompts/acervo_resolve.md`,
`prompts/acervo_compose.md`):

1. **Resolve** decides what the text is about — which word or phrase, which language, which of the
   sentences are the learner's own, and, walking a file, how many lines that entry occupied. That answer
   is what makes the rest safe: the word's vocabulary is chosen before anything is generated (below),
   and a word that vocabulary already holds returns the entry it has rather than a near-duplicate. The submitter may name the word (`headword`), which is a hint resolve still
   corrects, not a bypass of it.
2. **Compose** writes the article from the definition and the learner's own sentences, choosing from
   the owner's real topics and glossing into the languages the vocabulary asks for. Every prose field in
   its prompt states which language it is written in. The owner's standing rules (Settings ▸ Rules,
   [`standing-rules.md`](standing-rules.md)) are appended to it, and an optional request in Add
   ("Anything to ask the generator") travels with it.

**Which vocabulary.** A device sends the vocabulary in view as `vocabulary`; resolve says the language.
The word goes in the vocabulary sent when it is in that language, else in the owner's only vocabulary
of that language (`choose_vocabulary` in `services/capture/pipeline.py`). None of that language is
`409 language_not_configured` ("Add it in Settings"); several, none of them sent, is
`409 vocabulary_ambiguous`, naming them and carrying their ids for the device to ask with. The answer
names the `vocabularyId` chosen, and Add and a queued capture save into it.

The device asks the same question wherever a word is added, with one component (`WhichVocabulary.tsx`):
"This looks like Spanish. Which of your Spanish vocabularies does it go in?", one button per
vocabulary. A capture, a dictionary's Add and a photo's Add show it under the composer and send the
same capture again naming the one chosen; a photo's or a reading look-up asks before Add is offered,
and the chosen vocabulary goes for the rest of that photo. A document typed in YAML is held to the same
rule on the device (`targetVocabulary` in `selectors.ts`): when it names a language with several
vocabularies, none of them in view, Save waits for the answer. A queued capture has nobody to ask, so
it fails with that sentence, which `admin log --failed` shows; the notes-file script names the
vocabulary with `--vocabulary NAME`.

The model answers in JSON mode and the shape is checked by Acervo's own parser — no schema is ever
sent ([`../architecture/models.md`](../architecture/models.md)). Resolve and compose run on the
owner's `text` chain; a tapped word's resolve — on a photo, or in something being read — runs alone on
the faster `quick` chain.

**Which model to put first.** For articles, 3.8 Flash. On 200 everyday words in 20 languages it makes about a fifth of
3.5 Flash-Lite's serious mistakes (0.08 an article against 0.38: a false note, a missing everyday meaning, an unnatural example),
at about $0.008 an article. 3.1 Pro, at four times the price, makes no fewer. Compose's checks catch what a rule can see, but
not these: among the answers they let through, Flash-Lite still makes four times as many. The prompt does not close the gap.
Three rules aimed at Flash-Lite's commonest mistakes changed nothing that held up on the test words
([`experiments/article-benchmark/`](../../experiments/article-benchmark/README.md), "Prompt changes"). So keep Flash-Lite's
free allowance behind Flash, not in front of it.

**Provenance is carried by the records, not a flag.** The learner's sentence is kept verbatim as an
`attestation`, and the example drawn from it says so and names it; an example the model invented
carries the model that wrote it. Both are created by one save, which is why a document that names no
stored entry may carry ids its producer minted.

### Compose's checks

Compose's answer is judged **inside the chain**, in the callback that asks each pair
(`services/capture/vet.py`, through `llm_json`'s `check`). A model whose answer fails a check is passed
over and the next pair in the owner's order answers. If the check ran after the walk instead, one weak
answer from the head of the chain would refuse the capture while a stronger model behind it was never
asked. What compose sends and the check it passes are built by one pure function, `compose_parts`,
so the starter builder (`scripts/starter/`) asks a model exactly what compose asks and judges the
reply the same way. Each rule has one of five dispositions:

| Check | Disposition |
| --- | --- |
| Not an object, no senses, a Chinese entry with no reading | refuse and demote |
| Glosses (`primaryGloss`, `shortGloss`, `domain`, the first gloss language's terms) in a script `glossLangs[0]` is not written in | demote |
| Notes (the word's and its examples') in a script `notesLang` is not written in, the word itself left out | demote |
| A definition in a script `definitionLang` is not written in, the word itself left out | demote |
| A word written in two scripts anywhere in the article (`σπίti`), except kanji, kana and Latin together, Hangul with hanja, Latin capitals joined to Hangul (`PC방`), and a transcription: Latin with `θ`, `β` or `χ`, carrying `ˈ ˌ ː ˑ` or between slashes or brackets (`/θɔt/`) | demote |
| An example mostly in a script the word's language is not written in | demote |
| The headword differs from the one resolve settled | coerce to resolve's |
| A Russian stress mark typed as a Latin accented vowel (`писáть`) | coerce to the Cyrillic vowel and U+0301 |
| `reading` outside Chinese and Japanese; a Japanese one not in kana, or for a word with no kanji; a Cantonese one not in Jyutping | drop the field; katakana and spaces are coerced to plain hiragana, Jyutping to lower case with one space between syllables and one tone digit on each |
| `ipa` that transcribes the article as well as the word (`der Stern /deːɐ̯ ʃtɛʁn/`) | coerce to the word's, in the form the headword shows |
| `gender` on a part of speech that has none (only a noun, phrase or idiom has one), or one the language does not have, by CLDR's grammatical features (`acervo/grammatical_gender.py`) | drop the field; a Dutch, Danish or Swedish masculine or feminine is coerced to `common` |
| `primaryGloss` is one term: no `;`, `,` or `/` | coerce to the first term |
| An emoji is one grapheme cluster | coerce to the first cluster |
| `domain` is one or two lower-case words, distinct between the senses of one word | lower-case; drop the field if longer or repeated |
| The word's `emotion` is 3–12 words, has no emoji, and does not repeat one of its examples' emotions | drop the field |
| A definition a language identifier reads as another of the vocabulary's languages in the same script (the word's, the first gloss language, the notes'), with confidence 0.7 or more | demote softly |
| A Mandarin `reading` against an installed dictionary's, Pinyin on both sides | demote softly on `neutral-only`, `tone-mismatch`, `mismatch`; pass `match` and `sandhi-only` |
| A Cantonese `reading` against an installed dictionary's, for a word of two characters or more, Jyutping on both sides | demote softly on `tone-mismatch`, `mismatch`; pass `match` |
| A Cantonese word written with characters and left with no Jyutping reading | demote softly, as incomplete: an answer that has a reading is kept before it |
| A Japanese word with kanji and no hiragana reading (romaji counts as none, since the reading rule drops it) | demote softly, as incomplete |
| A Vietnamese `ipa`'s tones against the headword's spelling, syllable by syllable (`acervo/vietnamese_tones.py`) | demote softly on a tone that differs; as incomplete on a syllable with no tone it can read, or no `ipa`; pass when the syllables do not line up (`taxi`, `/tak̚˧˦ si˧˧/`) |
| `ipa` against a dictionary entry of the same form, any of its variants (not Chinese, whose IPA is derived from the reading) | demote softly when the phone error rate is over 0.2 |
| A noun's `gender` against the dictionary's genders | demote softly on a mismatch; no gender from the model passes |

- **The refusals are the draft's own.** The three conditions live once, in `draft.refusal_of`, and are
  read by both the check and `draft_from`, so the check can never accept what the draft would refuse.
  When every pair fails, the owner reads the refusal a single model always gave ("…returned an entry
  with no meanings, so nothing was created").
- **Script is a proxy for language.** It can be checked mechanically, and it catches the measured
  failure: `llama-3.3-70b` glossed in English 28% of the time for Russian-first vocabularies
  (`experiments/compose-lesson-line/`). A language's scripts come from its likeliest script in CLDR, so
  no language is listed by hand. Two languages written in one script are never told apart, so the check
  cannot fire for Spanish glossed into English.
- **A definition's language is also read within one script.** The measured failure: Flash Lite 3.5
  wrote 30–50% of its definitions in the word's own language for vocabularies that define in English
  (Italian defined in Italian), which script cannot see. `lingua` chooses only among the vocabulary's
  own languages, because asked among every language it knows, a short English definition spreads its
  confidence too thinly to read. Of the 110 starter definitions between 0.5 and 0.95, read one by one,
  every one at 0.7 or more was in another language, and English read as Italian reached 0.64; none of
  the owner's 1,467 Spanish definitions was doubted
  (`experiments/definition-language/`). An identifier can be wrong, so this demotes softly, like a
  dictionary. The prompt now says it too: reworded, it took 3.5 Flash-Lite from 60% of words with a
  definition in the wrong language to 2%, and saying what setup its Spanish example is written for
  took the rest to none, whether the vocabulary defines in English, in the word's own language, in
  Russian or in Spanish.
- **What the starter corpus showed** (`experiments/compose-audit/`, 10,177 articles in twenty
  languages). 3.5 Flash-Lite wrote Greek with Latin letters inside the words in a fifth of its Greek
  articles (3.1: none), and Thai, Hindi and Dutch the same less often; Thai got an English sentence as
  an example and Hindi examples in Urdu's script. Readings came in half a dozen romanisations, some
  with tone marks the language does not have; 384 transcriptions included the article; 470 genders
  sat on English nouns, adjectives or verbs. Beyond the mixes the table excepts, a word in two
  scripts is never right, so that check needs no threshold. IPA is excepted only for the three letters
  it takes from Greek, so `/σπίti/` is still passed over. The language facts are read, never listed by hand: scripts from CLDR's likeliest
  script, genders from CLDR's grammatical features, and a language CLDR does not list keeps its gender.
- **A dictionary is asked, softly.** Compose reads every installed `fields` dictionary of the word's
  language once before the walk (`services/dictionaries/lookup.articles_for`), under the headword, the
  headword without its first word (`el asco`, `se va`), the lemma, and then the headword and the lemma
  without Arabic vowel marks: compose writes `حَقِيبَة` and Wiktionary files `حقيبة`. That finds 487 of the
  507 Arabic starter words instead of 59, and doubts the gender of three of them. Such a spelling may be several words,
  so a transcription is not compared with what it finds. The unvowelled headword is not tried without its
  first word, because Arabic joins its article to the noun: what is dropped would be a noun of the
  phrase (`مِحْفَظَة نُقُود`, a wallet, judged by the gender of money). Keys are case-folded, so a word held only in
  another case (`de baan`, the hamlet De Baan) is kept back until no other key is held as it is written;
  an article joined by an apostrophe (`l'abeille`) is a word of its own when a transcription is compared; and
  a dictionary's gender is read as the language has it, so a Dutch de-word listed masculine is `common`. The comparisons are
  `services/capture/dictionary_check.py`, and the classes that demote were chosen on their measured
  false alarms on stored words (`experiments/dictionary-checks/`): about 1.7% for readings, 0% (Spanish)
  and 1.5% (English) for transcriptions, 0% for genders. A dictionary can be wrong about a right answer,
  so a disagreement raises `Demoted` rather than refusing: the next pair is asked, and if every pair is
  passed over and at least one was only demoted, the first of those in chain order is kept and the
  capture goes ahead. Its sentence names the dictionary ("kaikki-es-en reads el asco as /ˈasko/; the
  model wrote /ˈaska/"). With no dictionary installed, nothing is compared. The transcription check was measured on
  the starters for the other languages a dictionary is compiled for (`experiments/starter-wiktionary/`): it flags
  0–5% of words (Turkish 16 of 425), nearly all for notation, and catches few of the real errors, which are
  usually a single vowel or a stress and so far under the threshold. Narrow detail (`ɯ̟`, `e̞`, `k̚`) and
  `a` against `ɑ` are notation and are evened out; nothing else is, since a dictionary's convention differs by
  language. A Chinese transcription is derived from the reading, so
  what is compared there is the reading.
- **Cantonese is judged only where the dictionary can judge** (`experiments/cantonese-readings/`, 104 common
  words, Wiktionary saying who is right). A character by itself has several readings and CC-Canto mostly lists
  one (靚 is said `leng3` and listed as `zing6`): 6 false alarms in 21 and nothing caught, so it is not
  compared. In 83 longer words there was 1 false alarm and 3 real mistakes. The dictionary has mistakes of
  its own in common words (阿姨, 姐姐), and the check cannot see one the model shares. 3.5 Flash-Lite sometimes
  writes a second digit after the tone (`gwo22`); the first was right 10 times of 10, so it is kept and the
  reading counted as fixed.
- **Readings and tones that are missing or wrong** (`experiments/readings-and-tones/`, the Japanese and
  Vietnamese starters). 187 of the Japanese starter's 405 kanji words had no reading in their first drafts, all
  from 3.1 Flash-Lite. A missing reading is never right, so the check has no false alarm to measure. Vietnamese
  spelling states each syllable's tone exactly, so it is the reference for the transcription. In the first drafts,
  58 of 511 transcriptions had a tone other than the spelled one (mostly ˧˥ on every syllable), 153 had a syllable
  with no tone the check can read (46 wrote accents over the vowel) and 106 had no transcription. Of the 505 corrected
  ones it can line up, it doubts none, and the one it calls incomplete is real (`vườn`, `/vɨə̀n/`). The reader knows
  the notations the starters use. A glottal mark opening a syllable (`ʔan`, `ˀbiəŋ`) is a consonant. A creaky
  vowel (`mḛt`) marks nặng. A low fall on a stop-closed syllable is nặng, since only sắc and nặng occur there
  (`họp`, `/hɔp˨˩/`). An earlier reader doubted 4 right corrected words for want of those rules. A tone that differs
  is a doubt and a missing one is incomplete, so when every model fails, an answer with tones is kept before one
  without. **Thai is not checked**: its spelling does not state the tone by itself, and in one notation a mid-tone
  syllable is right with no mark (เจอ, งาน, ครู), so there is nothing exact to compare with. The prompt asks both
  languages for Chao tone letters on every syllable, the mid tone included, because models mixed them with
  accents over the vowel.
- **The same dictionaries are shown to the model, as evidence.** The user message ends with one line per
  entry found (part of speech, the first definition cut to 60 characters, every transcription), under
  "Transcriptions a dictionary lists for this spelling", and the prompt's `ipa` rule says they come from a
  community dictionary and may be a mistake, a fragment, another word or form, another variety or narrower
  than a learner needs, so the model decides from what it knows and uses a listed one only where it fits
  (`services/capture/evidence.py`; no entry, no block; none for Chinese, whose `ipa` is derived and whose entries mix varieties; none with "Check what models write" off). Compose
  wrote `ipa` from memory, and a dictionary is an independent source but not a better one everywhere: of the
  starter disagreements read blind Wiktionary alone was right 64 times and the draft 22, half of those 22
  Wiktionary's own mistakes and the rest the wrong homograph, form or variety, which is choosing a record
  and a program does that badly. Shown a value a model mostly copies it, so the wording was measured
  (`experiments/dictionary-evidence/`, arm 3): on four models it brought 35, 37, 60 and 74 of 95 confirmed
  errors to 84, 84, 90 and 91 right, or accepted by both blind readers, and a lone deliberately broken candidate was copied for 11, 7, 1
  and 1 of 37 words, against 20, 18, 32 and 23 when the block says the entries are fact. It still copies a wrong value where only wrong ones are listed
  (10 to 16 of 18 words, in id, tr, hi, ko and ar above all), so the transcription of such a word is
  Wiktionary's mistake kept. **The transcription check is therefore no longer independent of the model**:
  both have read the same entries. On the experiment's saved answers it flagged 31 of 194 wrong transcriptions
  before the block and 2 of 94 after it, with 6 false alarms in 926 right ones: it is kept as a cheap guard
  against a model that ignores the block, not as what finds errors. Do not tighten it on the
  strength of agreement, and do not change the block's wording or order without measuring again.
- **"Check what models write"**, in Settings ▸ Providers beside the Text order, turns compose's checks
  off for one owner (`model_selection.check_answers`, on by default). Models improve fast, and a check
  that helps today may only cost a call tomorrow, or misfire for one language or one broken dictionary.
  Off, only the refusals stay, because no draft can be built without them; the script checks, the
  coercions and drops, and the dictionary checks are skipped, and no dictionary is read: the request then
  shows the model no transcriptions either (the previous item). Deriving a Chinese `ipa` from the reading
  is not a check and stays.
- **The checks judge a model's answer, not a record.** That is why they are not in
  `domain/validation.py` or `web/src/domain.ts`, and why a hand-typed article is never refused by them.
- **Observable both ways.** A demotion is the pair's `unusable` line in the call log, with its sentence
  ("the glosses are in Latin script, and the vocabulary glosses into Russian first"), so it shows in
  `admin log --failed`. A correction is counted on a `compose outcome pair=… fixed=… dropped=…` line,
  an answer kept in doubt on `compose outcome kept=dictionary pair=… detail=…`, and an answer nobody
  checked on `compose outcome pair=… checks=off`. `admin calls` totals all of them per model. None of
  it reaches the owner's message.

### Grounding on a reference

A capture may carry a **reference** — a dictionary entry the owner chose to promote — with one of two
treatments: *stay close to the reference*, carrying over its senses and no others, or *fill in the
gaps*, keeping what it says right and condensing it. Grounding demotes the model from knowledge source
to selector and formatter, where hallucinating a meaning is much less likely, and it recovers the
senses a model silently drops: asked cold, a model gives the two obvious meanings of `picar` and not
the other five. A reference is grounding and nothing else: it never becomes an attestation, because a
dictionary's examples are not places the owner met the word. Measured on 60 words, grounding does
not make better articles: *close to the reference* makes more serious mistakes on both models tried, and *fill
in the gaps* makes more on Flash-Lite and about as many on 3.8 Flash
([`article-benchmark/`](../../experiments/article-benchmark/README.md), "Does the dictionary's entry help?"). Whether
it stays is decided in [`../plans/quality/6-dictionary-reference.md`](../plans/quality/6-dictionary-reference.md).

## A proposal, reviewed as the article it will become

`/capture` writes nothing. It returns an `ArticleDraft`, and **review is reading the rendered
article**, not its serialisation: the Add view is Text / Photo / Article / YAML and processing lands on
Article, rendered by the same component a stored word is read in. YAML sits behind it as the edit
surface and stays the document of record there; the Article tab is derived from the editor text, so
the preview and the editor cannot drift apart. The owner can also ask about the proposal before saving
it — the article conversation works on an unsaved draft, and one sentence changes one thing rather
than regenerating everything ([`article-chat.md`](article-chat.md) §8.4).

Saving is `saveArticle(parseArticle(text))`, one round trip to `POST /articles` — exactly what saving a
hand-typed document does, so a generated entry and a typed one are indistinguishable downstream. The
save queues the word's enrichment ([`../architecture/jobs.md`](../architecture/jobs.md)), and the word
opens in page view while its clips, pictures and recordings arrive.

## A word already held is added to, never duplicated

The same word arrives again and again — that is what reading a lot looks like — and the second
encounter is often *better*: a sharper sentence, a sense not met before. So a capture of a held word
stops at the duplicate and offers to **fold it in**: it opens the stored article and asks the article
conversation to add the new sentence, with no extra model call, since resolve has already separated
the learner's own sentences from anything else. `aside` is what keeps a *rejected* word from
arriving forever, and this is what keeps an *accepted* one from arriving twice.

## The Inbox

```
captured → processing → review → active         (you added it: you read it before saving)
captured → processing → inbox  → active         (it arrived unattended: a file, a headless transport)
                          │
                          └── aside
```

**Processing is immediate even when approval is deferred**: the senses, glosses and examples are fully
determined by the word and its sentence, so by the time the owner looks, the article is built and
waiting. An entry saved from Add is an ordinary word; the Inbox holds only what arrived without anyone
reading it. It has a door — **File it** on an article and **File all** on the tab, both an ordinary
write of `status: active` — because a few hundred words can land there at once. Review is of the whole
entry, so there is no approval flag on individual records.

**Headless capture is a job.** `POST /captures` takes one submission and answers with a `capture` job,
because the caller cannot know how many words a text holds; the job walks it entry by entry, stops at
words already held, saves the rest to the Inbox through the same save, and queues each one's
enrichment. The notes-file script submits a chunk at a time and follows the job, holding no prompt, no
pacing and no retries of its own; it only remembers how far the server got, checkpointed outside the
notes, and leaves the file alone unless told to consume it.
