# Loops · how Acervo uses LexiBeat

**Built.** [`lexibeat`](https://github.com/anton-dergunov/lexibeat) is the owner's loop generator, a
separate project that Acervo runs as one pinned service. This is how the two meet.

A word's article can say what a word means, show a picture of it, play a native speaker using it, and
read every field aloud. What none of that does is get a word *stuck in your head*. A loop does: in
its plainest format, the word and one translation, each spoken three times on a bar grid over a
procedurally synthesised bed, with a silence in the middle to recall the answer in; in a richer one, a
presenter between the words with an example, a remark, a quick quiz, or a short story told a line at
a time. Twelve words from whatever you are looking at — or the ones you marked — become a
four-minute track you can put on in the kitchen. It plays with the screen locked, shows every line as
it arrives, and is made by a server job you can walk away from.

LexiBeat keeps everything that makes a loop sound like anything — the formats, the number of takes,
how each take differs, the bed, the ducking, what a writer is asked for. Acervo lends it words, one
direction per word, a voice, and a writing model. It is the **second** companion service, after the spoken-usage corpus
([`spoken-clips.md`](spoken-clips.md)); where it departs from that template it says why.

---

## §1 · What the other repository gives

LexiBeat's own `README.md`, `design.md`, `music-generation.md` and `service.md` are the
detail; in short:

- **A procedural music engine, not a model.** Four stems — `pad`, `bass`, `drums`, `lead` —
  synthesised with numpy and `scipy.signal` from sampled instruments, against a known beat grid. No
  GPU, no network, no model call, and byte-identical from a seed. **This is why a loop can be built on
  the NAS at all.**
- **A deterministic bed description.** A family plus a seed replays exactly, down to each sample's
  digest, and `bedFingerprint` proves it did.
- **Programme formats.** A format — `classic`, `alternating`, `echo`, `review`, `radio-lesson`,
  `story` — is a recipe of sections and steps with a few switches (its `docs/programme-format.md`).
  `classic` is word, gap, answer, twice more, then a rest. Every line starts on a downbeat; a written
  line takes the bars it needs.
- **A writer seam.** A format that speaks written lines — examples, remarks, a story, an intro — asks
  an injected writer once per render, and parses the reply itself. The host owns the model call.
- **Three takes per line, each delivered differently** — and **how** depends on what the voice can
  do, which §2.6 is about.
- **A mix that ducks** each stem from the speech envelope, speech at −16 LUFS and music at −26.
- **Two views of what was said**: `items`, one row per word with where its block starts and ends and
  when each side is first heard, and `cues`, every line in the order heard, each with its `group` — the
  lines a player shows together — its role, language, text and span. That is the player's data.
- **A sample bundle of about 3.1 GB**, content-addressed with a SHA-256 per asset, fetched once onto
  the server (§2.15).
- **One injection seam that matters**: the speech backend is supplied per render by the host, which
  is how Acervo lends a voice (§2.3).

---

## §2 · The decisions

### 1 · Two repositories, one version pin

The template is [`spoken-clips.md`](spoken-clips.md) §2.1: `deploy/acervo/lexibeat/pin.json` names one version, one tag
and a digest per artifact, and `scripts/fetch_lexibeat.sh` turns that into gitignored
`vendor/lexibeat/`. Digests come from the release's own `SHA256SUMS`. A locally built wheel that
matches is left alone, which is what makes "try it before tagging" work; anything the pin does not
name is pruned, because the image installs `vendor/lexibeat/*.whl` and two wheels of one package fail
the build.

There is no npm half. LexiBeat ships no player component; the loop player is Acervo's.

### 2 · A service beside Acervo, holding no provider key

A compose service with no published port, reached at `http://lexibeat:8000/api/v1`, in an image that
is **Acervo's** — the package does not self-daemonize, so process, volumes and URL are the host's.

Unlike the retrieval image it carries no `acervo.models` and **no provider credential at all**,
because of §2.3. It is therefore the one companion service absent from `test_deployment.py`'s "every
service that calls a model is given the same credentials" tuple, and a test asserts that absence
deliberately so a later reader cannot mistake it for an oversight.

Its healthcheck asserts **liveness**, and not that the sample bundle is present: a fresh deployment
has no bundle and still serves. Readiness gating would fail the install of a working service, which
is the lesson the corpus service taught first.

**It serves without the bundle; it cannot render without it.** The first version assumed a
pack-less render falls back to the synthesised `electronic` palette, so the interface would warn
rather than refuse. It does not: fifteen of the sixteen bed
families name instruments loaded from the catalogue, so the render dies partway through on a missing
sample and how far it gets depends on which voices the seed happens to draw. `POST /loops` therefore
refuses with `loops_no_samples` before writing a row. The healthcheck is unchanged and still
deliberately does not gate on it — *installing* a server without its samples is fine, and the
refusal belongs on the one route that needs them.

### 3 · LexiBeat synthesises; Acervo lends it a voice

**The service receives words, not audio.** `{items: [{source, target, emotion}], format, switches,
script, family, seed}`. It decides how many takes, how each differs, where the downbeats fall, what a
writer is asked for, how the bed resolves and how the mix ducks.

An earlier draft had Acervo record the lines and post the audio. It was wrong three ways, and the
reasons are worth keeping:

- **It split the arrangement across two repositories.** Changing three repetitions to four would have
  meant changing both, which is the opposite of letting that project be iterated on alone.
- **It contradicted that project's own interface**, which takes a word and decides delivery itself. A
  second, audio-shaped entry point would have been a second way in, permanently.
- **It missed that the three takes are three recordings.** Acervo holds at most one clip per spoken
  field by construction, so "the word's audio" is exactly the thing it cannot supply.

**So the seam is a provider, injected.** And this is where it differs from the translation seam, which
is handed `acervo.models` in-process: everything a speech call needs here is database state a
companion container cannot read. `services/pronunciations.py:_speak()` already resolves the owner's
chain through `chain_for`, the owner's per-model voice through `preferences.voice`, the hedge, and the
`no_voice_for_language` refusal that names what to fix. Copying the provider package across would
mean passing the chain *and* the voice map in the request and reimplementing the voice lookup and
that refusal on the far side — duplication, and a third copy of every credential on the NAS.

So the injected `Backend` is implemented in `src/acervo/loops/generator.py` as a call **home**, to
the route in §2.4. One rate limiter, one cooldown, one call log, one place the owner chooses. LexiBeat
sees only a Protocol, so if the balance ever changes, moving to in-process LiteLLM edits that file
and nothing else. It imports nothing of Acervo's, because the container is given that one file and no
`acervo` package; Acervo Desktop's server imports it (§2.21), and nothing else does.

**A take refused for a reason that passes is asked for again, here.** When the directed voices are
out of allowance, busy or unreachable, the take route answers that refusal (§2.4) and the adapter
waits and asks again: 30 seconds, doubling to five minutes, back to 30 once a take goes through,
and after 25 minutes of waiting for one take the render fails with the route's sentence, which names
the voices that refused. **The wait is shared by both takes in flight**, so a refusal on one holds
the other rather than letting it be refused a moment later — that is all the pacing a render gets,
and the allowance is the provider's to know. It is the one retry outside the job runner, and it is
here on purpose: the render runs on this side, so waiting holds no job and no runner thread,
while a render failed and started again would re-mix the track and, for a new loop, write its lines
anew. LexiBeat does not hand the backend its cancel signal, so a render cancelled mid-wait may ask
for one more take before it stops.

**The protocol** it satisfies:

```python
class Backend(Protocol):
    name: str
    sample_rate: int
    capabilities: BackendCapabilities   # emotion, rate, voice, languages
    load_seconds: float
    model_id: str

    def synth(self, request: SpeechRequest) -> SynthesisResult: ...
```

`SpeechRequest` carries `text`, a `Language(code, name)`, a `Delivery(take, direction, prosody,
pace, quotes)`, `target_seconds`, `seed` and a `role` — `native` for a line in the language being
learned, `guide` for one in the listener's own. Four things about it are load-bearing here.

**Dispatch reads `capabilities`, never a name.** `Speaker` used to look its post-processing flags up
by the backend's name string, so an injected backend raised `KeyError` before it spoke a word. Acervo's backend declares
`BackendCapabilities("instruction", "instruction", "preset", languages=())`, and the empty tuple
means "any language" — the owner's chain decides what it can speak, not a table in the other
repository. A directed voice also declares `in_flight=2`, so LexiBeat asks for the next take while
the server checks this one (§2.4); a plain voice declares one, because nothing it records is checked
and its repetitions share one cached take that two concurrent calls would both pay for.

**`take` is on the request**, which is what makes §2.5's cache key implementable at all: the index
would otherwise have to be re-derived from the prosody, and two takes can carry identical prosody at
low strength.

**`role` goes home with every take**, and the take route reads it: a guide line — a translation, a
remark, an announcement — is said by the owner's guide voice where one is chosen (§2.4). The backend
declares `mixes_languages` exactly when the owner's loop order takes a direction, because only then
does a line's director note reach the voice. That matters for a guide line that quotes the language
being learned — "Anhelar is poetic; for everyday wanting, say *tener ganas de*": LexiBeat names the
quoted spans in the note ("Say “Anhelar” and “tener ganas de” in Spanish, with a native Spanish
pronunciation, and everything else in English"), which is what made an English voice say them right,
and a format that needs it requires `multilingual_voice`. The sentence travels inside `direction`, so
the take route needed no field for it.

**`backend_factory` is the seam**, not a module-level object: `create_service(backend_factory=…)`
takes a callable given a `RenderContext(operation_id, request, credentials)` and returns a `Backend`.
`credentials` is the render-scoped token of §2.3, handed to that callable and to nothing else — it
appears in no operation body, no result and no log line, and `lexibeat.voice.register_secret` adds it
to that package's own provider-text redactor.

**No credential sits in that container.** `POST /loops` carries a short-lived token signed with
`ACERVO_JWT_SECRET`, scoped to one render and audienced to the take route; the adapter builds the
backend for that request around it, which works because `render_lesson_speech` takes its backend per
render. Nothing is stored, nothing outlives the render, and there is no login flow — narrower than
`acervo-worker`'s owner password, which is a one-shot container rather than a service.

**The token also says which variety the lines are heard in.** It names its loop, and the take route
reads the loop's vocabulary from it, so a loop of Castilian words is Castilian when the first Spanish
vocabulary is Argentine. The generator names only the language and never learns of varieties. A loop
deleted mid-render, or a session, names no vocabulary and takes the general rule
([`pronunciation.md`](pronunciation.md), "Accent, and which voice reads first").

Minting that token is `src/acervo/tokens.py`, a leaf that knows JWT and a secret and nothing else: a
render is a job, `work/` may not import `api/`, and minting used to live in `api/auth.py`, which now
re-exports it. There is no startup dependency in either direction: render requests arrive *from* the
server, so the server is up whenever a call comes home.

### 4 · `POST /pronunciations/take`, and why it is not `utterance()`

`{text, language, direction | null, take, role}` → the **uncompressed master**, plus
`X-Acervo-Provider`, `X-Acervo-Model`, `X-Acervo-Voice` and `X-Acervo-Direction: sent | dropped`.

- **Not `utterance()`**, which exists for a selection and compresses to Opus because the bytes are
  downloaded before they can be heard. A take is about to be mixed into a track;
  it wants the master, so that the only lossy generation in a loop is the final MP3.
- **Not a plain-or-directed choice made by the caller.** The route reads the owner's *loop* delivery
  setting (§2.7) and reports whether the direction was honoured. **A dropped direction is a useful
  answer, not a failure**: a deployment with no instruction-following voice still gets loops, in a
  plainer reading, and that is met by the contract rather than by a branch on either side.
- **Not one voice for every line.** `role: guide` reads the owner's *guide voice* for that model and
  language (`pronunciation_settings.guide_voices`, chosen in Settings ▸ Loops), merged over the usual
  voices; unset, the usual voice says it. A role that is neither is refused.
- **Not uncached.** §2.5.
- **Not taken on trust.** A new take that was sent a direction is listened to before it is kept, and
  recorded again when it did not say its text, or said more than it (below).
- **Not read plainly for want of a minute.** When every directed voice refuses for a reason that
  passes — `llm_rate_limited`, `llm_unavailable`, `llm_unreachable` — the route answers that refusal
  instead of handing the line to the plain voice, and the generator asks again (§2.3). In the
  starters' first run a third of every loop's lines were in a second speaker because two Gemini voices
  were out of their per-minute allowance; **a loop line is never in the plain voice because of the
  quota**. The `pronounce-take outcome` line says `result=refused code=llm_rate_limited`, and is not a
  failure: the render's is, if the generator gives up. A Gemini voice refusing the words as against Vertex's usage
  guidelines is one of these: it passes when asked again, so it is `llm_unavailable`, not the
  configuration error its 400 would make it ([`models.md`](../architecture/models.md), "Providers and families").

**A take may be recorded up to three times.** Now and then a directed voice says something other than
its text: some of its direction («to provide **more**» for a host "offering more food"), a sentence of
its own («F you!» for *angry*), or a sigh where the word should be. A word clip or a story passage has
"Record again"; a loop line does not. So Whisper base (`src/acervo/hearing/`, CTranslate2 int8, baked
into the image) transcribes each new directed take, and the take is wrong when the transcript

- has a word of the director note (three letters or more, not a stop word, not in the text) or an accent
  word outside the run of it closest to the text (`leaked`);
- has three words or more of anything outside that run, six characters in a script written without
  spaces (`added`, the story passages' rule);
- comes nowhere near the text: even its closest stretch is 60% of the text's letters away (`unheard`).
  Whisper hears a one-character word as any homophone, so in a script written without spaces the take
  must also be silent or say six characters more than its text. A transcript in digits, or in a script
  the text is not in, is not compared.

Nothing else counts as wrong: an exclamation around the word, a laugh after it or a shout is the emotion
asked for. A laugh *instead of* the word does count, since the word is what the line teaches. On the loop
lines judged by ear `unheard` catches 41 wrong takes and also fires on 55 right ones Whisper misheard,
about one line in a hundred, which costs each another take and nothing else
([`experiments/said-otherwise/`](../../experiments/said-otherwise/README.md),
[`experiments/take-verification/`](../../experiments/take-verification/README.md)).

**The retake is asked of the next directed voice in the order**, with the same direction: a model that
reads a direction aloud, or answers it, mostly does so each time it is asked, and another model mostly
does not. **The second and last retake goes back to the first voice with the accent alone** (`accent_only=1`
in the log): a line neither can say with that feeling is better said without it (the measurement is in
the experiment, "Retakes"). Each reads in the
voice it always reads loops in. The first right take is kept; when none is, the closest: one that says a
sentence that is not its text comes last, then the one furthest from it. A second voice out of its
allowance is passed over, and the plain voice is never asked.

A check costs about two seconds on the NAS, and only a take nobody is waiting for can afford it. Nor does
the loop wait for it: LexiBeat keeps two directed takes in flight, so the server checks take N while the
provider records take N+1 (2–3.6 s a call), and a render with the check takes about as long as one
without. The call log shows it: each take's `check_s=` falls inside the next take's provider attempt.

The take's `pronounce-take outcome` line says what happened: what was heard in the first take (`heard=`)
and what was wrong with it (`leaked=`, `added=`, `unheard=`), with `retook=` counting the retakes;
`result=kept-wrong` with a `message=`, and the same facts of the take that was kept (`kept_heard=` and
so on), when none was right, with `retake=refused:<code>` when a retake could not be recorded; and
`result=unchecked` with `check="<sentence>"` when the check could not run. Those two results are
warnings, so `admin log --failed` shows them. **The check is never why a loop fails**: each of them
keeps a take and answers it.

**The field is called `direction` on the wire**, not `emotion`. `emotion` is the *record's* field
name — what §2.8 writes onto a lexeme, and what an example already carries — and it stays that.
LexiBeat has no notion of an emotion: it receives a short English phrase saying how a line should be
said, appends the take's prosody words to it, and puts the result in the director note. Naming it
for what it is on the far side keeps the two vocabularies from being confused for one, and the
mapping is one line in `src/acervo/loops/`.

**What the generator sends as a direction is its whole director note** for that repetition, pace and
pitch included, and the take route frames it with `prompts/acervo_pronounce_take.md` rather than the
example template. It has to be a prompt of its own: the example template inserts a bare adjective
after "sounding" and then tells the voice to keep a natural pace, which cancels the one clause that
makes a word's three takes differ. **Nothing in that prompt may say how many repetitions there are**:
how often a line is said, and how each saying differs, is the generator's.

**The chosen delivery travels with the render** as `speech.delivery`, because the generator declares
what its injected voice can do when it builds it and cannot find that out on its own. That is what
makes the clear voice worth what it says: one recording a line,
rather than three identical calls — and what makes a dropped direction reachable at all. The route
reports `X-Acervo-Direction: sent`, `dropped` or `none`.

### 5 · The take cache, and why `take` is in the key

Behind the route sits a content-addressed store of **FLAC masters**, keyed by a digest of
`(text, language, direction, take, provider, model, voice)` — so a guide voice's take and the usual
voice's are two recordings, never one. The digest *is* the filename, so there is
no table and no schema. FLAC because it is lossless and about half of WAV: this is the one place in
Acervo where FLAC is the right answer, and the delivery format is not it.

**The cache holds the checked take.** Of a line recorded more than once only the take kept is stored,
under the pair that recorded it and the direction the line asked for, and the look-up below tries every pair, so it is found whichever that
was. A take read back from the cache is not listened to again: it was when it was recorded.

It pays for itself twice. A word that appears in two loops is recorded once. And a render that dies
half way — a rate limit, a restart, a deploy — resumes against the takes that already exist, which is
what makes §2.10's retry cheap rather than a second bill.

**`take` is in the key deliberately, and this is the subtle part.** `delivery_instruction` quantises a
continuous `Prosody` into a grid of adjectives, so two takes of the same word can produce
*byte-identical* instructions — at a low prosody strength the takes converge by design. Without the take
index the cache would hand back one recording for both, and the repetition would sound **more**
mechanical, not less. A provider that ignores seeds hides this without a cache, since two identical
prompts happen to give two different readings; a cache turns that accident into a guarantee in the wrong
direction.

**The order of the look-up is the order of the reading.** For the directed order: the takes the
directed voices recorded, then the directed voices themselves, and only when none of them can read —
none in the order, or none giving a usable answer — the takes the clear order recorded, then the
clear order. A directed voice that is only out of allowance, busy or unreachable is waited for
(§2.4), never stood in for. A take recorded without its direction is a stand-in for a day the directed voice was away, and
looking for it before asking that voice would make it permanent: every later loop using the same
words would get the flat reading, with the directed voice back and never asked.

**A stored pronunciation is deliberately not read through.** It is tempting: a plain headword take has
the same text, language, model and voice as the clip the article already holds. But that clip is Opus
at about 51 kbps, compressed for a phone, and mixing it would put a second lossy
generation in front of the master. It would save one call per word in the plain case and none in the
directed case. `experiments/pronunciation-encoding/` exists to have settled exactly this trade, and
this is it being settled.

**The style samples are a second cache of the same kind** (`loops/samples.py`), beside the database
under `samples/` and off the media volume, which is for the owner's data. One short render of each
family at a fixed seed, **looked up** by a key over the family, seed, length, palette, engine version
and bundle version — so a new engine or bundle misses and renders afresh, with nothing to invalidate —
and **served** under `<key>/<family>-<digest of the bytes>.mp3`, which is the rule every client media
cache lives by. Nothing references a sample and nothing replicates one; `GET /loops/schema` names
each family's sample, or null while there is none. It is emptied by hand, `admin samples clear`, as
the takes are.

### 6 · Three takes, and what actually makes them differ

This deserves its own section because the mechanism is not uniform, and the integration sits on top
of the part that is weakest.

| The voice | How the three takes differ |
|---|---|
| Instruction-following (Gemini, Vertex, OpenAI) | **Only through words.** `delivery_instruction` turns speed and pitch into adjectives inside the prompt; `exaggeration_bias` and `gain_db` are discarded. |
| One that takes no direction (WaveNet, Cloudflare) | **They do not**, but for being a little louder or softer: it is one recording, repeated. |
| Chatterbox | **Model-side**, by `exaggeration` alone; it has no speed or pitch control. |

Acervo's loops land in the first row, and three things follow.

**One:** a directed take is a separate model call per repetition — three per line, so roughly 72 for a
twelve-word loop. A plain take is one call per line: roughly 24. That is what the
setting in §2.7 actually buys, and the document says so rather than leaving it to be discovered.

**A recording is never stretched or shifted in pitch**, by LexiBeat or here. It was, to vary a plain
voice and to fit a long line into its bar, and it sounded metallic. A line longer than its bar is given
another bar, so nothing is hurried, cut off or spoken over.

**Two:** the quantisation had dead zones, and `emphatic` fell in one — at full strength, takes 0 and
2 of an emphatic word resolved to speed 1.030/+0.30 st and 1.051/+0.70 st and *both* said "slightly
briskly, with a slightly brighter, higher pitch". **Each axis was widened from three bands to
five**, and a test asserts the three takes of a line are pairwise distinct. Note that the emotion
table that pushed both takes past one threshold is itself gone: a direction is free text now, so the
multiplier that caused the collision no longer exists either. §2.5's key remains the belt, because at
a *low* prosody strength the takes converge by design — that is what "vary less" means.

**Three:** `gain_db` had never done anything, in any backend: it was applied and then divided
straight back out by the peak-normalise eleven lines later, so the −0.8/+0.6 dB column of
`Prosody.TABLE` was decoration. **It was reordered** — normalise to the reference peak, then apply
the gain, then hold the result under the ceiling — and a test asserts two takes differing only in
`gain_db` have measurably different peaks.

### 7 · Two orders named for what they are; three uses pick one

Labelling the voice chains by use — *words and definitions*, *example sentences* — with a switch deciding
only whether a direction is *sent* would mean switching emotion off still spends the expensive voice on
every sentence, and each new use would want a chain of its own.

So there are two orders named for their capability — *a clear, even voice* and *a voice that takes a
direction* — and each use picks one: words and examples in Settings ▸ Pronunciation, loops in Settings ▸
Loops, stories in Settings ▸ Stories. **Choosing the directed order is asking for emotion**, which is why
the old `expressive` switch was deleted rather than left beside the new control: one mechanism
where there were two, and the cheap voice finally reachable for examples as well as loops.

No third chain. Any voice may read the clear order and any voice that takes a direction the other, which
is why a provider has one `audio` kind and there are two orders over it. A voice that cannot
take a direction never reads the directed order: it would record every line as though none had been
asked for ([`pronunciation.md`](pronunciation.md)).

### 8 · `primaryGloss` and `emotion`, written by the compose prompt

`shortGloss` is right for the list and wrong for a loop: *casa* → `house, home` cannot be spoken on a
beat. What a loop needs is one term, the most common reading, roughly as long as the source — and a
direction for how the word is said.

```yaml
headword: asco
shortGloss: disgust, revulsion       # unchanged, the list line
primaryGloss: disgust                # the one term spoken
emotion: repulsed, recoiling slightly
```

**Named for what they are, not for what consumes them.** A future flashcard, quiz or second kind of
lesson can use both without either name lying. And `emotion` is the same field an example carries, at
a different level: same meaning, same short-English-direction format, same rules in the prompt, read
by the same `acervo_pronounce_style.md` machinery.

**On the lexeme, not the sense**, because a loop drills a word and must choose exactly one meaning.
Asking per sense produces three answers where one is wanted, and moves the choice away from the writer
that has just read every sense.

**The sense travels beside it, to the writer only.** A gloss alone does not pin a word with two
meanings: told `다리 — leg`, a writer still wrote about a bridge in a town loop. So each render sends
LexiBeat the definition of the sense taught, as the item's `sense`, which its writer reads in brackets
beside the gloss and nobody hears. It is the sense whose glosses in `glossLangs[0]` hold the
`primaryGloss`, else the word's first (`services/loops._sense_of`). It is derived on every render and
never stored, so editing a sense changes the next loop written and nothing else; a change of music
sends the saved lines back and calls no writer.

**`primaryGloss` follows `glossLangs[0]`**, exactly as `shortGloss` and a sense `domain` do, and there
is deliberately no setting for it. A vocabulary's gloss languages are already ordered most preferred
first, so reordering them *is* the control. A setting over a single stored string could only end up
naming a language the stored text is not in.

**The wording that decides them is measured.** `emotion` is written for most words rather than kept for
the vivid ones: the compose prompt asks the writer to picture the single most ordinary situation the word
comes up in, and treats a description of flatness — "neutral", "matter-of-fact" — as `null` rather than a
sentence; `primaryGloss` is long enough for a multi-word headword (`encender la computadora` is not
`turn`). That wording measured 88.6–100% `emotion` coverage on ordinary words with 0% false positives on
null controls, holdout included, and was confirmed on the real vocabulary
([`experiments/primary-gloss-emotion-tuning/`](../../experiments/primary-gloss-emotion-tuning/README.md)).

**And this is measured before it is trusted.** The risk is not that the fields are wrong but that a
larger prompt thins the *rest* of the article — fewer senses, shorter notes, a `primaryGloss` that is
just `shortGloss` again. `experiments/compose-lesson-line/` runs the amended prompt against the model
set and a fixed word list and compares everything except the new fields against what the current
prompt produces. If it degrades, the answer is **not** to carve two fields into their own call — that
is too small a piece to justify a second prompt. It is to split `acervo_compose.md` into comparable
parts, considered whole, as its own task. The write-up records which way it went.

**Measured on 18 September 2026, and it does not degrade:**
[`experiments/compose-lesson-line/`](../../experiments/compose-lesson-line/README.md).
315 calls over 20 words, four languages, three (provider, model) pairs and three repeats.
**All ten substance metrics move less than their own run-to-run variance** — senses +0.04 against a
noise floor of 0.13, note characters −15.7 against 58.4 — gloss completeness is 100% in both arms,
and the only unparseable reply in the run came from the *shorter* prompt. `primaryGloss` was a single
term in all 158 usable replies and never once copied a multi-meaning `shortGloss`.

The subjective half could not resolve anything at this size: agreement with a Pro-model judge over
all 155 pairs was κ = −0.097, at chance, and the experiment's README explains why its same-prompt
controls are weak evidence either way. Pairwise "which is better" is the wrong instrument for
differences this small, and the next prompt experiment should not repeat it.

So **the fields ship as worded and `acervo_compose.md` is not split.** Two bars were missed and
neither bears on it: note characters at 89.4% on a metric whose difference is a quarter of its noise,
and the gloss-language rule, failed only by `llama-3.3-70b` and only on a rule that predates these
fields. Article quality itself is untouched by this run and is measured on its own
([`../research/article-quality.md`](../research/article-quality.md)): both arms wrote `/ˈaska/` for `el asco`, which is simply
wrong, and a comparison of two arms is blind to a defect they share.

### 9 · A loop is three collections, and its state is derived

`loops` — `vocabularyId`, `language` (the vocabulary's), `format`, `switches`, `fallbackFrom`, `styleId`, `seed`, `engineVersion`,
`bedFingerprint`, `audioRef`, `audioMime`, `durationSeconds`, `position`, `starred`, `archived`.
`loopItems` — `loopId`,
`lexemeId`, `position`, `sourceText`, `targetText`, `emotion`, `startSeconds`,
`sourceRevealSeconds`, `targetRevealSeconds`, `endSeconds`. `loopCues` — `loopId`, `position`,
`group`, `kind`, `section`, `loopItemId`, `side`, `role`, `language`, `text`, `take`, `startSeconds`,
`endSeconds`.

- **No status column.** An empty `audioRef` is *not rendered yet*; the job says the rest. `ImagePrompt`
  already lives by this — four facts say all of it, and a fifth would be a thing to keep in step.
- **No BedSpec blob.** Style, seed and engine version replay the bed byte-identically, and
  `bedFingerprint` is what proves it did.
- **`format` is the generator's catalogue id and `switches` the listener's choices** — a small map of
  on/off and named values, sent with every render of the loop. Neither is opaque: Acervo checks both
  against the generator's schema when a loop is asked for. `fallbackFrom` names the format asked for
  when the render lacked something it requires and made its fallback; `format` then says what the
  track is.
- **The text is denormalised on purpose**, in items and lines alike. They record what was *said*, so
  editing the word afterwards must not make the player caption a recording that no longer matches.
  Identical reasoning to `pronunciations.text`.
- **Every line is stored, as the render reported it.** A radio lesson says an intro, examples,
  remarks and a quiz that no per-word shape could describe, so the render's cue list becomes
  `loopCues` row for row, with its `item` index mapped to the `loopItemId` it names and its `group`
  kept as the generator numbered it. The lines are written by the render and only by it: new music
  tombstones a loop's lines and writes the new ones. A word's reveal on `loopItems` is null for a side
  its block never says.
- **What the writer wrote is kept, and not replicated.** `loop_scripts` — one row per loop, the
  generator's own shape, read by nothing but the next render — is server-only, exempt from the
  replicated rules like `jobs`. It exists so new music says the same lines (§2.18). It leaves the
  server one way: an export reads it (`GET /loops/{id}/script`) into the loop's file, and an import
  keeps it again, so an imported radio lesson keeps its lines too
  ([`export.md`](export.md), "What a bundle holds"). `PUT /loops/{id}/script` replaces it with one
  corrected by hand, refused while a render is open (the render would replace it), and new music in
  the loop's own style and seed then says the corrected lines over the same music. Acervo does not
  judge the script: LexiBeat does, when it reads it, and refuses one it cannot use with a sentence
  naming the place (`The script sent with this render cannot be used: words[2].example: 'translation'
  is empty`), never writing new lines instead; that sentence fails the render job. It checks shape
  only, not that a line holds its word. No interface sends it yet: the starters' corrections do
  ([`starter-vocabularies.md`](starter-vocabularies.md)).
- **No title.** `selectors.ts` derives one from the source words that fit, as `effectiveShortGloss`
  derives a gloss.
- **`position` orders them within their vocabulary**, sparse and renumbered on reorder, with no
  uniqueness constraint — that is the data rule, and ordering is respected rather than enforced. A
  loop is of one vocabulary, whose words it speaks and whose list it is in.

`pronunciations` gains nothing: no new target kinds, no new derived ids. Reordering and deleting are
ordinary graph writes, so online-only and loud when they fail, like every other write.


### 10 · A render is an operation, followed like `corpus.update`

Seventy-odd model calls plus a bed and a mix is minutes, not seconds. So `POST /loops` answers an
operation id, and the job polls it, marking the step `waiting` and raising `Requeue` exactly as
`work/corpus.py` does. That buys progress the owner can watch, cancellation between polls, and no
multi-minute blocking call inside the runner.

The CPU work happens in the companion container, which is what keeps the runner's rule
([`jobs.md`](../architecture/jobs.md)) — *"anything heavy is out of scope for the runner"* — true rather
than merely restated. The job holds the **`audio` lane**, because that is the allowance a render
spends: every line is a call home to the take route. Nothing is held in memory between its two
steps — `loop.render` writes the operation id down and `loop.store` reads it back — so a retried step
re-enters with everything it needs. `loops_busy` and `loops_unreachable` are transient and rest like
the model codes; `loops_failed` is not, a finished-and-refused render being a fact about that
request.

A rate limit on a take does not fail the render: the generator waits and asks again (§2.3), so a
render can run long while still moving. The job therefore stops following a render only after half an
hour **without its progress moving**, not half an hour in all (`loops_timeout`). A render that does
fail — the generator gave up on a take, a restart, a deploy — is begun again by Try again, and the
take cache is why that is cheap.

**The service's routes**, all written out because the allow-list rule of
[`spoken-clips.md`](spoken-clips.md) §2.9 applies to them as it does to the corpus:

| Route | Answers |
|---|---|
| `GET /api/v1/health` | `{status, api_version, engine_version, production_bundle}` — liveness only |
| `GET /api/v1/schema` | formats, profiles, families, energy, rhythm, palette, limits, audio |
| `POST /api/v1/loops` | `202` with an operation |
| `POST /api/v1/music` | `202` with an operation: a bed alone, `{family, seed, seconds, palette}` |
| `GET /api/v1/operations/{id}` | the operation, with `result` once it completes |
| `DELETE /api/v1/operations/{id}` | cancels between utterances |
| `GET /api/v1/loops/{id}/audio` | the finished track, `audio/mpeg` |
| `GET /api/v1/music/{id}/audio` | the music alone, `audio/mpeg` |

The operation is `{operation_id, status, successful, error, progress: {fraction, message},
created_at, updated_at, result}`, with `status` one of `queued | running | completed | failed |
cancelled`. That is **deliberately the corpus's vocabulary** — the one
`src/acervo/clips/corpus.py`'s `Operation` already models and `src/acervo/work/corpus.py` already
follows, down to `finished` being "not queued and not running". So `loops/client.py` is a second
instance of a pattern rather than a second pattern, and `work/loop.py` is `work/corpus.py` with a
different noun.

The completed `result` carries `audio_url`, `audio_mime`, `bitrate_kbps`, `duration_seconds`,
`format`, `fallback_from`, `style_id`, `seed`, `engine_version`, `profile_version`,
`bed_fingerprint`, `total_bars`, `bpm`, `items`, `cues` and `script` — which is exactly §2.9's three
collections and the kept script, and nothing else. A cue naming a word the loop does not have is
refused rather than stored. **The resolved
BedSpec is deliberately not in it**, on that service's side as well as this one, so there is nothing
for a host to be tempted into storing.

**Music on its own goes through the same queue.** `POST /api/v1/music` resolves the bed exactly as a
loop does — same family, seed and palette, so the `bed_fingerprint` it answers is the one the loop
carried — and renders it with nothing spoken over it, for `seconds` rounded to whole bars and bounded
by the service's `limits`. Its result is `audio_url`, `style_id`, `seed`, `engine_version`,
`bed_fingerprint`, `bpm`, `duration_seconds` and `bitrate_kbps`. Because it is listened to alone, it
starts at full level rather than fading in, keeps its fade out, and is normalised alone to one level
(−18 LUFS) so styles are compared by ear rather than by how loud each comes out; a bed under a voice
is untouched. It is an operation rather than an answer because the generator has one worker: a request
made while a loop renders waits behind it.

### 11 · MP3, written there and stored untouched

LexiBeat writes the finished track as **MP3 at 128 kbps** and Acervo stores those bytes exactly as
they arrive, into `ACERVO_MEDIA_PATH`, with the row through `merge_graph` — file first, row second, as
`services/pronunciations.py` does, because nobody else holds both.

No re-encoding on the NAS, and no change to `encode.py`, which already states the rule this follows:
*"a provider that already returned MP3 has its bytes stored exactly as they arrived; re-encoding a
lossy stream into another lossy codec adds a second generation of artifacts."* A loop arrives
compressed, so it is stored as it arrived.

MP3 rather than Opus because the content is speech over a generated bed where 128 kbps is inaudible
from the master, and because the phone decodes it in hardware, seeks in it trivially, and will cache
it as a plain file later. Verified rather than assumed: that project's `soundfile` 0.14.0 over
libsndfile 1.2.2 writes MP3 and Ogg Opus with no new dependency and no ffmpeg.

**And the bitrate is measured rather than declared.** libsndfile exposes quality as a 0–1
`compression_level`, not a bitrate, so "128 kbps" is a claim that has to be checked: in
`bitrate_mode="CONSTANT"` the level maps onto LAME's own bitrate ladder, and `0.65` is the rung that
is 128. Measured on a 124.5-second loop, 1,993,664 bytes — **128.1 kbps, constant**. A test in that
repository re-measures it on every run, so the pair cannot drift apart.

**A track an export carried is stored the same way**, byte for byte and under the name a render
gives it (`loops.track_reference`), by the bundle import with no render at all — so a starter's loops
play on a server that has no generator ([`export.md`](export.md), "Import").

### 12 · Words come from what you are looking at

The interface draws N lexeme ids from the scope on screen — this language, this topic, or everything,
never a word set aside — as a pure selector over the replica, and posts the list. The server never re-derives scope, and the
route takes ids rather than a query.

That is what made the next step cheap: **choosing words by hand is the same route with a different
list** — the device's word selection ([`word-selection.md`](word-selection.md)), built with no
server change.

**The draw is shown before it is sent, and words not used yet come first** (`WordPicker.tsx`,
`drawOrder` in `selectors.ts`). The dialog lays the drawn words out as chips, each with its ×: a word
removed is replaced by the next in the order, so the count stays what was asked for, and **Other
words**, a labelled pill after the chips, passes over every word showing. Both are labelled because
unlabelled they go unnoticed: a chip that is quietly a button, or a bare ⟳ at the end of the row, reads
as decoration. It is not "Draw again": in this application drawing is what a picture model does. Every order first
sorts the candidates by how many live loops each is already in, fewest first, so each draw deals from
a deck without putting cards back — every word in scope has its turn before any comes round again,
and then the least used come first. The count is per kind: a word in a story is still new to loops.
Within that the owner chooses the order:

- **Random** — a seeded shuffle. It was never biased: thirty draws of twelve from 932 words cover
  them exactly as often as chance says, so the words that kept coming back were ordinary overlap, which
  is what putting the unused first removes.
- **Hard** — Anki's FSRS difficulty, then its lapses ([`anki.md`](anki.md)), the figure the list's
  "Hardest" sort reads. Use only breaks ties here: going over a hard word again is the point. Until
  Anki has reviewed anything the option says it needs that history.
- **Rare** — how common the headword is in the language, as wordfreq's Zipf figure (code Apache-2.0,
  word lists CC BY-SA 4.0), rarest first. It is a fact about the language, not the record, so it is
  asked for (`GET /words/rarity?language=`, once a session) rather than replicated; a language with
  no list, such as Thai, is refused by name and the dialog says so. Japanese and Korean are cut into
  words by MeCab, and a Korean verb takes its stem's figure where that is higher (`frequency/`). Some lists are short
  and lack everyday words (Korean, Greek, Hindi, Turkish), so a word missing from one has no
  figure and goes last, rather than first as the rarest.
- **Newest** — the most recently added.
- **The selection**, when there is one, sent as chosen.

On a phone the orders are one bar of equal segments, the icon over the name, rather than pills that
wrap onto a second line; the selection's count becomes a badge on its segment.

The order and the count are remembered per kind on this device. Under the count the dialog says how
many words in scope are not in a loop yet, since that is a fact about how many there are to draw
from, and beside it how long the loop will run. That is the median seconds per word of this replica's
ready loops of the same format; for a format never made, the format's bars per word (`barsPerItem`,
which the schema route passes on from LexiBeat) at the median seconds a bar of every ready loop,
since tempo belongs to the music and not to the format; and at 100 BPM when there is no loop at all.

**The style and format catalogues are LexiBeat's**, read from its `schema` route and never copied here
— the rule [`spoken-clips.md`](spoken-clips.md) §2.10 settled for channels. The dialog offers *Surprise me* or a family
the service advertises, and each format with its own label, sentence and switches, so a new family or
a new format appears here with no change at all. `GET /api/v1/schema` is that route: it reports
`formats` (each with its `switches`, what it `requires` and its `fallback`), `families`, `energy`,
`rhythm`, `palette`, the request `limits` and the `audio` format, plus `production_bundle` and whether its
`music` is composed or recorded (§2.21). Acervo's `GET /loops/schema` passes the formats through, says
whether a loop can be made (`ready`) and whether the music is `recorded`, and adds what only it knows:
`voiceAvailable`, whether there is any model to speak with, `writerAvailable`, whether the owner's text
chain can answer, and `mixesLanguages`, whether the loop order takes a direction. So the dialog can say
what is missing before anything is asked for (§2.19).

### 13 · The way in, and no second bar over an article

Loops have their own surface, and the way in — and what is playing, **a loop or a story, whichever was
started last** (`listening.ts`) — is **one component in three skins**, one per device shape
(`MadeBar.tsx`, shared with stories and the map), so what they say cannot disagree:

- **On a phone, a bar at the foot of the window.** Resting, it is split in three — Loops, Stories and
  the Map — where these belong on a device held in one hand. Playing, it is one row: the transport,
  what it is and how far it has got, the next one in the list it was started from, and close. `.app`
  grows that third grid row **only when no article, external entry or Add view is open**; on the Loops
  and Stories lists it is drawn only while something plays.
- **On a tablet or a desktop, a card at the foot of the topic rail**, under Loops and Stories: the
  transport ringed by how far it has got, what is playing in two lines, and Next. The rail is where the
  ways in already are and is on screen at every width a list is, so the top bar — search, Add, sync,
  settings and the language menu — no longer has to make room for a player.
- **A chip in the top bar only where neither is drawn**: a tablet-sized window (721–900 px) whose rail
  an article has hidden. The article's own bar was the other candidate, and is already full.

Each steps aside while the thing playing is open in its own player (`.own-player`), which carries every
control already: the mini-player every music player hides while its own screen is open.

**No second bar over an article.** The article pane is 780 px of column already carrying the view
segments, the delete control, the progress strip and `AskDock`, and a second dock there is prohibited.
It cannot collide by accident: `AskDock` renders only when an article is open and the bar only when one
is not. The bar has no **+**: on each surface the top bar's Add makes what it holds (§2.20), and a bar
whose job is to be a way in should not also be a way to start something.

A loop keeps playing while you read a word — the audio element is not the surface — and so does a story
([`stories.md`](stories.md), "The reader"). **There is no mini-player over an article on a phone**; the
lock screen is there. The phone's now-playing row has a close control: it stops what is playing and
forgets it as the one playing, deleting nothing, and the bar is the way in again. Without it a loop
heard once held the foot of the list for the rest of the session.

The word selection's bar is the one deliberate exception to the no-second-bar rule, and only on a wide
window while the ask dock rests. The topic rail stays wherever there is room for it and goes only on a phone,
because a surface you leave running is one you come back from, and the way back has to be somewhere;
one back arrow, search, ⌘K and Escape all leave it.

**The player is an ordinary music player with its controls at the foot** — of the three layouts drawn
in the prototype, the only one where the thing you reach for never moves. They are the footer of a
column that owns its height, not a sticky element inside a scroller, which still drifts at the ends
of a scroll. **Every line is drawn, as cards**: one per `group` of `loopCues`, so a word and its
translation are one card, an example and its meaning another, a remark or a line of a story a card
of its own, and a line said three times is one row. A quiet divider names the quiz or the review
where the loop enters it; each line carries its language. **Within a card, nothing after its first
line is drawn before it has been said** — a translation not before it is spoken, a quiz's answer not
before it is given, an example's meaning not before it is heard; a fixed-width bar stands in its
place, and each line keeps a fixed least height so nothing moves when it arrives. `loopCards`,
`loopMomentAt` and `loopLineShown` derive all of it from the clock, which is what makes dragging
backwards put an answer away again. **Which line is sounding is marked in colour and nothing else** —
no weight, size, offset or motion — because this is the one surface meant to be left running and
glanced at. Previous and Next step card by card; the seek line keeps one tick per word. A long line
is set smaller on the card being played, fixed per line so it never changes under the eye. **A tap on
a card seeks to it, unless it is on a word in the language being learned**, which is looked up while
the loop plays on ([`look-up.md`](look-up.md)); the sheet's *Play from this line* is the seek.

### 14 · The track plays from memory

The media route is behind bearer auth, so its URL cannot go in an `<audio src>` — the same reason a
picture is fetched as a blob.

The constraint is the better design. A whole track in memory means **nothing touches the network during
playback**, which is what a locked screen and a lift need. `mediaStore.ts` keeps loops as a kind of their own,
so a device can keep or forget loops without touching a picture or a pronunciation, and the display is
driven from `loopCues`.

**The lock screen belongs to whichever was started last** (`listening.ts`): a loop and a story each
claim it when they start — the format's name in a loop's metadata, the part and its picture in a
story's — and each lets go only of its own claim, so a loop stopped after a story started cannot take
the story's handlers with it. A paused loop's handlers used to stay there while a story played, and its
play button started the loop again. **Next and Previous there move through the queue** — the list a
loop was started from, in the order shown — because in a pocket the next loop is what "next" means;
Previous goes back to the top of this one first. In the player they step a card.

Another rule: **players stop each other.** Each registers its pause with
`pronunciation.registerPlayer` and calls `silencePlayers` before it plays — a story's is the third.
Two audio elements racing for one output is a bug with no good failure mode. The iOS gesture
priming in `pronunciation.ts` applies here too, and **the silence it starts on is not the loop
ending**: it has no samples, and where the track arrives after it has finished — a phone — its `ended`
used to put the line on the last card, and with *Play the next one* on, start the next loop instead.
Only the track the element holds ends a loop.

A signed media URL that would let the browser stream by range is **not** built: a new credential shape
for a file better held whole.

### 15 · The sample bundle is fetched on the server, and size is the whole reason

About 3.1 GB cannot ride a tarball streamed over ssh, and binary data does not enter this repository.
A compiled dictionary rides the release archive because it is small enough to; this is not.

So `pin.json` names the bundle, its parts and its digest, and **`./deploy.sh --install-samples`** is
the one way it arrives: it fetches and verifies the bundle into the directory the running service
mounts. The obvious hand-typed `docker compose run --rm lexibeat lexibeat-bundle fetch …` omits the
deployment's env file, so compose falls back to a named volume and three gigabytes unpack, verify and
report success into a store nothing serves from — a failure that looks exactly like a success.

**The bundle is pinned by its root as well as its digest, and must be complete.** The entrypoint
points the engine at `bundle/<root>` and nowhere else, so a volume still holding a superseded bundle
reads as *no* bundle and is refused by name; `production_bundle` is true only when every file the
manifest names is on disk, because a render drops a bed whose sample is missing rather than failing.
Both matter because the manifest's **expansion policy** switches on the strings, contrabasses and
Wave 3 leads: the 1.96 GB library an earlier pin named served perfectly and rendered audibly plainer
music, with nothing anywhere saying so.

It is the dictionaries arrangement — the owner's own data, moved between the owner's own machines,
populated once and rarely again — and it is never deleted by `--reset-anki`.

**Licensing is not a reason for any of this**, and an earlier draft of this document said it was. The
bundle's one attribution-bearing source is CC-BY 3.0, which permits redistribution and commercial use;
the only condition is credit, and it already travels inside the bundle's own `licenses/` directory and
the other repository's `NOTICE.md`. The rest is CC0. Publishing a *generated loop* would mean crediting
that one source; running the tool imposes nothing at all.

### 16 · One word that may not appear

The obvious English word for what a loop does to you is a **commercial product name for a product that
does the same thing**, and is prohibited in both repositories — in code, comments, identifiers,
documents and directory names. The one occurrence Acervo had, a `models/redact.py` docstring, now
says `lexibeat`. The other repository checks it in CI, building the pattern from two halves at
runtime so the check is not itself the one occurrence.

This is also why the artifact is a **loop** rather than a lesson: "lesson" will be overloaded the day a
second kind of lesson exists, and a loop is a thing that repeats, which is both accurate and free.

### 17 · What is deliberately not built

- **No Chatterbox, no local model, no GPU** in this integration. A local voice is a provider like any
  other ([`../providers.md`](../providers.md), "On your own computer"), and the injected-provider seam
  means it changes nothing here: it is one more row in the owner's chain.
- **No second provider layer, credential set, rate limiter or cooldown store** — the whole point of
  §2.3.
- **No compatibility path and no backfill.** A word without a `primaryGloss` is not eligible for a
  loop; nothing adapts it, nothing fills it in later, and the database is rebuilt.
- **No loop in an export bundle.** A loop is a rendering of words the bundle already carries, from a
  seed the record names — reproducible, and megabytes of it is not what a text archive is for. Study
  state is left out for the same kind of reason.

---

### 18 · New music, kept beds, and deletion

**New music is the same job with a different input, never a write to the row.**
`POST /loops/{id}/music` takes a family, a seed, both (a kept favourite) or neither (the same style
afresh), refuses with `loop_busy` while a render for that loop is open, and queues `loop` with
`{family, seed}` as its input. The row's `styleId` and `seed` go on describing the track it holds
until the store step replaces both with the new track, so a render that fails changes nothing.
**New music keeps the lines**: the render sends back the script the last one returned
(`loop_scripts`), which LexiBeat reads exactly as a fresh reply and calls no writer for. So a radio
lesson's examples and remarks survive a change of music word for word, every take is found in the
cache, and new music costs render time and no provider spend. The dialog offers the
generator's own styles without `auto`, which is the absence of a choice and is called *Surprise me*.
The kept beds come first, as **Saved music**, a section of its own: each its style's picture, its name
with the star, when it was kept and the loop it came from in plain view, and ▶ to hear it. A kept bed is not a style tile with a small star, because one looks like the style it is a
piece of and goes unseen. The two most recent show, and **All** lists every one in place of the
dialog's body, so the section is two cards high however many are kept; a chosen piece that is not
among the two takes the second place, so what is chosen is always in sight. Under it is **Music style
· composed new for each loop** — the words are there because a style is a direction to a generator,
not a recording — as a carousel (`ChoiceCarousel.tsx`), the chosen style in the middle and larger,
with its name and sentence under the row, the others shrinking and fading with their distance from
it. A row whose ends simply stop does not say it scrolls; one whose middle is the point does. Surprise
me is the middle of the list rather than its start, so the row opens with styles on both sides
instead of an empty half; the grid keeps it first.

Moving the row is choosing, and **whatever passes the middle is the choice as it passes**, so the
row and the choice never disagree. The row is Embla (`embla-carousel-react` with
`embla-carousel-wheel-gestures`, both MIT): a swipe, a drag, a sideways wheel or a trackpad moves it
smoothly, with momentum, and it settles with a picture in the middle. **It runs with `skipSnaps:
true`**, and that one option is the difference between a usable row and an unusable one. With Embla's
default, a release that is still moving goes to the picture next to the one the drag *started* on,
so a quick swipe on a tablet or a phone, or a mouse drag across three pictures, jumped back to the
first one's neighbour; the wheel plugin fakes a drag and did the same, so a slow turn moved nothing
and a faster one landed somewhere unexpected. With it, the row lands where the finger and its
momentum say.

The row was chosen by hand, on a Mac with a sideways wheel, an iPad and an Android phone, from eight
built side by side. Embla with `skipSnaps` was the only one right everywhere. Swiper's free mode with
sticky snapping came second, but its ‹ › buttons and arrow keys would need work of their own. A plain
strip where scrolling only browses and a tap chooses was acceptable, but gives up the middle as the
choice. Embla as it first shipped, a natively scrolling row with CSS snapping (free, and one picture
per swipe), Swiper paged, and a single chosen tile that opens the grid were the rest. Two
hand-written rows came before all of these and are why the row is a library: a wheel stepping one
picture per notch needed a precise hand and skipped two on a fast turn, and a natively scrolling row
steered to its choice could come to rest with one picture in the middle and another chosen. A tap, ‹ › on the row's edges (for a mouse with no
sideways wheel) or ← → from the keyboard choose a picture, and the row glides to it without choosing
what it passes. The size is a transform written as the row moves and the caption under it has a
fixed height, so the dialog never changes size with it. While saved music is chosen, nothing in the
row is. **All 15 ›** above the row shows the styles as a grid in place of the dialog's body, each
with its sentence.
The dialog opens on the music last asked for on this device, as it does on the format; a kept bed
let go or a style no longer offered falls back to Surprise me.

**The player changes a loop's music with the same picker.** The style's name under the transport opens
*New music* (`LoopMusicDialog.tsx`): Saved music and the styles' carousel exactly as above, one
component in both dialogs, so music is not pictures in one place and a list of names in another. It
opens on the loop's own style and leaves out the saved piece the loop is already playing. A swipe
chooses as the row moves, so the request is the footer's *Make new music*: the loop's own style sends
nothing, which the route reads as this style afresh; another style sends its family; a saved piece its
family and seed. Surprise me sends a family picked on the device from the styles other than the loop's
own — for a loop that exists, an empty request already means *this* style. The music last made is the
make dialog's memory, and New music leaves it alone.
The pictures are `web/src/art/music/<family>.webp`, drawn once by `scripts/draw_dialog_art.py`; a
family with none yet gets its initial, so a family LexiBeat adds still appears.

**A kept bed is a `beds` record**, not a flag on the loop: `styleId` and `seed` replay it for any
words, and `sourceLoopId` outlives the loop it came from. The star in the player keeps it as an
ordinary client write; the make dialog offers kept beds first and sends one as family *and* seed,
since a seed read with `auto` may land on another family. Letting it go — the star again, or the ×
on its corner in Saved music, which is the one way left once its loop is deleted — is a route, `DELETE
/beds/{id}`, for a deleted loop's reason: the bed has music of its own, which only the server can
remove. The × offers Undo, which keeps it again by the same style, seed and engine.

**Music is heard on its own, and it is ready before ▶ is pressed.** The generator renders one thing
at a time, and a minute of music takes it seconds alone and minutes behind a loop, so nothing is
rendered on a tap if it can be helped:

- **A kept bed's music is media.** Keeping a bed queues a `music` job in the same transaction as the
  record arrives. It replays the bed through `POST /api/v1/music` — about a minute of it — and stores
  the file as `music/<bed>-<digest>.mp3` with the bed's `audioRef`, `audioMime` and
  `durationSeconds`, file first, then the row. It stores only the bed that was kept: an engine that
  has moved on since is refused naming both versions, and a fingerprint that comes back different is
  refused rather than kept as other music under the old name. Saved music's ▶ plays that file, kept
  on the device and heard offline, and plays the source loop, voice and all, until it has arrived —
or for good, for a bed kept under an engine the server no longer runs, whose music it will not make.
- **Each style has a sample** (the cache in §2.5), 24 seconds at a fixed seed. A `music.samples` job
  makes every missing one, one family at a time so a loop waits behind at most one sample. A runner
  tick queues it a minute after the server starts — a deploy is what changes the engine — and hourly
  after that while any are missing or the generator is away. A tap on a family it has not reached
  yet makes that one there and then (`POST /loops/samples/{family}`), waiting up to ninety seconds,
  one render per family however many taps arrive.
- **▶ sits on the middle picture of the row only**, never on Surprise me, which has no sound of its
  own. It is a frosted round button (`MusicPlay.tsx`): a turning arc while the bytes are on their
  way, then ❚❚ with a ring that fills as the sample plays. It fades while the row moves and a press
  on it never drags the row. **While a sample plays, the row follows**: coming to rest on another
  style plays that style's sample, and resting on Surprise me stops it, so swiping through the styles
  is listening through them. The middle sample and its neighbours are fetched before they are asked
  for. Choosing saved music, Make, or closing the dialog stops it.
- **It is the preview player's**, `pronunciation.playPreview` — "hear this before choosing it", as a
  voice is in Settings — so a sample silences a loop or a word and is silenced by them. There is no
  fourth player. Samples and bed music are kept on the device in a `music` media store of their own,
  so letting loops go does not let them go.

**A loop is deleted by a route**, `DELETE /loops/{id}`, because the track is megabytes that nothing
else would ever remove and the row and the file must be written by the same party. The file goes
after the rows land, never before.

**Acervo mints the seed.** Left alone the generator uses `secrets.randbits(64)`, and a 64-bit integer
does not survive JSON into a browser, where a number is a double — the first render that got as far
as storing was thrown away over one. The generator echoes back what it is given, so the stored seed
is provably the one that made the bed, and Try again reproduces it. The stored bound is JavaScript's
safe integer, which is the real constraint.

### 19 · Formats: chosen in the dialog, written by the owner's text model

**The make dialog offers three kinds of loop as tiles** in one compact row at every width — Drill
(two arrows going round), Radio lesson, Story, the icon beside the name and above it on a phone —
with the chosen
format's sentence beneath and its options folded into one line that reads them out ("3× · Remarks
about words · Quiz halfway · Final review"). The four ways of drilling — `classic`, `alternating`,
`echo` and `review` — are one tile and its variants (Pause to recall, Straight through, Say it back,
Meaning first), because to a listener they are one kind of loop said four ways, and six cards of equal
weight were the longest thing in a dialog that had to be scrolled. The grouping is a table of format
ids in `LoopFormat.tsx` and nothing else: labels and sentences stay the generator's, and a format the
table does not know gets a tile of its own, so a new format still appears with no change here. An
on/off switch is a checkbox row, a choice a row of segments. The dialog opens on the format last made
on this device, with that format's switches as they were last set: a device fact, like the player's
switches. The request carries `format` and `switches`, and the server checks both against the schema
and refuses a format or a switch the generator does not offer by name.

The dialog says nothing it does not need to: no intro sentence, no count of eligible words, no
footnote. Which engine and sample pack the server has is Settings ▸ Loops'; a missing pack, or
no voice at all, is said only in place of the button, which it disables.

**A format that needs what this server lacks says so before it is chosen.** A radio lesson requires a
writer and a loop voice that can mix languages, and falls back to the classic drill without either;
chosen, it says "Falls back to Classic drill here" and names what to set up and where. A story requires
a writer and has no fallback, so without one its tile is disabled and says what it needs. A loop that fell back
anyway — the state changed between asking and rendering — says so beside the player.

**The writer calls home, like the voice.** LexiBeat's injected `Writer` is `AcervoWriter` in
`loops/generator.py`, posting `{prompt, purpose}` to `POST /loops/write`, which walks the owner's **text** chain
— the stories' chain, every call in the call log — and answers `{text, provider, model}`. The render
token's audience is widened from the take route to both loop routes and nothing else. The prompt, the
parser and what a good line is are LexiBeat's; the model, its credentials and its retries are
Acervo's. **The reply is plain text**, never JSON mode or a schema ([`models.md`](../architecture/models.md)
on constrained decoding): LexiBeat's parser checks every part it relies on and refuses the reply
naming the first fault, and a refusal's sentence survives every hand-off. One writer call per render,
and none for new music.

