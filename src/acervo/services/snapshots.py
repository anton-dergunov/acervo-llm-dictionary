"""Snapshots of the database: when one is taken, what it is called, and how many are kept.

The vocabulary is the one thing here that cannot be regenerated, so the server copies its database
on its own, with no host scheduler to configure (`docs/architecture/durability.md`):

- `daily`: the runner's tick takes one a day (`work/snapshots.py`);
- `start`: the served application takes one as it starts, which is what makes a deploy's backup: the
  database is copied before the new version has changed anything;
- `manual`: `admin snapshots take`;
- `account-delete`: taken by `admin accounts delete` before it removes anything.

A daily or a start snapshot is skipped when the vocabulary is what the newest snapshot of the same
kind already holds. Each series then holds only states that differ, so two weeks of dailies are two
weeks of edits however long the owner was away. Manual and account-delete snapshots are always
taken, because somebody asked for that copy.

Copying and removing a file is `repository/snapshots.py`'s; this decides.
"""

from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from acervo import activity
from acervo.repository import snapshots as copies
from acervo.settings import Settings

DAILY = "daily"
START = "start"
MANUAL = "manual"
ACCOUNT_DELETE = "account-delete"
REASONS = (DAILY, START, MANUAL, ACCOUNT_DELETE)

KEEP_DAILY = 14
KEEP_MONTHLY = 12
KEEP_START = 5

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
    try:
        prune(settings)
    except OSError as failure:
        # The copy is made; an old one that would not go is a line, not a failed snapshot.
        activity.note("snapshot prune failed", failed=True, error=str(failure))
    return _parsed(destination) or Snapshot(destination, now, reason)


def kept(snapshots: list[Snapshot]) -> set[Path]:
    """Which snapshots retention keeps.

    Daily: the newest fourteen, and the first of each of the twelve newest months that have one.
    Start: the newest five. Manual and account-delete: every one, because somebody asked for each.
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
    keep.update(one.path for one in snapshots if one.reason in (MANUAL, ACCOUNT_DELETE))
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
