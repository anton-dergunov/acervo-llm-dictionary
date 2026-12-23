"""**A throwaway script. Delete it once it has run.**

It carries one Acervo database across one specific schema change — the one that made the server fill a
meaning in once, when it is created, and so had no more use for a mark saying "leave this one alone" —
and it exists so that the owner's words, pictures, recordings, loops and stories are not rebuilt along
with the schema.

Nothing that ships imports this. It is a converter outside the application, written for one
transition, run by `./deploy.sh --transition`, and deleted afterwards. A script still here two schema
changes from now has become a compatibility layer — and `FROM_REVISION` below will by then match no
database at all, which is how a stale one announces itself.

What changes, and what this does about each:

  * `image_prompts` loses `suppressed`. A marked row that says nothing — no brief, no picture, no
    reason, which is what an import wrote for a meaning it brought in without a picture — is removed,
    as a tombstone every device receives. A marked row with a brief and no picture is a picture the
    owner took away: it keeps its brief, loses any old failure, and counts as settled (`attempts` of
    at least 1), so no job draws it. A row holding a picture, or only the reason the writer would not
    describe the meaning, is kept as it is.
  * `lexemes` loses `clips_searched_at`. Nothing else about a word changes.
  * `jobs.rerun` was a yes or no and is now what the following job is for; every row gets "nothing".
    A failed `enrich` job from before names no meanings, so there is nothing its Try again could do:
    it is dismissed, and the words are printed.

Every other table is checked first to be exactly what the code expects, and the whole schema is
checked again afterwards.

`transition.py` picks this script by `FROM_REVISION`, runs it once with `--dry-run` and then for real.
To run it alone, on a copy you have taken first, with the server stopped:

    python scripts/throwaway/remove_suppressed.py --database PATH --dry-run
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import Boolean, Column, ForeignKey, Index, MetaData, String, Table, create_engine, text
from sqlalchemy.schema import CreateIndex, CreateTable

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import schemacheck  # noqa: E402
from acervo.db.alembic.versions.bootstrap import revision as HEAD  # noqa: E402
from acervo.db.tables import metadata  # noqa: E402
from acervo.domain.ids import now_instant  # noqa: E402
from acervo.repository.graph import allocate_revision  # noqa: E402

# The one head this converts *from*. `transition.py` reads it to choose this script.
FROM_REVISION = "bootstrap_27cd4fca91f8"

CHANGED = ("image_prompts", "jobs", "lexemes")
EDITOR = "acervoconverter"

# The marked rows that say nothing, and the ones that keep a brief whose picture was taken away.
EMPTY = "suppressed AND NOT deleted AND image_ref = '' AND TRIM(prompt) = '' AND failure_reason = ''"
REMOVED = "suppressed AND NOT deleted AND image_ref = '' AND TRIM(prompt) != ''"
FAILED = "kind = 'enrich' AND state = 'failed' AND NOT dismissed"


def before() -> MetaData:
    """Today's schema with the change taken back out: the shape this script expects to find."""
    old = MetaData()
    for table in metadata.sorted_tables:
        if table.name not in CHANGED:
            table.to_metadata(old)
            continue
        columns = []
        for column in table.columns:
            if (table.name, column.name) == ("jobs", "rerun"):
                columns.append(Column("rerun", Boolean, nullable=False, default=False))
                continue
            copied = column._copy()
            for key in column.foreign_keys:
                copied.append_foreign_key(ForeignKey(key.target_fullname, ondelete=key.ondelete))
            columns.append(copied)
            if (table.name, column.name) == ("image_prompts", "failure_reason"):
                columns.append(Column("suppressed", Boolean, nullable=False, default=False))
            if (table.name, column.name) == ("lexemes", "notes"):
                columns.append(Column("clips_searched_at", String(24), nullable=False, default=""))
        copy = Table(table.name, old, *columns)
        for index in table.indexes:
            Index(index.name, *[copy.c[one.name] for one in index.columns], unique=index.unique,
                  sqlite_where=index.dialect_options["sqlite"].get("where"))
    return old


def _rebuild(connection, name: str) -> None:
    """Replace a table by the code's own declaration of it, keeping every row. SQLite's own recipe:
    create the new table beside the old, copy, drop the old, rename. Foreign keys are off on this
    connection, so nothing cascades when the old table is dropped."""
    table = metadata.tables[name]
    create = str(CreateTable(table).compile(connection)).strip()
    assert create.startswith(f"CREATE TABLE {name} ")
    connection.execute(text(create.replace(f"CREATE TABLE {name} ", f"CREATE TABLE {name}_new ", 1)))
    names = [column.name for column in table.columns]
    values = ["'{}'" if (name, one) == ("jobs", "rerun") else one for one in names]
    connection.execute(text(
        f"INSERT INTO {name}_new ({', '.join(names)}) SELECT {', '.join(values)} FROM {name}"))
    connection.execute(text(f"DROP TABLE {name}"))
    connection.execute(text(f"ALTER TABLE {name}_new RENAME TO {name}"))
    for index in table.indexes:
        connection.execute(CreateIndex(index))


