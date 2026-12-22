# Durability · what protects the vocabulary

Losing this costs years of curation no amount of compute can reconstruct, so the threat model is taken
seriously — and the real threat is not a dead disk. It is **logical corruption that replicates**: a bad
change or a mis-tap removes 200 words, and by the time anyone notices every device has faithfully
agreed.

What is not built yet — a command that restores a snapshot, an automated off-machine export, backups
of media and the Anki collection off the machine, restore drills, and rebuilding the server from a
device — is [`../plans/backups.md`](../plans/backups.md).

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
  repair a restored server by itself — it is *evidence*: enough to see what was lost, and the copy to
  rebuild from by hand.
- **Snapshots of the database, taken by the server itself** (`services/snapshots.py`). No host
  scheduler is involved, so every deployment has them without configuring anything. A snapshot is
  written with `VACUUM INTO`: a consistent, compacted copy read from the live database while it goes
  on serving (copying a live WAL database with `cp` is the classic route to a backup that looks fine
  until the day it is needed). It lands in `data/snapshots`, a mount of its own, because
  `--reset-database` removes `data/server` and a reset is when a copy is wanted most. Four kinds,
  named `acervo-<UTC timestamp>-<kind>.db`:
  - **daily**, taken by a runner tick once a day (a date in `ACERVO_TIMEZONE`). The newest fourteen
    are kept, plus the first of each of the twelve newest months that have one.
  - **start**, taken as the served application starts, before the runner and the first request.
    This is what backs up a deploy, which restarts the server: the database is copied before the
    new version has done anything with it. It adds a second or two to startup and nothing to the
    deploy itself. The newest five are kept.
  - **manual**, by `admin snapshots take`, and **account-delete**, by `admin accounts delete` before
    it removes anything. Somebody asked for each, so neither is ever pruned automatically.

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
  and `--transition` also copy the database there, with the server stopped, and print the path.
- **The export bundle.** Settings ▸ Data writes a zip of the whole vocabulary as a *different
  representation*: one YAML file per word under its language, in exactly the document the editor reads,
  plus an Obsidian mirror ([`../features/export.md`](../features/export.md)). It survives a schema bug
  that corrupts the database, and it restores without any of this software working. One file per word
  means a git history of the tree is the complete edit history of each word.

## Restoring

**A restore must mint a new `datasetId`.** The revision sequence restarts, so a device holding an old
cursor is asking for revisions the restored database has not reached: without the guard it pulls
nothing, reports itself in sync, and shows a collection no other device can see. Because the identity
is the `sync_state` row's id, a rebuilt database gets a new one for free; a restore into an existing
database must change it deliberately.

**A new `datasetId` stops every device rather than resetting it**, because there is nothing to re-push
and discarding a replica could throw away the most complete copy left. So a restore has a manual step
by design:

1. Restore the snapshot. Every device notices and stops syncing.
2. Decide, per device, which copy is more complete — the devices are the evidence.
3. Either rebuild the server from the best replica, or accept the snapshot and let each device
   replace its copy with the server's.

That manual step is the price of online-only writes, and worth paying: it costs a step in a rare
procedure and buys the absence of merge conflicts in the everyday one.

**Restoring a snapshot is not a command yet.** A snapshot copied over `acervo.db` keeps the
`sync_state` ids it was taken with, so it carries the old `datasetId`, and the guard above never
fires: a device whose cursor is ahead of the snapshot reports itself in sync while missing records.
Until the command exists, a restore is done by hand, and the `datasetId` has to be changed with it.

## What is not backed up

- **Media** — pictures and recordings, 2–10 GB — is in no snapshot and no deploy backup. It is
  regenerable in principle, at real cost in time and provider allowance. An export bundle with
  pictures and recordings is the one copy of it there is.
- **Nothing leaves the machine.** The snapshots and deploy backups sit on the same disks as the
  database. They protect against a mistake and a bad version, not against losing the server: an
  off-machine copy of `data/snapshots` (and of `data/media`) is the operator's, for example the NAS's
  own backup tool.
- **The corpus's index** is rebuilt from the captions whenever the service updates.
- **The caption cache and the channel catalogue are not regenerable, and no deploy backup covers
  them.** The caption cache cost bandwidth to download and cannot politely be fetched again at will;
  nothing in either repository deletes it. The channel catalogue is a mount the retrieval service
  seeded once and the owner has edited since. Their backup is the operator's
  ([`../features/spoken-clips.md`](../features/spoken-clips.md) §2.3).
