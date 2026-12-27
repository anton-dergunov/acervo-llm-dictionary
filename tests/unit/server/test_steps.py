"""The steps between schemas (`acervo.db.steps`): that every change to the schema came with one, and
that together they still open the words of the oldest version given out.

The first test is the one that fails when a table changes. It says what to write.
"""

from __future__ import annotations

import ast
import sqlite3
from pathlib import Path

import pytest

from acervo.db import steps
from acervo.db.bootstrap import head_revision

FIRST_RELEASE = Path(__file__).resolve().parents[2] / "fixtures" / "databases" / "desktop-0.1.0.sql"


def written(path: Path, dump: Path = FIRST_RELEASE) -> Path:
    """The database `dump` holds, as a file at `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.executescript(dump.read_text(encoding="utf-8"))
    connection.close()
    return path


def test_every_change_to_the_schema_came_with_a_step():
    at = steps.FIRST
    for step in steps.every():
        assert step.FROM_REVISION == at, (
            f"{step.__name__} starts from {step.FROM_REVISION}, but the step before it ends at {at}.")
        at = step.TO_REVISION
    assert at == head_revision(), (
        f"The schema moved from {at} to {head_revision()}, and people have words saved under the first. "
        f"Add a step from {at} to {head_revision()} in src/acervo/db/steps/, or, if the newest one is "
        "not committed yet, correct where it ends. docs/architecture/server.md, \"Changing the schema\".")


@pytest.mark.parametrize("path", sorted(Path(steps.__file__).parent.glob("[0-9]*.py")), ids=lambda path: path.stem)
def test_a_step_leans_on_nothing_that_will_change(path):
    """What it imported from Acervo would be tomorrow's, and the database it is given is yesterday's."""
    imported = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {name.name for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add("." * node.level + (node.module or ""))
    assert not [name for name in imported if name.startswith(("acervo", "."))]
    assert ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))), "what changed, and what becomes of the data"


def test_the_words_of_the_first_release_still_open(server):
    """A row in every table of 0.1.0, through every step there is, read back as a device reads it."""
    from acervo.api.app import create_app
    from acervo.repository import accounts, graph

    Path(server.settings.database_path).unlink()
    written(Path(server.settings.database_path))
    create_app(server.settings)

    owner = accounts.all_ids()[0]
    changes = graph.pull(owner, 0)["changes"]
    empty = [name for name, records in changes.items() if not records]
    assert not empty, f"nothing is left of {empty}"
    assert changes["lexemes"][0]["headword"] == "picar"
    assert changes["senses"][0]["definition"] == "Cortar en trozos pequeños."
    assert changes["examples"][0]["matchedForm"] == "Pica"
    assert changes["storyParts"][0]["text"] == "Ana pica la cebolla y llora."
