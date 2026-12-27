"""What this server can do beyond the words themselves, so the interface shows only that
(`docs/architecture/server.md`, "What a server has").

Each answer is what the feature's own code would find out by failing: an address that is not set, a
library, a program or a folder that is not there, a model no provider offers. None of them is a mode or a setting of its own, so a
server without the corpus and the Mac application, which carries none, hide it by the same rule.

It says what is *there*, never whether it is well: a corpus that is down is still a corpus, and
hiding its buttons for an hour would be worse than a sentence saying it could not be reached.
"""

from __future__ import annotations

import shutil
from importlib.util import find_spec

from acervo.services import corpus, loops, map_model
from acervo.settings import Settings


def features(settings: Settings) -> dict[str, bool]:
    return {
        "clips": corpus.configured(settings),
        "loops": loops.configured(settings),
        "anki": settings.anki_configured,
        # A map needs its layout, and a model to read the words with: the server's own or a provider's.
        # Looking for a library does not load it, and these are the heaviest things the server can import.
        "map": find_spec("umap") is not None and map_model.choose(settings, None)[0] is not None,
        "photo": find_spec("wtpsplit_lite") is not None,
        # Where compiled dictionaries are put; the image or the Mac app makes it, and there may be none in it yet.
        "dictionaries": settings.dictionaries_path.is_dir(),
        "backup": shutil.which("git") is not None,
    }
