"""The process's engine, and the two ways to reach it."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from sqlalchemy import Connection, Engine
from sqlalchemy.exc import OperationalError

from acervo import activity
from acervo.db.bootstrap import bootstrap
from acervo.db.engine import READ, create_database_engine
from acervo.errors import ApiError

# How long patient work goes on asking for the write lock: ten times the longest write there is, an
# import on the deployed server. Past it something is wrong, and saying so beats waiting.
PATIENCE = 300.0

_engine: Engine | None = None
_patient: ContextVar[bool] = ContextVar("acervo_patient_write", default=False)
# What the transaction holding the write lock is, when it said. Only the holder sets it, so it needs
# no lock of its own; a write in another process (an admin command) leaves it empty.
_holding = ""


def use(engine: Engine) -> None:
    global _engine
    _engine = engine


def open_database(path: Path) -> Engine:
    """Create, bootstrap and install the engine this process will use."""
    engine = create_database_engine(path)
    bootstrap(engine)
    use(engine)
    return engine


def engine() -> Engine:
    if _engine is None:
        raise RuntimeError("No Acervo database is configured for this process.")
    return _engine


@contextmanager
def patient() -> Iterator[None]:
    """Inside this, a write waits for the lock as long as an import could hold it (`PATIENCE`).

    For work nobody is waiting on — a job — and for an import, whose upload would be lost. Never for
    an ordinary request: the device gives up on one after fifteen seconds and says the server could
    not be reached, and a write that landed after that would have been reported as failed.
    """
    token = _patient.set(True)
    try:
        yield
    finally:
        _patient.reset(token)


@contextmanager
def transaction(doing: str = "") -> Iterator[Connection]:
    """One write, all of it or none of it. Emits `BEGIN IMMEDIATE` through the engine listener.

    `doing` names a write long enough for others to meet ("An import"), so that one refused
    meanwhile can say what it was refused for.
    """
    global _holding
    with _writing() as connection:
        _holding = doing
        try:
            yield connection
        finally:
            # Before the commit: once the lock is let go, the name belongs to whoever takes it next.
            _holding = ""


@contextmanager
def _writing() -> Iterator[Connection]:
    """A connection holding the write lock, or the refusal that says who holds it.

    Only the begin is ever tried again, so the body of a write runs once.
    """
    started = time.monotonic()
    met = ""
    waited = False
    while True:
        with engine().connect() as connection:
            try:
                begun = connection.begin()
            except OperationalError as failure:
                if not _is_busy(failure):
                    raise
                waited = True
                met = _holding or met
                seconds = time.monotonic() - started
                if not _patient.get() or seconds >= PATIENCE:
                    raise _busy(met, seconds) from failure
                continue
            if waited:
                activity.note("write waited", seconds=time.monotonic() - started, holding=met)
            with begun:
                yield connection
            return


def _is_busy(failure: OperationalError) -> bool:
    # The low byte is the error; the rest says which kind of busy it was.
    return (getattr(failure.orig, "sqlite_errorcode", 0) & 0xFF) == sqlite3.SQLITE_BUSY


def _busy(holding: str, seconds: float) -> ApiError:
    # 503 rather than a 4xx: it passes by itself, and a device drops a waiting play on a 4xx.
    return ApiError(
        503, "database_busy",
        f"{holding} is being written, so nothing else can be saved yet. Try again in a moment."
        if holding else
        "Another change is still being written, so this could not be saved. Try again in a moment.",
        noted={"holding": holding, "waited": seconds},
    )


@contextmanager
def reading() -> Iterator[Connection]:
    """A pure read, taking no write lock, over one consistent snapshot.

    `GET /graph` is the most frequent request in the system — once every 60 seconds per visible
    client — and every authenticated request reads its account; none of them may queue behind a
    write, and an import holds one for half a minute. The `READ` mark makes the engine's `begin`
    listener open a deferred transaction instead of `BEGIN IMMEDIATE`: under WAL it never waits for
    the writer, and a pull's reads of fourteen tables all see the same moment, so a write landing
    between two of them cannot split a word from its senses. Nothing is committed: closing the
    connection ends the read.
    """
    with engine().connect().execution_options(**{READ: True}) as connection:
        yield connection
