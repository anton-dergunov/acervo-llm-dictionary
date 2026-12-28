"""How fast the clip corpus grows, and how large it gets. One row for the whole server, or none.

There is one corpus however many accounts there are, so unlike the other settings this has no owner.
**A number nobody chose is `None`**, and the corpus service's own setting counts; nothing copies that
setting here, where it would go on counting after a deploy changed it.

This module stores what it is given; `services/corpus.py` is the one validator.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from sqlalchemy import select

from acervo.db import tables
from acervo.domain.ids import now_instant
from acervo.repository.session import reading, transaction

ID = "corpus"


@dataclass(frozen=True)
class CorpusSettings:
    nightly_videos: int | None = None
    videos_per_language: int | None = None


def _read(connection) -> CorpusSettings | None:
    row = connection.execute(select(tables.corpus_settings)).mappings().first()
    return CorpusSettings(row["nightly_videos"], row["videos_per_language"]) if row else None


def settings() -> CorpusSettings:
    with reading() as connection:
        return _read(connection) or CorpusSettings()


def save(**changes: int) -> CorpusSettings:
    """Change only what is named. Returns both numbers as they are now stored."""
    with transaction() as connection:
        table = tables.corpus_settings
        current = _read(connection)
        wanted = replace(current or CorpusSettings(), **changes)
        values = {"nightly_videos": wanted.nightly_videos,
                  "videos_per_language": wanted.videos_per_language, "edited_at": now_instant()}
        connection.execute(table.insert().values(id=ID, **values) if current is None
                           else table.update().values(**values))
        return wanted
