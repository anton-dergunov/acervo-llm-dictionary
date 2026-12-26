# Export and import · the vocabulary as files

Settings ▸ Data writes every vocabulary — or one of them — as a zip of files, and reads such
a zip back. Three needs, one mechanism: surviving a schema change without losing curation, mirroring
the vocabulary into Obsidian, and handing a vocabulary to someone else. All three want the words as
files, in a representation that outlives the database that produced them. The code is
`web/src/transfer.ts` (what a bundle is), `markdown.ts` (the Obsidian mirror), `bundleZip.ts` (the
archive's bytes into text files, pictures, clips, stories' media and loops' tracks) and `importRun.ts`
(an import against the server: the words, then each picture and clip through its route, then each
story and each loop whole through its own, and nothing else). `TransferPanel.tsx`
owns only the browser's file handling.

**The starter vocabularies are bundles too** ([`starter-vocabularies.md`](starter-vocabularies.md)).
Their writer (`web/scripts/starter-bundle.ts`) fills the same `bundleFiles` that export fills from the
replica, so each file is byte for byte what exporting the same words would write; only the words'
directory is the language's code (`es/`) rather than the vocabulary's name, since a starter holds one
vocabulary. The laptop's installer (`web/scripts/install-bundle.ts`) reads it with `bundleZip.ts` and
runs `importRun.ts`, so there is one writer of the layout and one import.

> **DECISION: the database is the source of truth. Obsidian receives a generated, read-only mirror,
> and nothing reads Markdown back.** Reconciling free-form Markdown against a structured store is the
> coupling Acervo exists to escape. Markdown is never application storage.

---

## What a bundle holds

| Path | Is |
|---|---|
| `acervo.yaml` | the manifest: the bundle format (`acervo-export/1`) and the schema version of the records inside |
| `vocabularies.yaml`, `topics.yaml` | the owner's vocabularies, each naming the directory its words are in, and topics |
| `<directory>/<name>.yaml` | one document per word — exactly what the YAML editor shows, with its ids stripped |
| `audio/<directory>/<name>/clips.yaml` | the recordings, with who spoke each (on by default) |
| `media/<directory>/<name>-<sense>.webp` | the pictures (off by default) |
| `stories/<directory>/<title>/story.yaml` | a story made from these words, with its pictures (`part-1.webp`) and narration (`part-1-1.ogg`) beside it (on by default) |
| `loops/<directory>/<words>.yaml` | a loop made from these words, with its track (`<words>.mp3`) beside it (on by default) |
| `markdown/Spanish vocab - Food.md` | the Obsidian mirror, one note per vocabulary and topic |

- **A vocabulary's directory is its shown name as a slug** (`spanish/`,
  `spanish-mexico-everyday-words/`), numbered when two names make the same one, so an archive opened
  in a file browser says what is in it and two vocabularies of one language never share a directory.
  The word files say only their language, never their vocabulary: which vocabulary holds a word is
  where it was added ([`../architecture/data-model.md`](../architecture/data-model.md)), so in a bundle
  it is the directory. A word file handed over with no `vocabularies.yaml` beside it goes by its own
  language.
- **One word file is the article document** that `yaml.ts` writes, so there is no second format and no
  second parser. Attestation ids stay, because `sourceAttestationId` is a real reference between two
  records in the same file; import re-mints them.
- **A word file is named after its latinised lemma** — accents stripped, Cyrillic transliterated, a
  script with no Latin form falling back to the reading (pinyin), and one with neither keeping the
  lemma in its own script (`korean/약하다.yaml`, `arabic/سعيد.yaml`) — because a directory of ids, or of
  `word-1` … `word-516`, is a directory nobody can read, and the lemma rather than the headword, or
  half a Spanish vocabulary files under `el-` and `la-`. One file per word also means that, kept in git, `git log` of one file is the whole
  edit history of that word.
- **Pictures are off by default.** A bundle is a text archive you can read, and pictures are
  regenerable; what must not be lost is the brief that produced one, and that is in the word file
  either way. **Recordings are on**: a clip is a few kilobytes, and a voice listened to for a month is
  worth keeping. The bytes of either come from the device where it has them and from the server where
  it does not.