def _marked(connection, condition: str) -> list[tuple[str, str]]:
    """The id and owner of each picture row this holds for, in the order they were written."""
    return [(row[0], row[1]) for row in connection.execute(
        text(f"SELECT id, owner FROM image_prompts WHERE {condition} ORDER BY revision, id"))]


def _counts(connection) -> dict[str, int]:
    return {name: connection.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar_one()
            for name in sorted(metadata.tables)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--database", required=True, type=Path, help="the acervo.db to convert")
    parser.add_argument("--dry-run", action="store_true", help="check everything, write nothing")
    args = parser.parse_args(argv)

    if not args.database.exists():
        print(f"There is no database at {args.database}.", file=sys.stderr)
        return 2

    engine = create_engine(f"sqlite+pysqlite:///{args.database}")
    stamped = schemacheck.stamped(engine)

    if stamped == HEAD:
        print(f"Already at {HEAD}. Nothing to do.")
        return 0
    # Refused by name: a database stamped with anything but the one head this script was written
    # against is one it has not been reasoned about, and guessing is what a converter must not do.
    if stamped != FROM_REVISION:
        print(
            f"This database is stamped {stamped or 'nothing'}, not {FROM_REVISION}.\n"
            "This script converts one specific schema change and refuses any other. Rebuild with "
            "./deploy.sh --reset-database instead.",
            file=sys.stderr,
        )
        return 2

    problems = schemacheck.compare(engine, before(), sorted(metadata.tables))
    if problems:
        print(
            "This database is not the one this script was written for:\n  "
            + "\n  ".join(problems)
            + "\n\nThis script is the wrong tool. Rebuild with ./deploy.sh --reset-database.",
            file=sys.stderr,
        )
        return 2

    with engine.connect() as connection:
        empty, removed = _marked(connection, EMPTY), _marked(connection, REMOVED)
        kept = connection.execute(text(
            "SELECT COUNT(*) FROM image_prompts WHERE suppressed AND NOT deleted")).scalar_one()
        failed = [row[0] for row in connection.execute(text(
            "SELECT DISTINCT COALESCE(lexemes.headword, jobs.subject_id) FROM jobs "
            "LEFT JOIN lexemes ON lexemes.id = jobs.subject_id "
            f"WHERE jobs.{FAILED.replace('AND state', 'AND jobs.state')} ORDER BY 1"))]
        counted = _counts(connection)

    print(f"{len(metadata.tables) - len(CHANGED)} other tables match the code exactly.")
    print(f"Pictures marked \"leave alone\": {kept}")
    print(f"  {len(empty)} say nothing else, and are removed")
    print(f"  {len(removed)} have a brief and no picture: the brief is kept, and nothing draws it")
    print(f"  {kept - len(empty) - len(removed)} have a picture, or the reason there is none, and are "
          "kept as they are")
    print(f"Words with a failed fill-in, dismissed: {len(failed)}{': ' + ', '.join(failed) if failed else ''}")
    print(f"Stamp:  {stamped} → {HEAD}")
    if args.dry_run:
        print("\n--dry-run: nothing was written.")
        return 0

    at = now_instant()
    with engine.begin() as connection:
        for rows, change in ((empty, "deleted = 1"),
                             (removed, "failure_reason = '', attempts = MAX(attempts, 1)")):
            for identifier, owner in rows:
                connection.execute(
                    text(f"UPDATE image_prompts SET {change}, edited_at = :at, edited_by = :editor, "
                         "revision = :revision WHERE id = :id AND owner = :owner"),
                    {"at": at, "editor": EDITOR, "id": identifier, "owner": owner,
                     "revision": allocate_revision(connection, owner)})
        connection.execute(text(f"UPDATE jobs SET dismissed = 1 WHERE {FAILED}"))
        for name in CHANGED:
            _rebuild(connection, name)
        connection.execute(text("UPDATE alembic_version SET version_num = :head"), {"head": HEAD})

    # Verified against the *whole* new schema and every table's rows, so the script proves what it
    # claims rather than reporting that it finished.
    remaining = schemacheck.compare(engine, metadata, sorted(metadata.tables))
    with engine.connect() as connection:
        held = _counts(connection)
    remaining += [f"{name}: {counted[name]} rows before, {held[name]} after"
                  for name in counted if held[name] != counted[name]]
    if remaining or schemacheck.stamped(engine) != HEAD:
        print("The conversion did not land cleanly:\n  " + "\n  ".join(remaining), file=sys.stderr)
        return 1

    print(f"\nDone. All {len(metadata.tables)} tables match, every row is still there, stamped {HEAD}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