**Acervo tells the writer who it writes for, and LexiBeat never learns of it.** `services/loops.write`
joins the prompt, after LexiBeat's own text, with the reader section of the loop's vocabulary — its
level and variety, in the words a story's writer is told, but not the learner's note — and the standing
rules ([`standing-rules.md`](standing-rules.md), "The reader"). The loop is the one the render token was
minted for, read from its signed `render` claim; a session caller names none and is told the rules
alone. A loop that already has lines keeps them on new music, so only fresh writing follows a change.

**What to expect from the writer.** A radio lesson's or story loop's lines are as good as the text
model, as a story's are ([`stories.md`](stories.md), "What to expect from the writer"). The faults seen
with the free Flash-Lite models ([`experiments/writer-faults/`](../../experiments/writer-faults/README.md)):
- an intro or group title that misdescribes the words ("three feelings" when one is a verb);
- a remark of the wrong kind (a "false friend" that means the same thing);
- a story loop whose beats are a list of "I am happy. I am tired." rather than a story;
- now and then a word in the wrong form or the wrong sense.

Gemini Flash made about half of Flash-Lite's faults on the same words, and always wrote the number of
beats a story loop needs, which Flash-Lite missed in a quarter of its replies. So the strongest text
model in the order is worth its few cents a loop.

