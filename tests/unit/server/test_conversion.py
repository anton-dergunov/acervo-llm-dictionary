"""Opening a database an earlier version wrote: converted whole after a copy is kept, or left alone.

The steps here are invented, and start from today's schema with something taken out of it, so none of
this depends on which real ones exist.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from acervo.api.app import create_app
from acervo.db import steps
from acervo.db.bootstrap import SchemaOutOfDate, head_revision
from acervo.repository import conversion as running
from acervo.services import conversion, snapshots
from test_steps import written

OLDEST, OLDER = "bootstrap_oldest", "bootstrap_older"


def step(start: str, end: str, *statements: str) -> SimpleNamespace:
    def convert(connection):
        for statement in statements:
            connection.execute(text(statement))

    return SimpleNamespace(FROM_REVISION=start, TO_REVISION=end, convert=convert)


ADD_STARRED = "ALTER TABLE loops ADD COLUMN starred BOOLEAN NOT NULL DEFAULT 0"
RENAME_GLOSS = "ALTER TABLE lexemes RENAME COLUMN gloss TO short_gloss"


@pytest.fixture
def older(server, monkeypatch):
    """The server's database, two schema changes behind, and the two steps that bring it here."""
    path = Path(server.settings.database_path)
    path.unlink()
    written(path)
    # The file is the first release's: the real steps make it today's before the invented ones begin.
    running.run(path, steps.every())
    change(path, "ALTER TABLE loops DROP COLUMN starred",
           "ALTER TABLE lexemes RENAME COLUMN short_gloss TO gloss",
           f"UPDATE alembic_version SET version_num = '{OLDEST}'")
    use(monkeypatch, step(OLDEST, OLDER, ADD_STARRED), step(OLDER, head_revision(), RENAME_GLOSS))
    return server


def use(monkeypatch, *chain: SimpleNamespace) -> None:
    monkeypatch.setattr(steps, "every", lambda: list(chain))


def change(path: Path, *statements: str) -> None:
    connection = sqlite3.connect(path)
    for statement in statements:
        connection.execute(statement)
    connection.commit()
    connection.close()


def held(path: Path) -> list[str]:
    connection = sqlite3.connect(path)
    try:
        return list(connection.iterdump())
    finally:
        connection.close()


def one(path: Path, query: str):
    connection = sqlite3.connect(path)
    try:
        return connection.execute(query).fetchone()[0]
    finally:
        connection.close()


def kept(server) -> list[snapshots.Snapshot]:
    return [found for found in snapshots.listed(server.settings) if found.reason == snapshots.BEFORE_UPDATE]


def test_the_server_converts_an_older_database_as_it_starts_and_keeps_it_as_it_was(older, caplog):
    path = Path(older.settings.database_path)
    before = held(path)
    with caplog.at_level(logging.INFO, logger="acervo.activity"):
        create_app(older.settings)

    assert one(path, "SELECT version_num FROM alembic_version") == head_revision()
    assert one(path, "SELECT short_gloss FROM lexemes") == "to chop"
    [copy] = kept(older)
    assert held(copy.path) == before, "the copy is the database before anything touched it"
    [line] = [record.getMessage() for record in caplog.records if "database converted" in record.getMessage()]
    assert OLDEST in line and head_revision() in line and copy.name in line and "steps=2" in line

    create_app(older.settings)
    assert len(kept(older)) == 1, "a database that is current is only opened"


def test_a_database_part_of_the_way_takes_only_the_steps_that_are_left(older):
    path = Path(older.settings.database_path)
    change(path, ADD_STARRED, f"UPDATE alembic_version SET version_num = '{OLDER}'")
    create_app(older.settings)
    assert one(path, "SELECT version_num FROM alembic_version") == head_revision()


def test_a_revision_a_change_came_back_to_goes_on_from_the_last_time_it_was_there():
    first, undone, later = step("a", "b"), step("b", "a"), step("a", "c")
    assert steps.onward("a", [first, undone, later]) == [later]
    assert steps.onward("b", [first, undone, later]) == [undone, later]
    assert steps.onward("elsewhere", [first, undone, later]) == []


