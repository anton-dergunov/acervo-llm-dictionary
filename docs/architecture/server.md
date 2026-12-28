# The server

One Python service owns the whole server: FastAPI over one SQLite file, serving the interface at `/`
and the API under `/api/acervo/v1` on one port. It runs on the always-on machine, and everything a
device does that is not a read goes through it.

Python on the request path is what makes the rest possible: chat, capture, dictionary checks, a real
HTML sanitiser and any provider that needs a signed token are ordinary library work. One language
runs from the request path to the batch jobs, and one process holds the database, so capture, the
sync route and every job share one transaction primitive.

How work that nobody is waiting on is run is [`jobs.md`](jobs.md); how models are called is
[`models.md`](models.md); what the interface guarantees about sync is [`sync.md`](sync.md).

---

## Shape

```
src/acervo/
  settings.py        the one place the environment is read
  domain/            pydantic models — the canonical server model and the wire projection
  db/                SQLAlchemy tables, engine, session factory, alembic/, and steps/ between schemas
  repository/        the only code that touches the database
  api/               FastAPI: routers, the error envelope, auth, the static surfaces
  services/          request-path work, and the binding layer between the packages below and Acervo
  work/              the job runner and its kinds
  models/            provider families and rows, and text() / image() / speech() / ocr()
  article.py         one word and its senses, the view every enrichment reads
  images/            sense pictures: a brief per lexeme, a picture per sense
  clips/             spoken clips: a corpus search and one selection per lexeme
  pronunciation/     reading a record aloud
  hearing/           listening to a loop take or a story passage: did it say more than its text
  meaning/           the meaning map: embed, lay out, cluster, name
  ocr/               photo capture's page: an OCR engine's words to lines and sentences
  stories/, loops/   the story pipeline, and the client for the loop generator
  speech/            the corpus's translation seam, running on the owner's chain
  dictionaries/      the external-dictionary artifact compiler, and the list of published ones
  jobs/              one-shot batch work, run by acervo-worker
  consumers/anki/    the headless Anki robot, bound to the server by services/anki.py
  tokens.py          signing Acervo's own tokens
  trace.py           the request id that joins the logs
  activity.py        the activity log, and the reader for all three
  logfiles.py        opening a log file, the one way it is done
  client.py          the one HTTP client against the service
  admin.py           the management CLI
  standalone.py      the server the Mac app carries: its own port, session and lifetime
experiments/         experiments and benchmark tooling; never imported by the service
```

**Prompts are content, not code.** `prompts/` holds every prompt as tracked text, copied into the image
and read at request time, so changing what an entry says never means changing the code that builds a
request. **`experiments/` is outside the distribution**: one directory per experiment, holding its
apparatus and its write-up, with heavy dependencies in the experiment's own environment; nothing that
ships imports it.

### The rules

`tests/unit/server/test_layering.py` asserts every one of these, because each can be broken with one
import and nothing else would fail.

**1 · `repository/` is the only code that touches the database.** Routes, services and jobs all go
through it — the server-side twin of the client's rule that interface code reads and writes only
through `AcervoRepository`.

**2 · A repository function is a transaction.** It opens its own session and closes it. There is no
`Depends(get_db)` and no request-scoped session. Capture makes two model calls of up to two minutes
each and runs them outside any transaction, wrapping only the write; a request-scoped session with
`BEGIN IMMEDIATE` would hold an exclusive write lock across both calls and block every other request.
Owning session lifetime in the repository makes that impossible to write by accident. Anything that
must be atomic across several operations is *one* repository function.

**3 · `api/` may not import `jobs/`, and `work/` may not import `api/`.** Capture, review and the sync
API work with batch work absent. A route reaches jobs only through `repository/jobs.py`, and
`services/` does not know jobs exist.

**4 · One revision counter per owner, shared by every replicated table, allocated in the same
transaction as the record it numbers.** Never a per-table sequence. A record left at revision zero is
invisible to every `revision > cursor` pull, permanently and silently.

