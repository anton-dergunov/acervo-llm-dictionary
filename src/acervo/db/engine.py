"""The engine, and the five connection settings each of which is silently wrong if omitted."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, event

READ = "acervo_read"
"""The execution option that marks a connection as a read: `repository.session.reading` sets it."""

BUSY_TIMEOUT_MS = 5000
"""How long SQLite waits for the write lock before it refuses. What a refusal means — tell the person,
or ask again — is `repository.session.transaction`'s decision."""


def create_database_engine(path: Path, *, echo: bool = False) -> Engine:
    """An engine for the Acervo core, configured the way SQLite has to be configured for this load."""
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite+pysqlite:///{path}",
        echo=echo,
        # FastAPI runs synchronous endpoints in a thread pool, so a connection is not bound to the
        # thread that opened it.
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _configure(dbapi_connection, _record):  # pragma: no cover - exercised by every test
        # Hand transaction control to us. Left alone, pysqlite emits its own BEGIN at a moment of its
        # choosing, and the `begin` listener below would never get to say which kind.
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        # Readers do not block the writer.
        cursor.execute("PRAGMA journal_mode=WAL")
        # WAL's companion; FULL buys an fsync per commit for nothing at this write rate.
        cursor.execute("PRAGMA synchronous=NORMAL")
        # Ordinary contention.
        cursor.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
        # Defaults off, and is per-connection. Without this every foreign key in the schema is
        # decorative.
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    @event.listens_for(engine, "begin")
    def _begin(connection):  # pragma: no cover - exercised by every request
        # A read opens a deferred transaction: under WAL it takes no lock the writer wants, so it
        # never waits behind a write (an import holds one for half a minute), and every statement in
        # it sees the same snapshot. SQLAlchemy fires this event even for an AUTOCOMMIT connection,
        # so the mark is what tells a read apart.
        if connection.get_execution_options().get(READ):
            connection.exec_driver_sql("BEGIN")
            return
        # Under WAL a deferred transaction that reads and then writes fails its lock upgrade with
        # SQLITE_BUSY *immediately* — the busy handler is not invoked for an upgrade, so
        # `busy_timeout` does not save you. The revision counter reads-then-writes on every single
        # write, so this is not a corner case.
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    return engine
