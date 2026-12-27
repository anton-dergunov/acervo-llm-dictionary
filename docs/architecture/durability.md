# Durability · what protects the vocabulary

Losing this costs years of curation no amount of compute can reconstruct, so the threat model is taken
seriously — and the real threat is not a dead disk. It is **logical corruption that replicates**: a bad
change or a mis-tap removes 200 words, and by the time anyone notices every device has faithfully
agreed.

---

## Tombstones are never collected

A deleted word stays *in* the database with `deleted` set, and so do its senses, examples and
everything else under it. So an accidental deletion — even "Delete all words" — is recoverable by a
data edit: write the records again un-deleted, and the server stamps them with a higher revision, so
they beat the tombstone on every device. At ten thousand words the storage cost is nil, and it buys an
undo that survives everything. Undo after a chat edit works the same way, which is why a removed child
is tombstoned rather than erased.

**Restoring the server does not undo a deletion.** Undoing a logical delete is a data edit; restoring a
snapshot is a different procedure for a different failure. They feel identical from the outside.

## What exists

- **The replicas.** Every device holds a complete copy. Devices never push, so a replica does not
  repair a restored server — it is *evidence*: enough to see what was lost, and to write it again by
  hand. Uploading a replica as the new truth was considered and left out: a restore loses at most the
  edits since its snapshot, and the snapshots are daily.
- **Snapshots of the database, taken by the server itself** (`services/snapshots.py`). No host
  scheduler is involved, so every deployment has them without configuring anything. A snapshot is
  written with `VACUUM INTO`: a consistent, compacted copy read from the live database while it goes
  on serving (copying a live WAL database with `cp` is the classic route to a backup that looks fine
  until the day it is needed). It lands in `data/snapshots`, a mount of its own, because
  `--reset-database` removes `data/server` and a reset is when a copy is wanted most. These kinds,
  named `acervo-<UTC timestamp>-<kind>.db`:
  - **daily**, taken by a runner tick once a day (a date in `ACERVO_TIMEZONE`). The newest fourteen
    are kept, plus the first of each of the twelve newest months that have one.
  - **start**, taken as the served application starts, before the runner and the first request.
    This is what backs up a deploy, which restarts the server: the database is copied before the
    new version has done anything with it. It adds a second or two to startup and nothing to the
    deploy itself. The newest five are kept.
  - **manual**, by `admin snapshots take`; **account-delete**, by `admin accounts delete` before
    it removes anything; and **before-restore**, the database a restore replaced (below). Somebody
    asked for each, so none is ever pruned automatically.
  - **before-update**, the database as an earlier version left it, taken before the server converts it
    to a new schema ([`server.md`](server.md), "Changing the schema"). The newest five are kept.

  **A daily or start snapshot is skipped when nothing has changed** since the newest one of the same
  kind. Every write to a replicated record takes its revision from its owner's `sync_state` sequence,
  so the set of `(owner, sequence)` pairs is a mark of the vocabulary: the snapshot carries its own
  `sync_state`, and equal marks mean the same vocabulary. An account created or deleted changes the
  mark too. The mark ignores what is not the vocabulary: settings, jobs, usage counts, passwords; the
  next word edit takes a snapshot holding them anyway. Skipping is what makes fourteen dailies
  fourteen different states however long the owner was away. A skipped day still leaves one
  `snapshot unchanged` line in the activity log, so a quiet series can be told from a dead one, and a
  copy that failed is a `snapshot failed` line with its sentence (`admin log --failed`).
- **The Anki collections on every deploy.** `install.sh` copies them into `backups/<UTC timestamp>/`
  under the deployment root and keeps the ten newest. They are the least important copies here: the
  cards are made from the vocabulary, and the review state is read back into it. `--reset-database`
  also copies the database there, with the server stopped, and prints the path.
- **The export bundle.** Settings ▸ Data writes a zip of the whole vocabulary as a *different
  representation*: one YAML file per word under its language, in exactly the document the editor reads,
  plus an Obsidian mirror ([`../features/export.md`](../features/export.md)). It survives a schema bug
  that corrupts the database, and it restores without any of this software working.
- **The git backup, off the machine.** Every night something changed, the server commits each
  owner's words, as one JSON file per word, and their pictures to a repository of the owner's and
  pushes it ([`../features/export.md`](../features/export.md), "Backup to git"). It is another
  representation and a copy somewhere else, versioned by somebody else; `git log` on a word's file is
  that word's history, and `git diff` shows the day 200 words vanished.

## Restoring

**A restore must mint a new `datasetId`.** The revision sequence restarts, so a device holding an old
cursor is asking for revisions the restored database has not reached: without the guard it pulls
nothing, reports itself in sync, and shows a collection no other device can see. Because the identity
is the `sync_state` row's id, a rebuilt database gets a new one for free; a restore into an existing
database must change it deliberately.

**A restore is a command, because the `datasetId` step is the one a hand restore misses.** A snapshot
copied over `acervo.db` keeps the `sync_state` ids it was taken with, so it carries the old
`datasetId` and the guard above never fires. `./deploy.sh --restore-snapshot NAME` runs
`admin snapshots restore NAME` (`services/snapshots.py`) against the stopped server:

1. It refuses a name that is not in the snapshot directory, a snapshot from a version it does not know,
   and a server listening in its container. One an earlier version took is converted when the server
   starts.
2. It copies the database it is about to replace into a `before-restore` snapshot, and changes
   nothing if that copy fails. A wrong restore is undone by restoring that copy.
3. It puts the snapshot in place with every `sync_state` row given a new id, and the replaced
   database's write-ahead files removed. Replaying them would bring back what the restore removed.

**A new `datasetId` stops every device rather than resetting it.** Nothing is re-pushed, and a device
may hold edits made after the snapshot, so the device says so and waits. The owner compares by hand:
what a device holds beyond the snapshot can be written again, and the `before-restore` copy holds
everything the server had. Then each device replaces its copy with the server's. That manual step is
the price of online-only writes, and worth paying: it costs a step in a rare procedure and buys the
absence of merge conflicts in the everyday one.

## What is not backed up

- **Recordings, loop tracks and story narration** are in no snapshot, no deploy backup and not in
  the git backup. They are regenerable, at real cost in time and provider allowance; an export bundle
  with them is the one copy there is. Pictures are in the git backup once a repository is set, and
  otherwise in no copy either.
- **Only the git backup leaves the machine.** The snapshots, the deploy backups and the Anki
  collections sit on the same disks as the database. They protect against a mistake and a bad
  version, not against losing the server: an off-machine copy of them is the operator's, for example
  the NAS's own backup tool.
- **The corpus's index** is rebuilt from the captions whenever the service updates.
- **The caption cache and the channel catalogue are not regenerable, and no deploy backup covers
  them.** The caption cache cost bandwidth to download and cannot politely be fetched again at will;
  nothing in either repository deletes it. The channel catalogue is a mount the retrieval service
  seeded once and the owner has edited since. Their backup is the operator's
  ([`../features/spoken-clips.md`](../features/spoken-clips.md) §2.3).