**5 · Batch work outside the server writes through `client.py`, against the service's own graph
route.** Same route, same validation, same revision allocation as a phone. Work inside it — the
runner's jobs, and the Anki loop they run — writes through `merge_graph`, the function that route
calls, so the rule holds there by construction; `consumers/anki/` itself still never touches the
repository, and `services/anki.py` hands it plain data. `client.py` carries no retries: a retry layer in the
transport would change the file ingestion's retry behaviour without changing its retry code.

**6 · The pipeline packages stand alone.** `models/` imports no settings, graph, database or Acervo
wire vocabulary; it decides *what kind of thing* went wrong — a closed seven-value `Reason` — and
`services/models.py` decides what Acervo's wire calls that. `images/`, `clips/`, `pronunciation/`,
`meaning/` and `ocr/` may import the provider package and `article.py`, and nothing else of Acervo's, and `frequency/` (how common a word is) and `hearing/` (Whisper on a loop take or a story passage) import nothing of Acervo's at all;
`services/` is where each meets settings and the graph. This is the rule that breaks most quietly:
one `from acervo.errors import ApiError` in `models/call.py` and everything still works — the package
is simply no longer usable without Acervo.

**7 · `article.py` is the view every enrichment reads.** One word, its senses and their examples,
assembled from the graph's change mapping, so a request-path service and a laptop batch run feed it
different sources and neither knows which. What differs is the judgement each makes afterwards, and
that stays in the pipeline: `images.article.anchor_for` decides which example a picture illustrates.
`article.py` imports nothing of Acervo's at all, which is what makes it safe to share.

**The corpus and the loop generator are not in this repository.** Each is a separate service behind
a version pin, reached over HTTP ([`../features/spoken-clips.md`](../features/spoken-clips.md),
[`../features/loops.md`](../features/loops.md)); nothing here writes to either's store.

---

## Storage

> **DECISION: SQLite, one file, for the core graph.**

One owner, 20–50 MB, and a write rate measured in words per day. `sqlite3 .backup` is the backup
path ([`durability.md`](durability.md)).

Four connection settings, each silently wrong if omitted:

| Setting | Why |
|---|---|
| `journal_mode=WAL` | Readers do not block the writer |
| `synchronous=NORMAL` | WAL's companion; `FULL` buys an fsync per commit for nothing here |
| `busy_timeout=5000` | Ordinary contention; what happens past it is below |
| `foreign_keys=ON` | **Defaults off, and is per-connection.** Without a SQLAlchemy `connect` listener every foreign key in the schema is decorative |

And one that is easy to miss: **`BEGIN IMMEDIATE`**, via an engine `begin` listener. Under WAL a
deferred transaction that reads and then writes fails its lock upgrade with `SQLITE_BUSY` at once —
the busy handler is not invoked for an upgrade — and the revision counter reads-then-writes on every
write. **A read opens a deferred `BEGIN` through the same listener** (`repository.session.reading`
marks its connection): under WAL it takes nothing the writer needs, so a read never waits behind a
write, an import's half-minute transaction included, and a pull's reads of every table see one
moment. SQLAlchemy fires `begin` even on an `AUTOCOMMIT` connection, so the mark, not the isolation
level, is what tells a read apart. A read that took the write lock would fail every request, since
each reads its account first, with "database is locked" for as long as an import ran.

**A write that meets a long one waits or is refused, by who is waiting on it**, decided in the one
place a write begins (`repository.session.transaction`). A request is refused after the five seconds
with `503 database_busy`, saying an import is being written and to try again in a moment; it does not
wait longer because the device gives up on a save after fifteen and says the server could not be
reached, and a save that landed after that would have been reported as failed. A job, and an import
itself, run inside `session.patient()` and wait up to five minutes: nobody is watching a job, one
refused could not even record that it failed, and an import refused would lose its upload. A
transaction long enough to be met names itself (`merge_graph(doing=…)`), which is how the refusal knows
what to say; behind a write that named nothing, or one in another process, it says that another change
is still being written.

**`GET /graph` is a pure read.** It is the most frequent request, once a minute per visible device,
so the owner's `sync_state` row is created with the account rather than on first pull. **A
`since=0` pull is unbounded** and materialises the whole vocabulary before serialising; the core
stays small enough for that, and it is the first thing to measure if that changes.