**What the writer is told was settled by that measurement.** Four rounds of prompt rules aimed at each
fault were tried on Flash-Lite. The rules about craft (a story with causes, a title that names what is
in the beats, a test for each remark kind) removed the misdescribing frames, the leaked titles and the
"I am ADJ" lists on the starters' own selections, where they had been found. On fresh words those
faults were already rare, and the last arm was within the noise of the plain prompt on Flash-Lite,
Flash and Pro alike. So LexiBeat's prompt kept only three mechanical changes, each a correctness fix
rather than advice:
- a story is told **how many beats** to write, as a number, rather than "one beat per group of 4",
  which cut Flash-Lite's commonest unusable reply (5 of 20 story loops on fresh words, 3 with the
  number) without ending it;
- only the **remark kinds the format offers** are described;
- each word's **sense** is shown beside its gloss (§8).

### 20 · The list: orders, search, and Make in the top bar

The Loops and the Stories lists are one design (`MadeList.tsx`, and `madeLoops` / `madeStories` in
`selectors.ts`), and **their head is the word list's**: the title and a count on the left, the orders on
the right over the rule. Folders and grouping were considered and not built — loops and stories arrive
one tap at a time from a dialog, so anything that needs filing by hand stays unfiled, and groups that
cluster themselves move rows between them as the list grows. Orders do the work instead:

