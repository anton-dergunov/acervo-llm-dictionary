"""Copies of the database: writing one, reading the mark it carries, and removing one.

The policy (when, what name, how many are kept) is `services/snapshots.py`. This module is only the
part that touches a database file, which is why it lives with the rest of the storage layer.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from sqlalchemy import select

from acervo import activity
from acervo.db import tables
from acervo.repository.session import engine, reading

Mark = tuple[tuple[str, int], ...]
"""Every account's replication sequence, as `(owner, sequence)` pairs in owner order.

Every write to a replicated record allocates its revision from its owner's sequence
(`graph.allocate_revision`), so two equal marks mean the vocabulary is the same. A new or deleted
account changes the mark too, because the pair appears or disappears.
"""


def write_copy(destination: Path) -> int:
    """Write a consistent, compacted copy of the live database to `destination`, and say its size.

    `VACUUM INTO` reads one snapshot of the database. Under WAL that read never waits for the
    writer and the writer never waits for it, so the server goes on serving while the copy is
    made. It cannot run inside a transaction, so it is sent on the raw connection, which the engine
    leaves in autocommit (`db/engine.py`). It is written beside its name and moved into place, so a
    half-written file never looks like a snapshot.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    if partial.exists():
        os.remove(partial)
    raw = engine().raw_connection()
    try:
        cursor = raw.driver_connection.cursor()
        try:
            cursor.execute("VACUUM INTO ?", (str(partial),))
        finally:
            cursor.close()
    finally:
        raw.close()
    os.replace(partial, destination)
    return destination.stat().st_size


def live_mark() -> Mark:
    with reading() as connection:
        rows = connection.execute(
            select(tables.sync_state.c.owner, tables.sync_state.c.sequence)
            .order_by(tables.sync_state.c.owner)
        ).all()
    return tuple((str(owner), int(sequence)) for owner, sequence in rows)


def mark_of(copy: Path) -> Mark:
    """The mark a snapshot carries: its own `sync_state`, read without changing the file."""
    connection = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
    try:
        rows = connection.execute("SELECT owner, sequence FROM sync_state ORDER BY owner").fetchall()
    finally:
        connection.close()
    return tuple((str(owner), int(sequence)) for owner, sequence in rows)


def discard(copy: Path, reason: str) -> None:
    """Remove a snapshot, saying which and why. A file already gone is not an error."""
    if not copy.is_file():
        return
    copy.unlink(missing_ok=True)
    activity.note("snapshot removed", name=copy.name, reason=reason)
