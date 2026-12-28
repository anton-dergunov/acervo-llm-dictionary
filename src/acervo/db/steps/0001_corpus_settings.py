"""The clip corpus's size and speed can be chosen in Settings ▸ Clips.

One new table, `corpus_settings`, left empty: no row means that nobody has chosen, and the corpus
service's own setting goes on counting. Nothing else in the database is touched.
"""

from __future__ import annotations

from sqlalchemy import text

FROM_REVISION = "bootstrap_6f80c23a34ae"
TO_REVISION = "bootstrap_76e16732342b"


def convert(connection) -> None:
    connection.execute(text("""
        CREATE TABLE corpus_settings (
            id VARCHAR(15) NOT NULL,
            nightly_videos INTEGER,
            videos_per_language INTEGER,
            edited_at VARCHAR(24) NOT NULL,
            PRIMARY KEY (id)
        )
    """))