- **Stories are on, though each is megabytes.** A story's text was written at temperature 1.0, so the
  same story cannot be asked for twice: it is curation, like a word, and not regenerable, like a
  picture. So a story travels whole — its text, each part's picture and each passage read aloud, one
  file each as the reader plays them ([`stories.md`](stories.md)) — under a directory named after its
  title, in its vocabulary's. `story.yaml` uses the records' own field names with no ids and no
  server paths; a part names its picture and passages by file, and a story names its words by the
  path of their word files (`spanish/picar.yaml`), which is how an import finds them again. A word
  the bundle does not carry, deleted after the story was written, is `word: null`. A story never
  written has nothing to carry and is left out; one partly drawn or read carries what it has.
- **Loops are on too**, at four or five megabytes each. A render took minutes and the owner's voice
  allowance, a radio lesson's or a story's lines were written once by a model, and a bundle must
  play on a server that has no loop generator or none of its samples — the starters are installed on
  such servers. So a loop travels as its records and **its track, exactly as rendered**, never
  rendered again: `<words>.yaml` beside `<words>.mp3`, named after its first three words as its title
  is ([`loops.md`](loops.md) §2.9). The file uses the records' own field names with no ids and no
  server paths; an item names its word by its word file, as a story does, and a line names its word
  by the item's place in the list. It also carries **what the writer wrote** (`script`), which the
  server keeps for New music and no device holds, so an export reads it from the server first
  (`GET /loops/{id}/script`); New music on an imported loop then says the same lines and asks no
  writer. A loop never rendered has nothing to carry and is left out, and so is one whose script or
  track could not be read.
- **Left out on purpose**: study state (review history is not vocabulary, and is backed up with the
  Anki collection), kept music (a favourite is the owner's taste, not part of a loop), and photos (a
  word file drops `photoRef` and `photoRegion`, and the panel says so).

**Export is built from the replica**, so it works offline like every other read.

## The Obsidian mirror

Deliberately terse: a heading, one gloss line, and only the sentences worth keeping. Its value is that
it can be *scanned*; the article is where a word is actually read. Every sense, the notes and every
generated example are left out, so do not enrich it.

- **Which sentence is kept needs no new field**: provenance is already modelled, so an example stays
  when its origin is the owner's own — `attestation` for one they met, `manual` for one they wrote —
  and is dropped when a model produced it.
- **Notes are named `Spanish vocab - Food.md`**, after the vocabulary as the switcher names it: the
  vocabulary is in the name and not only the directory, because Obsidian is searched by note name and
  two vocabularies with a Technology topic would otherwise be two notes called Technology. A word is filed under each of its topics, an unfiled one
  under `Misc` and one still waiting under `Inbox`, as the rail does.

```
##### **la balsa** 🛶
*raft*
> Alquilamos una **balsa** para cruzar el río. - We rented a **raft** to cross the river.
```

## Import

