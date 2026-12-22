"""A write that meets another waits or is refused, by who is waiting on it (`docs/architecture/server.md`,
"Storage").

An import holds the write lock for half a minute. A request is told so in words after SQLite's own
wait; a job, and an import itself, wait for it. SQLite's wait is shortened here so the tests need not
sit through it.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager

import pytest
from bundle_plans import waiting, word
from graph_records import vocabulary
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from test_observability import lines, logs  # noqa: F401 - a fixture

from acervo import admin
from acervo.db import engine as database_engine
from acervo.errors import ApiError
from acervo.repository import jobs, session
from acervo.work import kinds
from acervo.work.kinds import Kind
from acervo.work.runner import Runner

IMPORTING = "An import is being written, so nothing else can be saved yet. Try again in a moment."
WRITING = "Another change is still being written, so this could not be saved. Try again in a moment."


@pytest.fixture(autouse=True)
def a_short_wait(monkeypatch):
    """Named before `server` or `database` opens its engine: the setting is read at connect."""
    monkeypatch.setattr(database_engine, "BUSY_TIMEOUT_MS", 50)


@pytest.fixture
def database(tmp_path, a_short_wait):
    engine = database_engine.create_database_engine(tmp_path / "lock.db")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE t (x INTEGER)"))
    session.use(engine)
    yield engine
    session.use(None)  # type: ignore[arg-type]
    engine.dispose()


@contextmanager
def held(doing: str = "", let_go_after: float | None = None):
    """Another thread's write, holding the lock for the block or for so many seconds."""
    taken, release = threading.Event(), threading.Event()

    def writer():
        with session.transaction(doing):
            taken.set()
            release.wait(let_go_after if let_go_after is not None else 20)

    thread = threading.Thread(target=writer)
    thread.start()
    try:
        assert taken.wait(5)
        yield
    finally:
        release.set()
        thread.join()


def insert() -> None:
    with session.transaction() as connection:
        connection.execute(text("INSERT INTO t VALUES (1)"))


def count() -> int:
    with session.reading() as connection:
        return connection.execute(text("SELECT count(*) FROM t")).scalar_one()


@pytest.mark.parametrize(("doing", "sentence"), [("An import", IMPORTING), ("", WRITING)])
def test_a_write_that_meets_another_is_refused_in_words(database, doing, sentence):
    with held(doing), pytest.raises(ApiError) as refused:
        insert()
    assert (refused.value.status, refused.value.code, refused.value.message) == (503, "database_busy", sentence)
    assert refused.value.noted["holding"] == doing
    insert()
    assert count() == 1, "the refused write left nothing, and the next one goes through"


def test_a_write_in_another_process_is_not_called_an_import(database, tmp_path):
    with held("An import"):
        pass
    other = sqlite3.connect(tmp_path / "lock.db", isolation_level=None)
    try:
        other.execute("BEGIN IMMEDIATE")
        with pytest.raises(ApiError) as refused:
            insert()
        assert refused.value.message == WRITING
    finally:
        other.close()


def test_patient_work_waits_for_the_lock(database):
    with held("An import", let_go_after=0.4):
        started = time.monotonic()
        with session.patient():
            insert()
        assert time.monotonic() - started > 0.2, "it met the other write"
    assert count() == 1


def test_patience_ends(database, monkeypatch):
    monkeypatch.setattr(session, "PATIENCE", 0.2)
    with held("An import"), session.patient(), pytest.raises(ApiError) as refused:
        insert()
    assert refused.value.message == IMPORTING
    assert refused.value.noted["waited"] >= 0.2


def test_only_the_wait_for_the_lock_is_tried_again(database):
    runs = []
    with session.patient():
        with pytest.raises(OperationalError, match="no such table"):
            with session.transaction() as connection:
                runs.append(1)
                connection.execute(text("INSERT INTO nowhere VALUES (1)"))
    assert runs == [1]
    insert()


def test_a_save_during_an_import_is_told_so_and_admin_log_shows_it(logs, server, capsys):  # noqa: F811
    with held("An import"):
        answer = server.push({"vocabularies": [vocabulary()]})
        assert server.pull().status_code == 200, "a read goes on"
    assert answer.status_code == 503
    assert answer.json()["error"] == {"code": "database_busy", "message": IMPORTING}
    lines(logs["act"])
    assert admin.main(["log", "--failed"]) == 0
    shown = [line for line in capsys.readouterr().out.splitlines() if "database_busy" in line]
    assert len(shown) == 1 and IMPORTING in shown[0] and 'holding="An import"' in shown[0]
    assert server.push({"vocabularies": [vocabulary()]}).status_code == 200


def test_a_job_waits_for_an_import_and_finishes(logs, server):  # noqa: F811
    ran = []

    def handler(context):
        context.step("only", lambda step: ran.append(step.record["name"]))

    kinds.register(Kind("test.lock", ("only",), handler))
    try:
        queued = jobs.enqueue(server.owner, "test.lock", trigger="manual")
        with held("An import", let_go_after=0.4):
            assert Runner(server.settings).run_once()
    finally:
        kinds.unregister("test.lock")
    done = server.get(f"/jobs/{queued['id']}").json()["data"]
    assert (done["state"], ran) == ("done", ["only"])
    waited = [line for line in lines(logs["act"]) if " write waited " in line]
    assert len(waited) == 1 and 'holding="An import"' in waited[0]


def test_an_import_waits_for_another_write_rather_than_lose_its_upload(server):
    server.push({"vocabularies": [vocabulary()]})
    with held("An import", let_go_after=0.4):
        answer = server.import_bundle({"words": [word("picar")]}, {"es/picar.yaml": b"unread"})
    assert answer.status_code == 200, answer.json()
    assert [row["headword"] for row in server.pull().json()["data"]["changes"]["lexemes"]] == ["picar"]
    assert waiting(server) == []