- **Recent**, newest first, the default. Nothing sets a record's `position`, so the order the list
  used to draw by was creation order anyway.
- **Hardest** — the mean Anki difficulty of the words it was made from, over the words Anki has
  reviewed; the figure the word list's "Hardest" and the draw's Hard read.
- **Rarest** — the mean Zipf figure of its words, lowest first, from the same once-a-session
  `GET /words/rarity` the draw's Rare reads (`rarity.ts`).
- **Least played**, fewest first, for variety: what has had its turn least. Not Most played, which
  would keep handing back the favourites the star already puts first.

**Starred lead, archived fold.** In every order the starred rows come first, then the rest; archived
ones fold greyed under a rule at the foot, as set-aside words do, opened by hand or by any search, and
leave the player's queue. Both are the owner's marks, `starred` and `archived`, fields on the loop and
on the story rather than anything derived, written as ordinary edits. A row's actions are Star,
Archive and Delete, by swipe or right-click, and an open loop or story has its star at the far end of
its top line — liking one is decided while hearing it. The star means only this; kept music is a
bookmark holding a note, so one screen never shows two stars meaning two things.

**A play is a record**, one per play, in `plays`, and how often something was played is counted from
them, never stored. A loop's play is a start from the top, and each time Repeat starts it again; a
resume, or a start from a line tapped mid-track, is not another. A story's is an opening that reaches
its second part, by page or by voice, once per opening, so an accidental tap is not a read. Rows say
`played 9×` and `read 3×`. A play made offline waits on the device and counts at once — the one write
that may wait, because it is never edited ([`../architecture/sync.md`](../architecture/sync.md)).