**The providers' keys live beside the database file and in no table**: `providers.secrets.json`,
mode 600, so a backup of the database, a deploy's copy of it and an export never carry a key
([`models.md`](models.md), "Credentials"). The git backup's address and token are kept the same way,
in `backup.secrets.json`, with each account's working copy under `git-backup/`; the image carries
`git` for it ([`../features/export.md`](../features/export.md), "Backup to git").

**Reference data built into the image lives in no table either**: the stroke data the Write sheet
draws and checks characters with, at `/app/strokes` (`ACERVO_STROKES_PATH`,
[`../features/writing.md`](../features/writing.md)), and the Japanese pitch accents, a read-only SQLite file at
`/app/accents` (`ACERVO_ACCENTS_PATH`, [`../features/articles.md`](../features/articles.md), "Japanese"). Each is somebody
else's dataset, pinned by version and digest in a `pin.json` under `deploy/acervo/strokes/` or `deploy/acervo/accents/`
and fetched by the script beside the pin while the image is built, so nothing backs it up and a rebuilt image brings it back.

**Derived stores live beside the database file and in no table**: the loop take cache (`takes/`),
the music styles' samples (`samples/`) and the meaning map's embeddings and drawn maps (`maps/`). All
are server-local and keyed by a digest of what they hold, so none needs a mount, an environment
variable or a schema change, and all survive a rebuilt database. The takes and the samples are
emptied by hand: `admin takes show|prune` and `admin samples show|clear`, each with `--dry-run`.

### The schema is bootstrapped, not upgraded

> **DECISION: Alembic defines and bootstraps the schema. It is one head, not an upgrade path.**

**The head revision id is a digest of the schema** — tables, columns, indexes and foreign keys — so
changing the schema changes the head with nobody remembering to. A database stamped with a head this
version does not know is refused **by name, before the server serves a single request**. Without this, a
changed column answered every route that named it with an anonymous 500 while `/health` stayed green.

### Changing the schema

**The server brings an older database up to date by itself, as it starts.** People who run Acervo Desktop
cannot be asked to run a converter, and one way for both versions is less to keep right than two. An empty
database is created, a current one is opened, an older one is converted, and an unknown one is refused.

Each change to the schema is one **step**, a file in `src/acervo/db/steps/` (`0001_<what>.py`) with the
revision it starts from, the one it ends at, and `convert(connection)`. `services/conversion.py` runs
the ones a database still needs:

1. The database is copied into a `before-update` snapshot. Without that copy nothing is converted.
2. The steps run in one transaction, with foreign keys off so that a table can be rebuilt.
3. Still inside it, the whole schema is compared with the code's (`db/schemacheck.py`), and the
   references between rows are checked. Anything wrong undoes all of it.

A failure leaves the database as it was and the server not started, with the reason in the activity log
(`database conversion failed`) and, in Acervo Desktop, on the screen. A success is a `database converted`
line. Only the served application converts: an admin command runs beside a server that has the
database open.

**Rules for a step:**

- **A change to the schema is not finished without one**, and `tests/unit/server/test_steps.py` fails until
  it is there, naming both revisions. The step gets a test of its own with rows in it, and is tried on a copy of a
  real database before it is deployed.
- **It imports nothing of Acervo's**, only SQL through the connection it is given. What it imported would go on
  changing, and a step that built its tables from today's declarations would build tomorrow's.
- **Once committed it is never edited or deleted**, because databases have been through it. A mistake is
  corrected by another step.
- **A replicated row it changes gets the next revision of its owner** (`sync_state.sequence`), or no
  device receives the change. When a record changes shape, `LOCAL_SCHEMA_VERSION` moves too, and every
  device pulls again.
- **Forward only.** An older version refuses a database a newer one has changed.

`ALTER TABLE` does most changes. For the rest, SQLite's own recipe: create the new table under another
name, copy the rows, drop the old table, rename the new one, and create its indexes again.

**The steps are the one place that knows an earlier schema existed.** Nothing else may: no adapters, dual
reads, fallbacks or version branches (`web/src/transfer.ts` reads older export bundles, and is the one other
exception). `tests/fixtures/databases/desktop-0.1.0.sql` is the first schema given out, with a row in every table,
and a test takes it through every step there is.