@pytest.mark.parametrize("second, reason", [
    (step(OLDER, "anything", "ALTER TABLE nowhere ADD COLUMN x INTEGER"), "nowhere"),
    (step(OLDER, "anything"), "'short_gloss' is in the code but not the database"),
    (step(OLDER, "anything", RENAME_GLOSS, "CREATE TABLE scraps (id INTEGER)"), "scraps: the table is in the database"),
    (step(OLDER, "anything", RENAME_GLOSS, "DROP INDEX idx_jobs_open_enrich"), "idx_jobs_open_enrich"),
    (step(OLDER, "anything", RENAME_GLOSS, "DELETE FROM lexemes"), "rows refer to one that is not there"),
], ids=["it breaks", "it does too little", "it leaves a table", "it loses an index", "it loses rows"])
def test_a_conversion_that_goes_wrong_changes_nothing_and_says_why(older, monkeypatch, caplog, second, reason):
    path = Path(older.settings.database_path)
    before = held(path)
    use(monkeypatch, step(OLDEST, OLDER, ADD_STARRED), second)

    for _ in range(2):
        with pytest.raises(conversion.ConversionFailed, match=reason):
            create_app(older.settings)

    assert held(path) == before, "the step that worked was undone too"
    assert kept(older) == [], "nothing was changed, so there is nothing to keep a copy of"
    failed = [record for record in caplog.records if "database conversion failed" in record.getMessage()]
    assert len(failed) == 2 and all(record.levelname == "WARNING" for record in failed)
    assert reason.split("'")[-1].strip() in failed[0].getMessage()


def test_rebuilding_a_table_does_not_delete_what_refers_to_it(older, monkeypatch):
    path = Path(older.settings.database_path)
    declared = re.sub(r"\bgloss\b", "short_gloss", one(path, "SELECT sql FROM sqlite_master WHERE name = 'lexemes'"))
    indexes = [f"CREATE INDEX {name} ON lexemes {columns}" for name, columns in _indexes(path, "lexemes")]
    rebuilt = declared.replace("CREATE TABLE lexemes", "CREATE TABLE lexemes_new").replace(
        'CREATE TABLE "lexemes"', "CREATE TABLE lexemes_new")
    use(monkeypatch, step(OLDEST, head_revision(), ADD_STARRED, rebuilt,
                          "INSERT INTO lexemes_new SELECT * FROM lexemes", "DROP TABLE lexemes",
                          "ALTER TABLE lexemes_new RENAME TO lexemes", *indexes))
    create_app(older.settings)
    assert one(path, "SELECT count(*) FROM senses") == 1
    assert one(path, "SELECT count(*) FROM reviews") == 1


def _indexes(path: Path, table: str) -> list[tuple[str, str]]:
    connection = sqlite3.connect(path)
    try:
        return [(name, sql[sql.index("("):]) for name, sql in connection.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND tbl_name = ? AND sql IS NOT NULL", (table,))]
    finally:
        connection.close()


def test_nothing_is_converted_when_no_copy_of_it_can_be_kept(older, tmp_path):
    path = Path(older.settings.database_path)
    before = held(path)
    blocked = tmp_path / "a-file"
    blocked.write_text("")
    older.settings.snapshots_path = blocked / "snapshots"
    with pytest.raises(snapshots.SnapshotFailed, match="was not converted"):
        create_app(older.settings)
    assert held(path) == before


def test_a_database_no_step_starts_from_is_refused_and_left_alone(older):
    path = Path(older.settings.database_path)
    change(path, "UPDATE alembic_version SET version_num = 'bootstrap_from_the_future'")
    before = held(path)
    with pytest.raises(SchemaOutOfDate, match="bootstrap_from_the_future"):
        create_app(older.settings)
    assert held(path) == before
    assert kept(older) == []


def test_a_first_start_has_nothing_to_convert(tmp_path):
    assert running.pending(tmp_path / "missing.db") == []
    assert not (tmp_path / "missing.db").exists(), "asking does not make one"


def test_an_older_snapshot_can_be_restored_and_the_next_start_converts_it(older):
    create_app(older.settings)
    [copy] = kept(older)
    path = Path(older.settings.database_path)
    change(path, "UPDATE lexemes SET short_gloss = 'spoiled'")

    snapshots.restore(older.settings, copy.name, server_address=("127.0.0.1", 9))
    assert one(path, "SELECT version_num FROM alembic_version") == OLDEST
    create_app(older.settings)

    assert one(path, "SELECT short_gloss FROM lexemes") == "to chop"


def test_only_the_newest_copies_from_before_an_update_are_kept(older):
    taken = [snapshots.before_update(older.settings) for _ in range(7)]
    snapshots.prune(older.settings)
    assert kept(older) == taken[-5:]
