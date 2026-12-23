"""The one-off converter that took the "leave this meaning alone" mark out of the database.

**Delete this file together with `scripts/throwaway/remove_suppressed.py`**, once that has run. It is
tested against a database built the way the owner's is: the schema from before, holding one picture of
each kind and a failed job, stamped with the head from before.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

import schemacheck  # noqa: E402
import transition  # noqa: E402
from acervo.db.alembic.versions.bootstrap import revision as HEAD, shape_of  # noqa: E402
from acervo.db.tables import metadata  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "remove_suppressed", ROOT / "scripts" / "throwaway" / "remove_suppressed.py")
converter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(converter)

OWNER = "owner0000000001"
WORD = "lexemepicar0001"
AT = "2026-09-01T00:00:00.000Z"
SEQUENCE = 20

PICTURES = {
    "imported0000001": {"suppressed": True},
    "takenaway000001": {"suppressed": True, "prompt": "A hand.", "failure_reason": "Too many requests."},
    "takenaway000002": {"suppressed": True, "prompt": "A knife.", "attempts": 3},
    "ownpicture00001": {"suppressed": True, "image_ref": "images/x/own.webp"},
    "refused00000001": {"suppressed": True, "failure_reason": "The writer would not describe this."},
    "drawn0000000001": {"prompt": "A nose.", "image_ref": "images/x/drawn.webp", "attempts": 1},
    "failed000000001": {"prompt": "An onion.", "attempts": 1, "failure_reason": "Blocked."},
    "goneimported001": {"suppressed": True, "deleted": True},
}


def sync(revision: int, deleted: bool = False) -> dict:
    return {"deleted": deleted, "created_at": AT, "edited_at": AT, "edited_by": "device000000001",
            "revision": revision}


@pytest.fixture
def old(tmp_path) -> Path:
    path = tmp_path / "acervo.db"
    engine = create_engine(f"sqlite+pysqlite:///{path}")
    previous = converter.before()
    previous.create_all(engine)
    with engine.begin() as connection:
        def add(table: str, **row):
            connection.execute(previous.tables[table].insert().values(**row))

        add("users", id=OWNER, email="learner@account.example.com", password_hash="x", token_key="k",
            created_at=AT, updated_at=AT)
        add("sync_state", id="syncstate000001", owner=OWNER, sequence=SEQUENCE)
        add("vocabularies", id="vocabspanish001", owner=OWNER, language="es", definition_lang="es",
            gloss_langs=["en"], notes_lang="en", vocab_order=0, **sync(1))
        add("lexemes", id=WORD, owner=OWNER, vocabulary="vocabspanish001", headword="picar", lemma="picar",
            pos="verb", status="active", language="es", clips_searched_at=AT, **sync(2))
        for number, (identifier, row) in enumerate(PICTURES.items()):
            add("image_prompts", id=identifier, owner=OWNER, lexeme=WORD, style_id="", model_id="", prompt_version="",
                **{"prompt": "", **{key: value for key, value in row.items() if key != "deleted"}},
                **sync(3 + number, row.get("deleted", False)))
        for identifier, state, dismissed in (("jobfailed000001", "failed", False),
                                             ("jobdone00000001", "done", False)):
            add("jobs", id=identifier, owner=OWNER, kind="enrich", subject_kind="lexeme", subject_id=WORD,
                state=state, trigger="save", rerun=True, dismissed=dismissed, created_at=AT)
        connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
        connection.execute(text("INSERT INTO alembic_version VALUES (:stamp)"),
                           {"stamp": converter.FROM_REVISION})
    engine.dispose()
    return path


def rows(path: Path, query: str) -> list[dict]:
    engine = create_engine(f"sqlite+pysqlite:///{path}")
    with engine.connect() as connection:
        found = [dict(row) for row in connection.execute(text(query)).mappings()]
    engine.dispose()
    return found


def test_the_revision_it_converts_from_is_todays_schema_without_the_change():
    """What makes `FROM_REVISION` the right one: the digest of exactly the schema it expects."""
    assert converter.FROM_REVISION == f"bootstrap_{hashlib.sha256(shape_of(converter.before()).encode()).hexdigest()[:12]}"


def test_each_kind_of_picture_row_keeps_what_it_says(old: Path) -> None:
    assert converter.main(["--database", str(old)]) == 0
    engine = create_engine(f"sqlite+pysqlite:///{old}")
    assert schemacheck.compare(engine, metadata, sorted(metadata.tables)) == []
    assert schemacheck.stamped(engine) == HEAD
    engine.dispose()

    held = {row["id"]: row for row in rows(old, "SELECT * FROM image_prompts")}
    assert set(held) == set(PICTURES)
    assert {name for name, row in held.items() if row["deleted"]} == {"imported0000001", "goneimported001"}
    first, second = held["takenaway000001"], held["takenaway000002"]
    assert (first["prompt"], first["failure_reason"], first["attempts"]) == ("A hand.", "", 1)
    assert (second["prompt"], second["failure_reason"], second["attempts"]) == ("A knife.", "", 3)
    assert held["ownpicture00001"]["image_ref"] == "images/x/own.webp"
    assert held["refused00000001"]["failure_reason"] == "The writer would not describe this."
    assert (held["failed000000001"]["failure_reason"], held["failed000000001"]["attempts"]) == ("Blocked.", 1)

    # What changed is newer than anything the owner held; what did not keeps its place.
    changed = {name: row["revision"] for name, row in held.items() if row["revision"] > SEQUENCE}
    assert changed == {"imported0000001": 21, "takenaway000001": 22, "takenaway000002": 23}
    assert [row["sequence"] for row in rows(old, "SELECT sequence FROM sync_state")] == [23]


def test_a_failed_job_that_names_no_meanings_is_dismissed_and_its_word_named(old: Path, capsys) -> None:
    assert converter.main(["--database", str(old)]) == 0
    assert "Words with a failed fill-in, dismissed: 1: picar" in capsys.readouterr().out
    held = {row["id"]: row for row in rows(old, "SELECT id, dismissed, rerun FROM jobs")}
    assert (held["jobfailed000001"]["dismissed"], held["jobdone00000001"]["dismissed"]) == (1, 0)
    assert [json.loads(row["rerun"]) for row in held.values()] == [{}, {}]


def test_the_transition_dry_runs_and_converts_it(old: Path, capsys) -> None:
    """Through the command a deploy runs, which picks this script by the revision on the database."""
    assert converter.main(["--database", str(old), "--dry-run"]) == 0
    assert "nothing was written" in capsys.readouterr().out
    assert len(rows(old, "SELECT suppressed FROM image_prompts")) == len(PICTURES)
    assert transition.main(["--database", str(old)]) == 0
    assert "Converting with remove_suppressed.py" in capsys.readouterr().out
    assert rows(old, "SELECT version_num FROM alembic_version") == [{"version_num": HEAD}]


def test_a_database_at_any_other_revision_is_refused(old: Path, capsys) -> None:
    engine = create_engine(f"sqlite+pysqlite:///{old}")
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = 'bootstrap_000000000000'"))
    engine.dispose()
    assert converter.main(["--database", str(old)]) == 2
    assert f"not {converter.FROM_REVISION}" in capsys.readouterr().err
