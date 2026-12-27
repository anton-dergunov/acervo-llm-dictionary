"""Bringing a database an earlier version wrote up to this version's schema, whole or not at all.

What each change does is a step's (`db/steps/`); this runs them. When it is done, and the copy taken
first, are `services/conversion.py`'s.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

from sqlalchemy import Connection, text

from acervo.db import schemacheck, steps
from acervo.db.bootstrap import current_revision, head_revision
from acervo.db.engine import create_database_engine
from acervo.db.tables import metadata


class DidNotFit(RuntimeError):
    """The steps ran and what they left is not this version's schema. Nothing was kept."""


def onward(revision: str | None) -> list[ModuleType]:
    """The steps from `revision` to this version: none when it is this one, or one no step starts from."""
    return [] if revision == head_revision() else steps.onward(revision, steps.every())


def pending(path: Path) -> list[ModuleType]:
    """What the database at `path` needs. None for one not made yet, one that is current, and one
    this version does not know, which `bootstrap` then refuses by name."""
    if not Path(path).is_file():
        return []
    engine = create_database_engine(path)
    try:
        return onward(current_revision(engine))
    finally:
        engine.dispose()


def _broken_references(connection: Connection) -> int:
    return len(connection.exec_driver_sql("PRAGMA foreign_key_check").all())


def run(path: Path, planned: Sequence[ModuleType]) -> None:
    """Take the database at `path` through `planned`, in one transaction. Nothing else may have it open."""
    engine = create_database_engine(path)
    try:
        with engine.connect() as connection:
            # Rebuilding a table drops the old one, which would delete everything that refers to it. The
            # setting is ignored inside a transaction, so it is made on the connection beneath one.
            connection.connection.driver_connection.execute("PRAGMA foreign_keys=OFF")
            with connection.begin():
                broken = _broken_references(connection)
                for step in planned:
                    step.convert(connection)
                connection.execute(text("UPDATE alembic_version SET version_num = :head"),
                                   {"head": head_revision()})
                problems = schemacheck.compare(connection, metadata)
                if (now_broken := _broken_references(connection)) > broken:
                    problems.append(f"{now_broken - broken} rows refer to one that is not there")
                if problems:
                    raise DidNotFit("; ".join(problems))
    finally:
        engine.dispose()