---

## Auth

- **Passwords:** argon2, at least eight characters.
- **Tokens:** JWT, HS256, signed with a per-user `token_key` mixed into the key, so changing a password
  invalidates every outstanding token. `src/acervo/tokens.py` is the one place that signs; a render
  gets a token audienced to the take route and good for an hour.
- **Lifetime: 30 days.** The client refreshes once at startup and never again, so anything much
  shorter signs out a phone left unopened for a week.
- **Unknown email and wrong password return the same 401 with the same message**, and the unknown-email
  path runs a dummy hash verify so timing does not leak what the message will not.
- **Both `Bearer <token>` and a bare token are accepted**, because callers use both and `HTTPBearer`
  answers a bare one with a 403 no client handles.

Registration is closed. Accounts are made by `admin.py accounts create`, reading the password from
stdin, and the owner's `sync_state` row is created in the same transaction. They are deleted by
`admin.py accounts delete`. Every owner-scoped table references `users` with `ON DELETE CASCADE`, so
deleting the account row removes all of them in one transaction, which counts each table again and
rolls back if a row is left. Before that it takes an `account-delete` snapshot
([`durability.md`](durability.md)); after it, it removes the files only that account named, read from
the media columns listed in `repository/accounts.MEDIA_COLUMNS` (a test holds that list against every
`*_ref` column), through `services/media.remove`.

---

## The wire contract

Every JSON response is `{"data": …}` or `{"error": {"code", "message"}}`. The client treats *any* body
without `data` as a generic failure, so FastAPI's `{"detail": …}` must never reach it:
`RequestValidationError` becomes `400 invalid_input`, and a ≥ 500 keeps its message off the wire. The
one exception is the corpus proxy under `/speech/…`, which returns the corpus's body verbatim so the
packaged client works unchanged.

The routes, under `/api/acervo/v1` unless shown:

| Area | Routes |
|---|---|
| Session and health | `GET /health` (none), `POST /session`, `POST /session/refresh` |
| The graph | `GET /graph?since=` (pure read), `POST /graph` (one transaction, all or nothing), `POST /graph/reset` (confirmation token `delete-all-words`), `POST /articles` (one parsed document, diffed on the server, and the `vocabularyId` a new word goes in) |
| Import | `PUT /imports` (a bundle's zip, streamed to a file beside the media), `POST /imports/{id}` (the plan: everything in one transaction, whole or not at all), `POST /imports` (a plan that names no file) |
| Capture | `POST /capture`, `POST /capture/resolve`, `POST /captures` (a job), `POST /photo/read`, `POST /photo/store`, `POST /photo/warm` |
| Chat | `POST /chat` |
| Work | `GET /jobs`, `POST /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/cancel`, `POST /jobs/{id}/dismiss`, `GET /events` (a stream) |
| Pictures | `GET`/`DELETE /images/prompts/{id}`, `PUT /images/senses/{id}/picture`, `GET`/`PUT /images/settings` |
| Pronunciation | `POST /pronunciations/utterance`, `POST /pronunciations/take`, `POST /pronunciations/{collection}/{id}`, `GET`/`PUT /pronunciations/settings` |
| Loops and stories | `POST /loops`, `GET /loops/schema`, `POST /loops/{id}/music`, `DELETE /loops/{id}`, `GET /loops/{id}/script`, `PUT /loops/{id}/script`, `POST /stories`, `GET /stories/types`, `DELETE /stories/{id}`, `POST /stories/{id}/parts/{part}/audio`, `PUT /stories/{id}/parts/{part}`, `GET /words/rarity` |
| The map | `GET /map/{vocabulary}` (by id) |
| Review history | `POST /reviews` (a batch, append-only), `GET /reviews/latest?system=`, `GET /stats?vocabulary=&days=&weeks=` |
| Anki | `GET /anki`, `PUT /anki/settings`, `POST /anki/push`, `POST /anki/pull` (due at once) |
| Clips and the corpus | `GET`/`PUT /clips/settings`, `GET /clips/corpus` (what the corpus holds, asked of it), `GET`/`PUT /clips/growth` (what each night brought, and the server's two numbers for every update), and the allow-listed proxy under `/speech/…` |
| Dictionaries | `GET /dictionaries`, `DELETE /dictionaries/{id}` (one installed from Settings; installing is a job), `GET /dictionaries/online/{source}` |
| Writing | `GET /strokes?language=&characters=` (`zh` or `ja`, at most 200; how each is written, from the pinned stroke data) |
| Pitch accents | `POST /accents` (at most 200 Japanese words with their readings; a read, and a `POST` only for its size) |
| Settings | `GET /models`, `PUT /models/selection`, `POST /providers`, `PUT`/`DELETE /providers/{id}`, `POST /providers/{id}/check`, `GET /usage`, `GET`/`PUT /rules`, `GET`/`PUT /schedule/settings` |
| Companions | `POST /companion/text` (the operator token), `POST /loops/write` and `POST /pronunciations/take` (a render token) |
| Static | `GET /api/acervo/media/{path}` (bearer), `GET /api/acervo/dictionaries/{file}` (bearer), `GET /api/acervo/downloads/{file}` (none), `GET /api/acervo/v1/mac-release` (none), `GET /` (the PWA) |

What is load-bearing and easy to unify by accident:

- **`/health` is owner-independent.** It is the liveness probe and the pre-sign-in readout, so a body
  that varied by caller would be wrong behind a cache; `GET /models` is where an owner sees their own
  choices. Its `capture.reason` names an environment variable and never a value. Its `features` is the
  next section.
- **The static mounts have different auth on purpose.** Downloads are open because the macOS updater
  fetches them with no credentials; dictionaries and media are closed. A photo is served to its owner
  only, and a pending one never.
- **Every static mount answers `Range`.** The dictionary reader reads artifacts by byte range, so a
  dictionary the device does not hold is read over the network by the same code. Two silent ways to
  lose it: compression in front of these routes, which strips `Content-Length`; and a hand-rolled
  `StreamingResponse` to bolt on auth, which has no Range handling. Check the token in the route and
  return a `FileResponse`.
- **Path containment is checked in the route**, for every file served.
- **CORS is configured.** The macOS host loads its interface from `acervo://app` and calls the server
  cross-origin with headers that trigger a preflight. Without CORS every call fails inside the browser
  with no server-side log, and the client reports *"The Acervo server could not be reached"* — the
  wrong diagnosis, with nothing pointing at the truth.

### What a server has

A server may run without the clip corpus, the loop generator, Anki, the map's encoder, the photo's sentence
splitter, a place for dictionaries or `git`. **The interface does not show what the server lacks**: no button, no tab, no
Settings page, rather than a control that answers that it is not configured. `/health` says what is there
(`services/features.py`), and `web/src/features.ts` is the one place the interface asks.

| `features` | True when | Without it |
|---|---|---|
| `clips` | `ACERVO_SPEECH_URL` is set | No clip search, no Settings ▸ Clips. A stored clip is its sentence and a link to the video |
| `loops` | `ACERVO_LEXIBEAT_URL` is set, or the server is its own generator, as in Acervo Desktop | No loop is made and no music changed. Loops an import brought still play, and Loops is not listed when there are none |
| `anki` | the sync address and credentials are set | No strength bars, no Hardest or Hard, no Settings ▸ Anki |
| `map` | `umap` is installed, and there is a model to read the words: the server's own (`sentence_transformers`) or a provider's | No map |
| `photo` | `wtpsplit_lite` is installed | No Photo tab, and no order of models for reading photos |
| `dictionaries` | the dictionaries folder exists, as it does in the image and in Acervo Desktop | Settings ▸ Dictionaries offers only those looked up on the web |
| `backup` | `git` is on the path | No git backup |

- **It says what is there, not whether it is well.** A corpus that is down keeps its buttons, which say
  that it could not be reached.
- **Looking for a library never loads it**: `/health` is asked every minute, and the map's encoder is
  half a gigabyte of memory.
- **A provider can turn a feature on**, so the interface asks again after every change to one.
- **The answer is kept on the device**, so the interface opens as it was with the server out of reach.
  Before any answer everything is shown, since unknown must not hide a feature the owner has.
- **It is one rule, not a mode.** The Mac application that carries its own server, and a self-hosted
  server without Anki, hide by the same answer.

### Standalone

`python -m acervo.standalone` is the same application for one person on one computer, started by the
Mac app it is shipped in ([`../operations/deployment.md`](../operations/deployment.md), "Acervo
Desktop"). It differs from `admin serve` in five things:

- **It chooses its port and says which.** It tries the port it used last time, then 27704 to 27723, then
  any the system has, always on `127.0.0.1`. The web view keeps what it stores per address, so a move
  empties it: the words come back from the server beside it, and the sort order and the like go back to
  their defaults. That is why the last port comes first, and why the self-hosted Mac app, whose server
  may be out of reach, never moves. A port is asked before it is taken, because one held by a program on
  every address can still be bound on this one, which would take that program's visitors.
- **It signs its one owner in.** The first start makes the account with a password nobody is told, and
  every start hands the application a fresh session.
- **It lives as long as the application**, which holds the other end of its standard input. That closes
  however the application ends, so a crash leaves no server behind. Requests in flight get two seconds,
  since the interface holds `/events` open for as long as it is there.
- **One per data directory**, held by a lock the system releases with the process. A second would run
  the same jobs over the same database.
- **It is its own loop generator** where `ACERVO_LOOP_BEDS_PATH` is a folder of recorded music
  ([`../features/loops.md`](../features/loops.md) §2.21). LexiBeat's service answers at `/lexibeat`, and
  the rest of the server reaches it by address, as it does a container: no second process to start, watch
  and stop, and no second way to make a loop. It is loaded when first asked for something, since
  importing it takes about a second that opening the app should not wait for.

It answers with one JSON line on standard output, `{"ready": {"url", "session"}}` or
`{"refused": {"code", "message"}}`, the message being a sentence for the person at the screen. A
refusal is also a `standalone start refused` line in the activity log, with the technical reason; only
`already_open` is not, because that log belongs to the server that is running.

### Invariants every writer keeps

Each has a test, and each is something a reasonable re-derivation gets subtly wrong.

1. The collection order is merge order, and reversed, tombstone order — with vocabularies and topics
   excluded from the sweep.
2. `matchedForm` must occur **verbatim** in the example text: untrimmed, uncased, un-normalised.
   Capture silently drops a form that fails this exact test, so loosening the validator breaks the
   drop and tightening it turns a good capture into a 400. Same for `matchedTranslationForm`.
3. Chinese lexemes require a reading, on a **prefix** test, so `zh-Hant-TW` and `zho` match — in both
   copies of the validation, with both messages.
4. `translation` ⇔ `translationLang`, and `imageRef` ⇔ `imageModelId`: XOR on emptiness.
5. A clip's title, start, end, channel or `clipRef` requires a video reference — *and* the projection
   hides them all when there is none. Two mechanisms for one invariant, both asserted.
6. `origin: "attestation"` requires a source attestation sharing the owner **and** the sense's lexeme
   — a two-hop join.
7. A `fromSentence` of `null`, `""` or absent must not collapse to `0`, or the learner is credited with
   every model-invented example.
8. A stale revision refuses the whole batch; an unknown id with a non-zero revision is also stale.
9. `datasetId` is the `sync_state` row id: stable across restarts, unique per owner, and changed by a
   rebuild.
10. Wire timestamps are exactly `YYYY-MM-DDTHH:MM:SS.mmmZ` — 24 characters, three fractional digits.
11. Ids are 15 characters of `[a-z0-9]`, from `secrets.choice`, except the three derived ones.
12. An id already held by another owner is `id_conflict`, not an overwrite. It takes a second lookup,
    and skipping it is a silent cross-owner write.
13. The model-call HTTP-status → error-code mapping is a contract: the file ingestion and the job
    runner retry on exactly `llm_rate_limited`, `llm_unavailable` and `llm_unreachable`. An SDK whose
    exceptions replace those codes changes the retry behaviour without changing a line of retry code.
