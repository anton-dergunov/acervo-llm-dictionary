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
from acervo.db.bootstrap import head_revision
from acervo.domain.ids import new_record_id
from acervo.repository import session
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


def copy_file(source: Path, destination: Path) -> int:
    """Copy a database file that this process has not opened through the engine, and say its size.

    The restore command runs beside a stopped server, so the database it replaces is read with a
    plain connection rather than the engine. `VACUUM INTO` folds in whatever the write-ahead log
    still holds, which a byte copy of the main file alone would lose.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    if partial.exists():
        os.remove(partial)
    connection = sqlite3.connect(str(source))
    try:
        connection.execute("VACUUM INTO ?", (str(partial),))
    finally:
        connection.close()
    os.replace(partial, destination)
    return destination.stat().st_size


def expected_revision() -> str | None:
    """The schema revision this release serves, which a copy must carry to be put in place."""
    return head_revision()


def schema_revision_of(copy: Path) -> str | None:
    """The schema revision a copy is stamped with, read without changing the file."""
    connection = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
    try:
        row = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    finally:
        connection.close()
    return str(row[0]) if row else None


def put_in_place(copy: Path, live: Path) -> int:
    """Make `copy` the database at `live`, under a new dataset identity for every account. Says how
    many accounts it re-keyed.

    The identity a device checks is the `sync_state` row's id (`graph._envelope`), so each row gets
    a new one: a device whose cursor counts within the old database stops rather than reporting
    itself in sync against a revision sequence the restored one has not reached
    (`docs/architecture/durability.md`, "Restoring"). The change is made in a copy beside the live
    file and moved into place, so a failure part way leaves the live database as it was. The
    write-ahead files of the database being replaced belong to it, so they go before the move.
    """
    partial = live.with_name(live.name + ".part")
    if partial.exists():
        os.remove(partial)
    source = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
    target = sqlite3.connect(str(partial))
    try:
        source.backup(target)
        ids = [row[0] for row in target.execute("SELECT id FROM sync_state").fetchall()]
        with target:
            for old in ids:
                target.execute("UPDATE sync_state SET id = ? WHERE id = ?", (new_record_id(), old))
        target.execute("PRAGMA journal_mode = DELETE")
    finally:
        target.close()
        source.close()
    # A process holding the engine (the tests' server) must reopen the file it now names.
    if session._engine is not None:
        session._engine.dispose()
    for suffix in ("-wal", "-shm"):
        live.with_name(live.name + suffix).unlink(missing_ok=True)
    os.replace(partial, live)
    return len(ids)


def discard(copy: Path, reason: str) -> None:
    """Remove a snapshot, saying which and why. A file already gone is not an error."""
    if not copy.is_file():
        return
    copy.unlink(missing_ok=True)
    activity.note("snapshot removed", name=copy.name, reason=reason)
