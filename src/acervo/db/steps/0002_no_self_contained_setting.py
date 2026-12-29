"""The switch "Only clips that make sense on their own" is gone.

One column leaves `clip_settings`. What it held is not carried anywhere: every clip has to make sense on
its own now, whatever was chosen. The owner's other choice, whether clips are looked for when a word is
saved, stays as it was.
"""

from __future__ import annotations

from sqlalchemy import text

FROM_REVISION = "bootstrap_76e16732342b"
TO_REVISION = "bootstrap_1ddbc68ec9af"


def convert(connection) -> None:
    connection.execute(text("ALTER TABLE clip_settings DROP COLUMN self_contained_only"))