A row with no figure for any of its words goes last, and an order with nothing to go by says so under
the head rather than leaving a list that looks unsorted. The order is remembered per list on the
device, and the player's queue is the list in the order shown, archived ones left out.

**While Loops or Stories is open, the top bar is theirs.** Its search searches the words in their
loops or stories — as said or used, what they mean there, and the word as you hold it (headword,
lemma, reading and glosses), but not its definitions, which mention other words and would match for a
reason the row could not show. Each row it keeps says which of its words matched, the matched letters
marked by a background only. It has its own text: the word list's search is as it was when the surface
is left, and a make dialog opened there draws from the scope with no hidden filter. ⌘K stays on the
surface, and ⏎ reaches no dictionary. **Add becomes Make a loop or Make a story**, which is why the
surfaces carry no Make button of their own and their heads have room for the orders.

A loop's badge is **the kind of loop it is** — the make dialog's own icon for a drill, a radio lesson
or a story (`formatIcon` in `LoopFormat.tsx`), drawn on a plate — until it is the one loaded, when it is
the round transport; a row that only says what it is never looks like one that plays. A story's badge
stays its own emoji.

---

### 21 · Recorded music, for a server that cannot carry the pack

Acervo Desktop is one download, and the sample pack is three gigabytes. It carries **one recorded piece of
music for each style** instead, 17 MB for all of them, and everything else about loops is the same: the
styles with their pictures and names, the formats, the voices, the jobs and the player.

