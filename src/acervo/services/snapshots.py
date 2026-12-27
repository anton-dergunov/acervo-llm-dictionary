"""Snapshots of the database: when one is taken, what it is called, and how many are kept.

The vocabulary is the one thing here that cannot be regenerated, so the server copies its database
on its own, with no host scheduler to configure (`docs/architecture/durability.md`):

- `daily`: the runner's tick takes one a day (`work/snapshots.py`);
- `start`: the served application takes one as it starts, which is what makes a deploy's backup: the
  database is copied before the new version has changed anything;
- `manual`: `admin snapshots take`;
- `account-delete`: taken by `admin accounts delete` before it removes anything;
- `before-restore`: the database a restore replaced (`restore`), so a wrong restore is undone by
  restoring this one;
- `before-update`: the database as an earlier version left it, before it is converted to this one's
  schema (`services/conversion.py`).

A daily or a start snapshot is skipped when the vocabulary is what the newest snapshot of the same
kind already holds. Each series then holds only states that differ, so two weeks of dailies are two
weeks of edits however long the owner was away. Manual and account-delete snapshots are always
taken, because somebody asked for that copy, and so are the copies a restore and a conversion leave.

Copying and removing a file is `repository/snapshots.py`'s; this decides.
"""

from __future__ import annotations

import difflib
import re
import socket
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from acervo import activity
from acervo.repository import conversion
from acervo.repository import snapshots as copies
from acervo.settings import Settings

DAILY = "daily"
START = "start"
MANUAL = "manual"
ACCOUNT_DELETE = "account-delete"
BEFORE_RESTORE = "before-restore"
BEFORE_UPDATE = "before-update"
REASONS = (DAILY, START, MANUAL, ACCOUNT_DELETE, BEFORE_RESTORE, BEFORE_UPDATE)
# Somebody asked for each of these, so retention never removes one.
ASKED_FOR = (MANUAL, ACCOUNT_DELETE, BEFORE_RESTORE)

KEEP_DAILY = 14
KEEP_MONTHLY = 12
KEEP_START = 5
KEEP_BEFORE_UPDATE = 5

_NAME = re.compile(
    r"^acervo-(?P<stamp>\d{8}T\d{6}Z)(?:-(?P<suffix>\d+))?-(?P<reason>"
    + "|".join(re.escape(reason) for reason in REASONS)
    + r")\.db$"
)


class SnapshotFailed(RuntimeError):
    """The copy could not be made. The message is the sentence the log and the command show."""


@dataclass(frozen=True)
class Snapshot:
    path: Path
    taken: datetime
    reason: str
    # Two in the same second are told apart by a suffix, which orders them after the first.
    order: int = 1

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def size(self) -> int:
        try:
            return self.path.stat().st_size
        except OSError:
            return 0


