"""How a database written by an earlier version becomes this version's, one schema change at a time.

This package is the one place that knows an earlier schema existed (`docs/architecture/server.md`,
"Changing the schema"). Each change to the schema is one file, `0001_<what>.py`, holding:

    FROM_REVISION = "bootstrap_…"     # the head before the change
    TO_REVISION = "bootstrap_…"       # the head after it
    def convert(connection): ...      # plain SQL, through the SQLAlchemy connection it is given

and a docstring saying what changed and what happens to the data. `repository/conversion.py` runs
them, in one transaction with foreign keys off, and checks the result against the whole schema.

**A step is frozen once it is committed**: databases have been through it, so a mistake in one is
corrected by another. It imports nothing of Acervo's for the same reason, since what it imported
would go on changing: a step that built its tables from today's declarations would build tomorrow's.
`tests/unit/server/test_steps.py` holds the chain together and says what is missing when the schema
moves without a step.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Sequence
from types import ModuleType

FIRST = "bootstrap_6f80c23a34ae"
"""The oldest schema there is a way forward from: the one the first Acervo Desktop was given out with."""


def every() -> list[ModuleType]:
    """All of them, in the order they were written, which is the order of their names."""
    names = sorted(found.name for found in pkgutil.iter_modules(__path__))
    return [importlib.import_module(f"{__name__}.{name}") for name in names]


def onward(revision: str | None, steps: Sequence[ModuleType]) -> list[ModuleType]:
    """The steps that carry a database at `revision` to the last one's end; none when no step starts
    there. The latest that does is taken: undoing a change brings its earlier revision back, because
    a revision is a digest of the schema."""
    starts = [place for place, step in enumerate(steps) if step.FROM_REVISION == revision]
    return list(steps[starts[-1]:]) if starts else []