A recording is the generator's own music, not a likeness of it: sixteen bars at the seed the style samples
use, in four layers, joined end to end for as long as the speech takes. LexiBeat makes them
(`lexibeat-beds record`), and its service renders over them when it is pointed at the folder. `pin.json`
names them in a block of their own, and `scripts/fetch_lexibeat.sh --recordings` fetches them for the
Desktop build alone.

**The generator runs inside the server's process there** ([`server.md`](../architecture/server.md),
"Standalone"), mounted at `/lexibeat` and reached by address as the container is, so the client, the render
token, the jobs and the sample cache are the ones above.

What the interface leaves out when the schema says `recorded`, because a style always sounds the same:
Saved music and the player's star, the words *composed new for each loop*, and a loop's own style in New
music, which would give it the music it has. *Surprise me* is any of the styles.

A loop made there and imported elsewhere names the recording's seed and engine version, which replay the
same music on a server that composes.

## §3 · Measured, and what the deployment taught

**A render, rehearsed against a real Acervo and the real bundle**, three words over the directed
order (`X-Acervo-Direction: sent`):

| | |
|---|---|
| Render | 65.5 s for 79.1 s of audio |
| Per utterance | 3.6 s — 18 takes, all recorded |
| Per word | 21.8 s |
| Track | 1.3 MB, 128 kbps, stereo |

