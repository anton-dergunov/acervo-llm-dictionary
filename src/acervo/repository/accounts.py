"""Accounts. Registration is closed; these are reached only from `admin.py` and the session route."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from sqlalchemy import Connection, Table, func, select

from acervo.db import tables
from acervo.domain.ids import new_record_id, now_instant
from acervo.errors import ApiError
from acervo.repository.session import engine, reading, transaction

MINIMUM_PASSWORD_LENGTH = 8

_hasher = PasswordHasher()

# Verified against on the unknown-email path so that the time taken does not say what the message
# deliberately does not. Hashed once at import, of a password nobody has.
_DUMMY_HASH = _hasher.hash("acervo-timing-equalisation")


class AccountExists(RuntimeError):
    pass


def create(email: str, password: str) -> dict[str, Any]:
    """Make an account, and the owner's replication cursor row, in one transaction.

    Creating `sync_state` here rather than lazily is what lets `GET /graph` be a pure read, and it
    retires the create-race retry that existed only to cover the alternative.
    """
    email = email.strip()
    if not email:
        raise ValueError("An email address is required.")
    if len(password) < MINIMUM_PASSWORD_LENGTH:
        raise ValueError(f"A password must be at least {MINIMUM_PASSWORD_LENGTH} characters.")
    now = now_instant()
    user = {
        "id": new_record_id(),
        "email": email,
        "password_hash": _hasher.hash(password),
        "token_key": new_record_id(),
        "verified": True,
        "created_at": now,
        "updated_at": now,
    }
    with transaction() as connection:
        existing = connection.execute(
            select(tables.users).where(tables.users.c.email == email)
        ).mappings().first()
        if existing is not None:
            raise AccountExists(f"An account for {email} already exists.")
        connection.execute(tables.users.insert().values(**user))
        connection.execute(
            tables.sync_state.insert().values(
                id=new_record_id(), owner=user["id"], sequence=0
            )
        )
    return {"id": user["id"], "email": email}


def all_ids() -> list[str]:
    """Every account, for the work the server does on a schedule for each of them."""
    with reading() as connection:
        return list(connection.execute(select(tables.users.c.id).order_by(tables.users.c.id)).scalars())


def by_email(email: str) -> Mapping[str, Any] | None:
    with reading() as connection:
        return connection.execute(
            select(tables.users).where(tables.users.c.email == email.strip())
        ).mappings().first()


def by_id(identifier: str) -> Mapping[str, Any] | None:
    with reading() as connection:
        return connection.execute(
            select(tables.users).where(tables.users.c.id == identifier)
        ).mappings().first()


def authenticate(email: str, password: str) -> Mapping[str, Any]:
    """The signed-in account, or the same 401 for both ways of getting it wrong."""
    user = by_email(email)
    if user is None:
        # Spend the same time as a real verify would, so timing does not leak what the message will
        # not.
        try:
            _hasher.verify(_DUMMY_HASH, password)
        except (VerifyMismatchError, VerificationError):
            pass
        raise ApiError(401, "invalid_credentials", "The email or password is incorrect.")
    try:
        _hasher.verify(user["password_hash"], password)
    except (VerifyMismatchError, VerificationError):
        raise ApiError(401, "invalid_credentials", "The email or password is incorrect.") from None
    return user


def set_password(identifier: str, password: str) -> None:
    """Change a password and rotate the token key, which signs out every outstanding token."""
    if len(password) < MINIMUM_PASSWORD_LENGTH:
        raise ValueError(f"A password must be at least {MINIMUM_PASSWORD_LENGTH} characters.")
    with transaction() as connection:
        connection.execute(
            tables.users.update()
            .where(tables.users.c.id == identifier)
            .values(
                password_hash=_hasher.hash(password),
                token_key=new_record_id(),
                updated_at=now_instant(),
            )
        )


# Every column that names a file under the media root, as (table, column). `clip_ref` and `video_ref`
# are not here: one is the corpus's segment id, the other a video's address. A test holds this list
# against every `*_ref` column in the schema, so a new media column cannot be left out of it.
MEDIA_COLUMNS: tuple[tuple[str, str], ...] = (
    ("attestations", "photo_ref"),
    ("examples", "image_ref"),
    ("image_prompts", "image_ref"),
    ("pronunciations", "audio_ref"),
    ("loops", "audio_ref"),
    ("beds", "audio_ref"),
    ("story_parts", "image_ref"),
)
# And the one list of files: a story part's passages, `[{"audioRef", …}]` (`db/tables.py`).
SEGMENTS = ("story_parts", "audio_segments")

_CHUNK = 500


@dataclass(frozen=True)
class Holdings:
    """What an account holds: its rows per table, and the files only it names.

    `shared` are files the account names that another account's rows name too, so deleting the
    account must leave them.
    """

    rows: dict[str, int] = field(default_factory=dict)
    files: list[str] = field(default_factory=list)
    shared: list[str] = field(default_factory=list)


def _owned_tables() -> list[Table]:
    return [table for table in tables.metadata.sorted_tables if "owner" in table.c]


def _segment_refs(connection: Connection, condition) -> set[str]:
    table = tables.metadata.tables[SEGMENTS[0]]
    found: set[str] = set()
    for (segments,) in connection.execute(select(table.c[SEGMENTS[1]]).where(condition)):
        for one in segments or []:
            if isinstance(one, Mapping) and one.get("audioRef"):
                found.add(str(one["audioRef"]))
    return found


def _named_by_others(connection: Connection, owner: str, references: Iterable[str]) -> set[str]:
    wanted = sorted(set(references))
    named: set[str] = set()
    for table_name, column_name in MEDIA_COLUMNS:
        table = tables.metadata.tables[table_name]
        column = table.c[column_name]
        for start in range(0, len(wanted), _CHUNK):
            named.update(connection.execute(
                select(column).where(table.c.owner != owner, column.in_(wanted[start:start + _CHUNK]))
            ).scalars())
    segments = tables.metadata.tables[SEGMENTS[0]]
    named.update(_segment_refs(connection, segments.c.owner != owner) & set(wanted))
    return named


def _holdings(connection: Connection, owner: str) -> Holdings:
    rows = {}
    for table in _owned_tables():
        count = connection.execute(
            select(func.count()).select_from(table).where(table.c.owner == owner)
        ).scalar_one()
        if count:
            rows[table.name] = int(count)
    # Tombstones included: a deleted record whose file was never removed still names it.
    references: set[str] = set()
    for table_name, column_name in MEDIA_COLUMNS:
        table = tables.metadata.tables[table_name]
        column = table.c[column_name]
        references.update(connection.execute(
            select(column).where(table.c.owner == owner, column != "")
        ).scalars())
    segments = tables.metadata.tables[SEGMENTS[0]]
    references.update(_segment_refs(connection, segments.c.owner == owner))
    shared = _named_by_others(connection, owner, references)
    return Holdings(rows=rows, files=sorted(references - shared), shared=sorted(shared))


def holdings(owner: str) -> Holdings:
    """What `delete` would remove, without removing it."""
    with reading() as connection:
        return _holdings(connection, owner)


def delete(owner: str) -> Holdings:
    """Remove an account and every row it owns, in one transaction, and say what it held.

    **Not by the cascade.** Every owner-scoped table references `users` with `ON DELETE CASCADE`,
    but most columns that point at a parent row have no index (`senses.lexeme`, `examples.sense`,
    …), so a cascade checks each deleted word, sense and example by scanning its child tables whole,
    every account's rows included. Measured on the deployed server: eleven minutes for one account of
    91,000 rows, holding the write lock throughout, so every save from a device failed meanwhile.

    So foreign keys are switched off on this one connection, each table's rows are deleted by owner
    (every owner-scoped table has an index leading with `owner`), and `PRAGMA foreign_key_check` then
    looks up every remaining reference through its parent's primary key before anything commits.
    Related records share an owner, so nothing may be left pointing at what went; a reference that
    does, or a row of this owner left behind, rolls the whole deletion back. The pragma only takes
    effect outside a transaction, which is why it is set before `begin` and set back after it, and
    the connection is thrown away rather than returned to the pool if setting it back fails.

    The files are the caller's (`services/accounts.py`), because a file is removed only through
    `services/media.remove`.
    """
    owned = _owned_tables()
    with engine().connect() as connection:
        driver = connection.connection.driver_connection
        driver.execute("PRAGMA foreign_keys=OFF")
        try:
            with connection.begin():
                held = _holdings(connection, owner)
                # Children before parents, though with foreign keys off the order only matters to
                # anyone reading this.
                for table in reversed(owned):
                    connection.execute(table.delete().where(table.c.owner == owner))
                connection.execute(tables.users.delete().where(tables.users.c.id == owner))
                for table in owned:
                    left = connection.execute(
                        select(func.count()).select_from(table).where(table.c.owner == owner)
                    ).scalar_one()
                    if left:
                        raise RuntimeError(
                            f"{left} row(s) of {table.name} were left behind; nothing was deleted.")
                dangling = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if dangling:
                    named = sorted({f"{row[0]} → {row[2]}" for row in dangling})
                    raise RuntimeError(
                        f"{len(dangling)} row(s) of another account would point at what this one "
                        f"held ({', '.join(named)}); nothing was deleted.")
        finally:
            try:
                driver.execute("PRAGMA foreign_keys=ON")
            except Exception:  # noqa: BLE001 - never hand a connection with them off back to the pool
                connection.invalidate()
                raise
    return held
