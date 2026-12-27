"""Whether a database is the one the code would create, table by table.

Asked after a conversion and inside its transaction (`repository/conversion.py`), so that a step which
did not do all it should is undone rather than served. It knows nothing about any particular change.
"""

from __future__ import annotations

from sqlalchemy import Connection, MetaData, Table, inspect


def columns(table: Table, dialect) -> dict[str, str]:
    """Each column as `name -> type:nullability:key`, compiled to the dialect.

    Deliberately **not** `shape_of` from the bootstrap migration. That one reads SQLAlchemy type
    objects (`String(15)`), and a table reflected back out of SQLite carries the dialect's own
    (`VARCHAR(15)`), so comparing the two would report every column of every table as changed. The
    types are compiled on both sides here, which is the comparison actually wanted.
    """
    return {
        column.name: f"{column.type.compile(dialect)}"
                     f":{'null' if column.nullable else 'notnull'}"
                     f"{':pk' if column.primary_key else ''}"
        for column in table.columns
    }


def indexes(table: Table) -> dict[str, str]:
    described = {}
    for index in table.indexes:
        where = index.dialect_options["sqlite"].get("where")
        described[str(index.name)] = (f"({','.join(sorted(c.name for c in index.columns))})"
                                      f"{':unique' if index.unique else ''}"
                                      f"{f':where({where})' if where is not None else ''}")
    return described


def references(table: Table) -> dict[str, str]:
    return {key.parent.name: f"{key.target_fullname}:{key.ondelete or ''}" for key in table.foreign_keys}


def differences(name: str, want: Table, have: Table, dialect) -> list[str]:
    """Every way one table on disk differs from the code, each named by itself: two descriptions of 24
    columns side by side say the same and cannot be read."""
    found: list[str] = []
    for label, code, disk in (
        ("column", columns(want, dialect), columns(have, dialect)),
        ("index", indexes(want), indexes(have)),
        ("reference", references(want), references(have)),
    ):
        for key in sorted(set(code) - set(disk)):
            found.append(f"{name}: {label} {key!r} is in the code but not the database")
        for key in sorted(set(disk) - set(code)):
            found.append(f"{name}: {label} {key!r} is in the database but not the code")
        for key in sorted(set(code) & set(disk)):
            if code[key] != disk[key]:
                found.append(f"{name}: {label} {key!r} is {disk[key]} on disk, {code[key]} in code")
    return found


def compare(connection: Connection, metadata: MetaData) -> list[str]:
    """Every way the database differs from what the code declares."""
    held = set(inspect(connection).get_table_names()) - {"alembic_version"}
    wanted = set(metadata.tables)
    problems = [f"{name}: the table is missing from the database" for name in sorted(wanted - held)]
    problems += [f"{name}: the table is in the database but not the code" for name in sorted(held - wanted)]
    reflected = MetaData()
    reflected.reflect(bind=connection, only=sorted(wanted & held))
    for name in sorted(wanted & held):
        problems += differences(name, metadata.tables[name], reflected.tables[name], connection.dialect)
    return problems