So a twelve-word loop is about 72 takes, roughly **4½ minutes**, and the job polls in seconds rather
than the corpus job's twenty. `acervo_worker.py loop render` makes one by hand and prints these
timings; the poll and timeout in `work/loop.py` are set from them rather than from feel.

What the first deployment found, each a fault worth not repeating:

- **A failure's sentence was thrown away three times** — by `services/loops.refusal`, by the runner's
  rollup, and by `ProgressStrip` — and between them they turned "No samples cached for 'salamander'"
  into "the loop could not be made". Each keeps the message now, and `work/journal.py` logs it
  ([`../architecture/observability.md`](../architecture/observability.md) is the wider answer).
- **The Loops surface could not be left.** Every obvious exit was a dead end; §2.13's rules are the
  fix.
- **The Music selector was a no-op** until the family was validated, carried on the job and passed to
  the render — so Try again asks for the same music too.
- **A render says what it is doing** in its own words — "Synthesizing speech", "Rendering the music
  bed", "Mixing" — rather than a fixed "Being made…" written on this side.

---

## §4 · How it is checked

The wire shape is checked offline against responses recorded from the real service, as the corpus
client is, plus a gated live contract test; a copy of that service's OpenAPI document is not
committed here, for the reason [`spoken-clips.md`](spoken-clips.md) §4 gives.