**Import is one write.** The device reads the bundle — every word through `parseArticle` — and makes
every decision an import makes into **one plan** (`importPlan` in `transfer.ts`): the new vocabularies
and topics as records; one parsed document per word, its lexeme, sense, example and attestation ids
minted on the device and listed as `minted`, so the rest of the plan can name them; and every picture,
recording, story file and track by its path in the zip. The server builds the records, with the code
every save uses, so there is no second copy of that in TypeScript to keep in step. Then
(`importRun.ts`, shared by Settings ▸ Data ▸ Import and the laptop's installer):

1. **Upload, once.** `PUT /imports` with the zip itself as the body — the file the person picked, never
   re-zipped — streamed to a file beside the media; the panel shows *Uploading n%*, and Stop abandons
   it. A plan that names no file, such as a lone word file, skips this. A file name that is
   valid UTF-8 is read as UTF-8 on both sides even when the zip does not say it is, as a Mac's own archiver does
   not: Safari unpacks a downloaded bundle, and its folder has to be compressed again.
2. **Apply, in one step.** `POST /imports/{id}` with the plan; the panel says *Adding the words…*. The
   server builds each word's records with `articles.article_changes`, checks every file the plan names
   (a picture is decoded before it is believed, audio must read as audio, a narration's passages must
   join back to their text), writes the files under their digest names and merges every record in
   **one transaction** (`services/bundle_import.py`). **An import lands whole or not at all**: if
   anything fails, the files it wrote are removed, nothing is stored, and the panel names why. The
   server never parses YAML or a bundle's layout; it reads files at the paths it is given.
3. **One pull** brings everything it wrote into the replica.

While it is being written — half a minute for a starter on a small server — every read goes on, jobs
wait for it, and anything else the owner saves is refused after five seconds with "An import is being
written, so nothing else can be saved yet. Try again in a moment."
([`../architecture/server.md`](../architecture/server.md), "Storage"). An import that meets another
write waits for it.

So it is online-only and fails loudly, like every write. Each upload, each import and each rollback is
an activity line with its sentence and timing, and an upload a stopped server left waiting is removed
when it starts.

> **DECISION: an import spends nothing, and nothing it brings in is ever generated for by itself.**
> Someone trying Acervo imports a vocabulary before anything else; an app that then spent their
> provider's money filling it in would be the worst first hour possible. So an import's merge queues
> **no job** — no enrichment, no clip search, no picture, no
> recording, no music — and the only provider calls an imported word ever causes are ones the owner
> asks for by hand. Nothing has to mark the imported meanings: the job a later save queues names only
> the meanings that save created ([`../architecture/jobs.md`](../architecture/jobs.md)), so adding a
> meaning of your own to an imported word fills in that meaning alone, without even recording the
> headword. Drawing any of the others is the per-sense *Add a picture*.

- **A starter vocabulary is chosen here like any bundle**, once downloaded from the list in Settings ▸
  Vocabularies ([`starter-vocabularies.md`](starter-vocabularies.md), "Reaching them from the app").
- **The owner chooses, per vocabulary in the bundle, where it goes**: *Add as a new vocabulary*, under
  the name typed inside that option — the bundle's own to begin with — last in the owner's order; or
  *Add to* one of their vocabularies of the same language, which keeps its own name and drops the
  bundle's. Both are offered whenever they keep that language, and a new vocabulary is the default, so
  a starter arrives beside the owner's own words rather than inside them. A new vocabulary may not take
  a name another one shows — one kept, or another the same import adds — and Import waits until the
  name is changed or the other option is chosen (`targetProblems` in `transfer.ts`, which the run
  itself also refuses, so the laptop's installer is held to it too: there `--name NAME` renames and
  `--into NAME` adds to the account's vocabulary of that name).
- **A word already held in the vocabulary it goes into is skipped**, never merged or overwritten: an import must not cost curation done
  after the export. A headword is not a word: *watch* the noun and *watch* the verb, or two verbs written
  是, are homographs, and each word held accounts for one in the bundle — one of its part of speech
  first, else any of that headword, since the owner may have corrected it. The report lists the skipped words with that vocabulary's name, and counts the
  new vocabularies it added. "Held" is asked of the replica once, when the plan is built, and **one
  import runs at a time in a window**: a run outlives the Settings window that started it, and the
  replicated collections carry no uniqueness constraint
  ([`../architecture/data-model.md`](../architecture/data-model.md)), so two runs deciding from the same
  replica would each add every word. A second run is refused, naming the one still going.
- **The window keeps its import, not the panel.** Switching page or closing Settings unmounts the panel,
  and a panel shown again must still say *Uploading* with Stop, *Adding the words…*, or the report, not
  an empty picker that reads as though the import had finished; the report stays until *Import another
  file*. A run that ends while no panel shows it says so in a notice: "Import finished: 517 words added
  to 🇯🇵 Japanese · Everyday words.", or why nothing was added.
- **Every id is re-minted**, so a bundle depends on no account and can be handed to someone else.
- **A word waiting in the Inbox is filed on the way in.** A bundle is chosen from a picker and applied
  on a button press, so nothing in it arrived unattended; `aside` is curation the owner did and is
  kept as it is. A bundle from before version 22 says `learned`, `retired` or `suppressed`, three
  ways of putting a word out of the way, and each is read as `aside`.
- **A picture from a bundle is already a master**, so the server stores it byte for byte rather than
  encoding it again ([`../architecture/performance.md`](../architecture/performance.md)).
- **Stories come after the words they were made from**, each found by its word file among the words
  the plan adds or the owner's own copy of one skipped as already held, and arrive with the rest of
  the import (`services/story_import.py` builds the rows). Half a story would read as one that failed
  to draw, and Try again would then spend money finishing it; the import's one transaction is what
  rules that out.
- **A story the vocabulary already holds** — the same title, told in the same words — **is skipped**,
  so a bundle imported twice adds its stories once. Its narration is always put back, whatever
  *Restore pronunciations* says: that switch is for word clips, recorded again for a few kilobytes
  each, and a story is read in one voice across parts. A part whose passages no longer join back to
  its text — the file was edited — arrives without narration, as a stale clip is left out; a part
  whose picture is missing arrives undrawn.
- **Loops come after the stories**, their words found the same way, and arrive with the rest: the
  loop, its words and its lines, its script kept after them (`services/loop_import.py`), with no call
  to the generator or a model, so it needs no generator. The track is stored byte for byte under the
  name a render gives it ([`loops.md`](loops.md) §2.11). **A loop the vocabulary already holds** — the
  same format and music saying the same words in order — is skipped. Unlike a story's, every word of a
  loop must arrive: its lines belong to its words and the track says them all, so a loop missing one,
  or whose track the bundle lacks, is left out, naming why, and the report lists it.

**Import is what carries the owner's words across a rebuilt database**: export, rebuild, import.

**An old bundle is adapted in one place.** An exported bundle is a file that has left the application
and outlived the schema it was written under — the reason the export exists at all. So
`upgradeBundle` in `transfer.ts` applies easy adaptations to the text before `parseArticle` reads it:
a renamed field, a new field with a sensible default, an enum value that maps cleanly (a vocabulary
that names no directory is the one whose words are under its language's code, since a bundle once
held at most one per language). Anything harder
is refused, naming both versions. It is the one place in the application that knows an earlier schema
existed, and it must not grow into a second pipeline.

## Backup to git

**The server pushes each owner's words and pictures to a repository of theirs, every night something
changed.** It is the copy that leaves the machine, and the only automatic one: a bundle is written
when somebody asks for it, and the snapshots sit on the same disks as the database
([`../architecture/durability.md`](../architecture/durability.md)). The code is
`services/backup.py`; Settings ▸ Data ▸ Back up to git is `BackupPanel.tsx`.

| Path | Is |
|---|---|
| `acervo-backup.json` | the tree's format (`1`) and the schema version of the records |
| `<language>/<lemma>.<lexeme id>.json` | one word: the lexeme, and its senses, examples, attestations, picture prompts, pronunciations and study states |
| `loops/<id>.json`, `stories/<id>.json` | a loop with its items and cues; a story with its parts and words |
| `vocabularies.json`, `topics.json`, `beds.json`, `plays.json` | the rest, one file per collection |
| `pictures/<name>` | every picture a live word or story names |
| `README.md` | what the tree is |

- **JSON, written by the server, and not the bundle's YAML.** Only the device can write the YAML
  (`yaml.ts` is the one place it is understood), and the server would need a second writer or a
  second runtime to produce it. The records are the wire projection a device pulls, sorted by id with
  sorted keys, so a diff shows what changed and nothing else. Nothing in the application reads it
  back: a restore from it is a one-off script, written when it is needed.
- **The tree is regenerated whole and committed on top of the remote's head.** A run fetches the
  branch (`--depth=1`), rewrites the working copy, and commits only if `git add --all` staged
  something, with a message that counts what changed ("Backup: words: 2 added, 3 changed; picture:
  1 added"). So a run never merges, a lost working copy costs one shallow fetch, and a commit whose
  push failed is simply made again next time. One file per word makes `git log --follow -- <file>`
  that word's whole history. Deleted records are left out of the tree; the history holds them.
- **Pictures go in; recordings do not.** Picture names carry a digest of their bytes, so git stores
  each once. The owner's 2,885 pictures were 0.66 GB, well inside what a hosted repository takes.
  Recordings, loop tracks and story narration are left out, so the repository stays small enough to
  host anywhere.
- **No commit when nothing changed, and no heartbeat commit.** The last run is in Settings ▸ Data
  ("Backed up …", "Up to date, checked …", or the failure's sentence), as a `backup committed`,
  `backup unchanged` or `backup failed` line in the activity log, and as the step's state in
  Activity. A stopped backup shows there, not as a gap in the repository's history.
- **When.** A step of the nightly run, after the corpus update, with its own switch in Settings ▸
  Activity; a night is not queued for it until a repository is set. Back up now is a `backup` job.
- **The token.** An HTTPS address and a token pasted in Settings: for GitHub, a fine-grained token
  with *Contents: read and write* on that one repository. It is checked with `git ls-remote` before it
  is kept, then kept beside the database in `backup.secrets.json` (mode 600, per account), like the
  providers' keys, and never sent back but for its first and last four characters. git reads it
  from the child's environment through an inline credential helper, so it is never on a command line,
  in a URL, in the working copy's configuration or in a log. The GitHub API that the rumbo app uses
  was ruled out: content writes are limited to a few hundred an hour, so the first upload of ~5,000
  files would take most of a day, while `git push` sends everything in one go.

