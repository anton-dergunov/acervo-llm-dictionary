"""What `dictionaries/release.json` offers: only what may be given away, at an address that can be right."""

from __future__ import annotations

import re

from acervo.dictionaries.catalogue import load_catalogue
from acervo.dictionaries.release import load_release

SHARE_ALIKE = {"CC BY-SA 3.0", "CC BY-SA 4.0"}


def test_every_published_dictionary_is_a_catalogue_row_that_may_be_passed_on():
    rows = {row.id: row for row in load_catalogue()}
    offered = load_release()
    assert offered
    for identifier in offered:
        assert rows[identifier].kind == "offline"
        assert rows[identifier].licence in SHARE_ALIKE, f"{identifier}: {rows[identifier].licence}"


def test_every_published_dictionary_can_be_fetched_and_checked():
    for identifier, row in load_release().items():
        assert row.url.startswith("https://github.com/"), identifier
        assert f"/releases/download/{row.tag}/acervo-dictionary-{identifier}.zip" in row.url
        assert re.fullmatch(r"dictionaries-\d{4}\.\d{2}\.\d+", row.tag)
        assert re.fullmatch(r"[0-9a-f]{64}", row.sha256), identifier
        assert row.installedBytes >= row.bytes > 0, identifier
        assert row.entryCount > 0, identifier