By hand, and worth doing after any change to this path:

- **On the NAS, end to end** — make a twelve-word loop, watch its steps, then make a second sharing
  several words and confirm from the call log that the shared takes cost nothing, and that each new
  directed take's line carries a `check_s=` and none says `result=unchecked`.
- **A plain-voice loop** — set loop delivery to the clear voice and confirm the render succeeds,
  `X-Acervo-Direction: dropped` comes back, and the three takes still differ audibly. A radio lesson
  asked for then is made as a classic drill, and the player says so.
- **A radio lesson and a story, end to end** — every line is on screen as it is said, an example's
  meaning and a quiz's answer only once heard; a quoted Spanish word in an English remark is said in
  Spanish; with a guide voice chosen, the guide lines are audibly the other voice.
- **New music keeps the lines** — change a radio lesson's music and confirm the same examples and
  remarks come back, the call log shows no writer call, and the takes are cache hits.
- **On the phone, which is the only test that matters** — the words track the audio; it keeps playing
  with the screen locked, with lock-screen controls; a kept loop plays with no connection; a word's
  play button stops the loop rather than overlapping it.
- **The rules still hold** — reordering or deleting a loop offline fails visibly and changes nothing
  locally; an export bundle contains no loop; a word with no `primaryGloss` is refused by name.
