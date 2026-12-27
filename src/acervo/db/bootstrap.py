"""Creating the schema, and refusing to serve one that is not this one.

Alembic defines and bootstraps the schema, and has one head. It is **not** the way forward for a
database an earlier version wrote: that is `db/steps/`, which the served application runs before it
gets here (`services/conversion.py`). What is left to refuse is a database no step starts from, and one an
admin command met before the server did.

What the stamp buys is the failure this replaces. A database predating a schema rewrite used to make
every graph route fail with an anonymous 500 that the client reported as "offline". `bootstrap`
refuses it by name instead of serving it.
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect

ALEMBIC_PATH = Path(__file__).resolve().parent / "alembic"


class SchemaOutOfDate(RuntimeError):
    """The database on disk was written under a schema this version does not serve."""


def _config(engine: Engine) -> Config:
    config = Config()
    config.set_main_option("script_location", str(ALEMBIC_PATH))
    # `env.py` runs against this rather than opening a second connection of its own.
    config.attributes["engine"] = engine
    return config


def head_revision() -> str | None:
    return ScriptDirectory(str(ALEMBIC_PATH)).get_current_head()


def current_revision(engine: Engine) -> str | None:
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def bootstrap(engine: Engine) -> None:
    """Create the schema when this database is empty; refuse it when it is somebody else's."""
    head = head_revision()
    stamped = current_revision(engine)
    if stamped == head:
        return
    if stamped is None and not inspect(engine).has_table("users"):
        command.upgrade(_config(engine), "head")
        return
    raise SchemaOutOfDate(
        f"The Acervo database is at schema revision {stamped or 'none'}, but this version expects "
        f"{head}. The server brings a database an earlier version wrote up to date as it starts, and "
        f"does not know this one: a newer version wrote it, most likely, and deploying that version "
        f"opens it. ./deploy.sh --reset-database starts an empty one instead, keeping a copy."
    )