def _parsed(path: Path) -> Snapshot | None:
    found = _NAME.match(path.name)
    if found is None:
        return None
    taken = datetime.strptime(found["stamp"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return Snapshot(path, taken, found["reason"], int(found["suffix"] or 1))


def listed(settings: Settings) -> list[Snapshot]:
    """Every snapshot in the directory, oldest first. Anything else there is left alone."""
    root = Path(settings.snapshots_path)
    if not root.is_dir():
        return []
    found = [one for path in root.iterdir() if path.is_file() and (one := _parsed(path))]
    return sorted(found, key=lambda one: (one.taken, one.order))


def _destination(root: Path, reason: str, now: datetime) -> Path:
    """The name to the second, deduplicated the way `install.sh` names its backups: a suffix keeps the
    order lexicographic."""
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = root / f"acervo-{stamp}-{reason}.db"
    suffix = 1
    while candidate.exists():
        suffix += 1
        candidate = root / f"acervo-{stamp}-{suffix}-{reason}.db"
    return candidate


def unchanged_since(settings: Settings, reason: str) -> Snapshot | None:
    """The newest snapshot of this kind, when the vocabulary is still what it holds; else None.

    A snapshot that cannot be read counts as different, so a damaged file is never the reason a
    new one is not taken.
    """
    same_kind = [one for one in listed(settings) if one.reason == reason]
    if not same_kind:
        return None
    newest = same_kind[-1]
    try:
        held = copies.mark_of(newest.path)
    except sqlite3.Error:
        return None
    return newest if held == copies.live_mark() else None


def take(settings: Settings, reason: str, *, now: datetime | None = None,
         only_if_changed: bool = False) -> Snapshot | None:
    """Copy the database now. None when `only_if_changed` and nothing has changed.

    Raises `SnapshotFailed` with the sentence the activity log carries.
    """
    if reason not in REASONS:
        raise ValueError(f"A snapshot is taken for one of {', '.join(REASONS)}, not {reason!r}.")
    if only_if_changed and unchanged_since(settings, reason) is not None:
        return None
    now = now or datetime.now(timezone.utc)
    root = Path(settings.snapshots_path)
    started = time.monotonic()
    try:
        root.mkdir(parents=True, exist_ok=True)
        destination = _destination(root, reason, now)
        size = copies.write_copy(destination)
    except (OSError, sqlite3.Error) as failure:
        sentence = f"The database could not be copied into {root}: {failure}"
        activity.note("snapshot failed", failed=True, reason=reason, error=sentence)
        raise SnapshotFailed(sentence) from failure
    activity.note("snapshot taken", name=destination.name, reason=reason, bytes=size,
                  seconds=round(time.monotonic() - started, 2))
    prune_quietly(settings)
    return _parsed(destination) or Snapshot(destination, now, reason)


def _copy_unopened(settings: Settings, reason: str, now: datetime) -> Snapshot:
    """Copy a database this process is not serving, so not through its engine."""
    destination = _destination(Path(settings.snapshots_path), reason, now)
    size = copies.copy_file(Path(settings.database_path), destination)
    activity.note("snapshot taken", name=destination.name, reason=reason, bytes=size)
    return _parsed(destination) or Snapshot(destination, now, reason)


def before_update(settings: Settings, *, now: datetime | None = None) -> Snapshot:
    """The database as an earlier version left it, copied before it is converted. Raises
    `SnapshotFailed`, and then nothing may be converted."""
    try:
        return _copy_unopened(settings, BEFORE_UPDATE, now or datetime.now(timezone.utc))
    except (OSError, sqlite3.Error) as failure:
        sentence = (f"The database could not be copied into {settings.snapshots_path}, so it was not "
                    f"converted: {failure}")
        activity.note("snapshot failed", failed=True, reason=BEFORE_UPDATE, error=sentence)
        raise SnapshotFailed(sentence) from failure


def discard(snapshot: Snapshot, reason: str) -> None:
    copies.discard(snapshot.path, reason)


def kept(snapshots: list[Snapshot]) -> set[Path]:
    """Which snapshots retention keeps.

    Daily: the newest fourteen, and the first of each of the twelve newest months that have one.
    Start and before-update: the newest five. Manual, account-delete and before-restore: every one,
    because somebody asked for each.
    """
    keep: set[Path] = set()
    dailies = [one for one in snapshots if one.reason == DAILY]
    keep.update(one.path for one in dailies[-KEEP_DAILY:])
    first_of_month: dict[str, Snapshot] = {}
    for one in dailies:
        first_of_month.setdefault(one.taken.strftime("%Y-%m"), one)
    for month in sorted(first_of_month, reverse=True)[:KEEP_MONTHLY]:
        keep.add(first_of_month[month].path)
    starts = [one for one in snapshots if one.reason == START]
    keep.update(one.path for one in starts[-KEEP_START:])
    updates = [one for one in snapshots if one.reason == BEFORE_UPDATE]
    keep.update(one.path for one in updates[-KEEP_BEFORE_UPDATE:])
    keep.update(one.path for one in snapshots if one.reason in ASKED_FOR)
    return keep


def prune(settings: Settings) -> int:
    """Remove what retention does not keep. How many went."""
    found = listed(settings)
    keep = kept(found)
    gone = 0
    for one in found:
        if one.path not in keep:
            copies.discard(one.path, "pruned")
            gone += 1
    return gone


def prune_quietly(settings: Settings) -> None:
    """After a copy is made: an old one that would not go is a line, not a failed snapshot."""
    try:
        prune(settings)
    except OSError as failure:
        activity.note("snapshot prune failed", failed=True, error=str(failure))


def at_start(settings: Settings) -> None:
    """The start snapshot. A failure is a line in the activity log, never a server that will not
    start: the vocabulary is still served, and `admin log --failed` says the copy was not made."""
    try:
        if take(settings, START, only_if_changed=True) is None:
            note_unchanged(settings, START)
    except SnapshotFailed:
        pass  # its line is written
    except Exception as failure:  # noqa: BLE001 - nothing here may stop the server starting
        activity.note("snapshot failed", failed=True, reason=START,
                      error=f"The start snapshot was not taken: {failure}")


def note_unchanged(settings: Settings, reason: str) -> None:
    """The line a skipped snapshot leaves, so a quiet series is told apart from a broken one."""
    same_kind = [one for one in listed(settings) if one.reason == reason]
    activity.note("snapshot unchanged", reason=reason,
                  since=same_kind[-1].name if same_kind else "")


# ── restoring ──────────────────────────────────────────────────────────────

# The served application's port inside the container. Something listening there means the restore
# was run with `docker exec` in the running server, beside a process that holds the database open.
SERVER_ADDRESS = ("127.0.0.1", 8000)


class RestoreRefused(RuntimeError):
    """Nothing was changed. The message is the sentence the log and the command show."""


@dataclass(frozen=True)
class Restored:
    snapshot: Snapshot
    replaced: Snapshot | None  # the copy of the database it replaced; None when there was none
    accounts: int  # how many accounts were given a new dataset identity


def _server_answers(address: tuple[str, int]) -> bool:
    try:
        with socket.create_connection(address, timeout=2):
            return True
    except OSError:
        return False


def _refuse(name: str, sentence: str) -> RestoreRefused:
    activity.note("snapshot restore failed", failed=True, name=name, error=sentence)
    return RestoreRefused(sentence)


def _named(settings: Settings, name: str) -> Snapshot:
    found = listed(settings)
    for one in found:
        if one.name == name:
            return one
    names = [one.name for one in found]
    near = difflib.get_close_matches(name, names, n=3, cutoff=0.6) or names[-3:]
    hint = f" The nearest: {', '.join(near)}." if near else " There are none."
    raise _refuse(name, f"There is no snapshot called {name} in {settings.snapshots_path}.{hint}")


def restore(settings: Settings, name: str, *, now: datetime | None = None,
            server_address: tuple[str, int] = SERVER_ADDRESS) -> Restored:
    """Put the snapshot called `name` in place of the database, under a new dataset identity.

    Run beside a stopped server (`./deploy.sh --restore-snapshot NAME`). The database it replaces is
    kept as a `before-restore` snapshot first, and nothing changes if that copy cannot be made.
    Raises `RestoreRefused` with the sentence the activity log carries.
    """
    snapshot = _named(settings, name)
    if _server_answers(server_address):
        raise _refuse(name, "The server is running, and a database cannot be replaced under it. "
                            f"Restore with ./deploy.sh --restore-snapshot {name}, which stops it first.")
    expected = copies.expected_revision()
    try:
        held = copies.schema_revision_of(snapshot.path)
    except sqlite3.Error as failure:
        raise _refuse(name, f"{name} could not be read as a database: {failure}") from failure
    # One an earlier version took is converted by the server that starts next.
    if held != expected and not conversion.onward(held):
        raise _refuse(name, f"{name} was taken under schema revision {held or 'none'}, and this "
                            f"server, which expects {expected}, does not know it. Choose another "
                            "snapshot, or deploy the version that took this one.")
    live = Path(settings.database_path)
    now = now or datetime.now(timezone.utc)
    replaced: Snapshot | None = None
    if live.is_file():
        try:
            replaced = _copy_unopened(settings, BEFORE_RESTORE, now)
        except (OSError, sqlite3.Error) as failure:
            raise _refuse(name, "The database being replaced could not be copied into "
                                f"{settings.snapshots_path}, so nothing was restored: {failure}") from failure
    try:
        accounts = copies.put_in_place(snapshot.path, live)
    except (OSError, sqlite3.Error) as failure:
        kept_note = f" The database it was replacing is kept as {replaced.name}." if replaced else ""
        raise _refuse(name, f"{name} could not be put in place: {failure}.{kept_note}") from failure
    activity.note("snapshot restored", name=name, replaced=replaced.name if replaced else "",
                  accounts=accounts)
    return Restored(snapshot, replaced, accounts)
