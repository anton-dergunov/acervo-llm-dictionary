"""A read never waits for the writer (`docs/architecture/server.md`, "Database").

An import holds the write lock for half a minute. A read that took it too would wait five seconds
and fail with "database is locked", and every authenticated request reads its account first.
"""

from __future__ import annotations

import threading
import time

import pytest
from sqlalchemy import event, text

from acervo.db.engine import create_database_engine
from acervo.repository import session


@pytest.fixture
def database(tmp_path):
    engine = create_database_engine(tmp_path / "lock.db")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE t (x INTEGER)"))
        connection.execute(text("INSERT INTO t VALUES (1)"))
    session.use(engine)
    yield engine
    session.use(None)  # type: ignore[arg-type]
    engine.dispose()


def statements(engine) -> list[str]:
    seen: list[str] = []
    event.listen(engine, "before_cursor_execute",
                 lambda _c, _cur, statement, *_rest: seen.append(statement))
    return seen


def test_a_read_answers_while_a_write_holds_the_lock(database):
    held, release = threading.Event(), threading.Event()

    def writer():
        with session.transaction() as connection:
            connection.execute(text("INSERT INTO t VALUES (2)"))
            held.set()
            release.wait(10)

    thread = threading.Thread(target=writer)
    thread.start()
    try:
        assert held.wait(5)
        started = time.monotonic()
        with session.reading() as connection:
            count = connection.execute(text("SELECT count(*) FROM t")).scalar_one()
        assert time.monotonic() - started < 1
        assert count == 1, "a read sees only what is committed"
    finally:
        release.set()
        thread.join()
    with session.reading() as connection:
        assert connection.execute(text("SELECT count(*) FROM t")).scalar_one() == 2


def test_a_read_opens_a_deferred_transaction_and_a_write_an_immediate_one(database):
    seen = statements(database)
    with session.reading() as connection:
        connection.execute(text("SELECT 1"))
    with session.transaction() as connection:
        connection.execute(text("SELECT 1"))
    begins = [statement for statement in seen if statement.startswith("BEGIN")]
    assert begins == ["BEGIN", "BEGIN IMMEDIATE"]


def test_one_read_sees_one_moment(database):
    """A write committed in the middle of a read is not seen by the rest of it."""
    with session.reading() as connection:
        before = connection.execute(text("SELECT count(*) FROM t")).scalar_one()
        with session.transaction() as other:
            other.execute(text("INSERT INTO t VALUES (3)"))
        assert connection.execute(text("SELECT count(*) FROM t")).scalar_one() == before
