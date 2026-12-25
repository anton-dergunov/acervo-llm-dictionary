"""Write `measureWords.json` beside this file: the measure words CC-CEDICT gives each word.

    python3 web/src/characters/build_measure_words.py            # downloads today's CC-CEDICT
    python3 web/src/characters/build_measure_words.py FILE.gz    # from a file already here

CC-CEDICT's address always serves the newest release, so there is no digest to pin: the table is
committed with the release's own date, and running this again is how it is updated. A measure word that
is new to it then needs its line in `measureNotes.ts`, which a test asks for by name.

Only the standard library. CC-CEDICT is CC BY-SA 4.0 (credited in Settings ▸ About).
"""

from __future__ import annotations

import gzip
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE / "measureWords.json"
URL = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"
#: More than a learner can choose between is a list, not an answer.
MOST = 3

ENTRY = re.compile(r"^(\S+) (\S+) \[+([^\]]*)\]+ /(.*)/\s*$")
#: `CL:本[ben3],冊|册[ce4]`, as a definition of its own or in brackets after one.
NOTE = re.compile(r"CL:((?:[^\s\[\],/()]+\[[^\]]+\],? ?)+)")
MEASURE = re.compile(r"([^\s\[\],|]+)(?:\|([^\s\[\],]+))?\[+([^\]]+)\]+")


def measures(definitions: str) -> list[list[str]]:
    """Each measure word as [traditional, simplified, numbered Pinyin], in the order given."""
    found: list[list[str]] = []
    for note in NOTE.findall(definitions):
        for traditional, simplified, reading in MEASURE.findall(note):
            one = [traditional, simplified or traditional, reading]
            if one not in found:
                found.append(one)
    return found[:MOST]


def table(text: str) -> dict:
    released = re.search(r"^#! date=(\S+?)T", text, re.M)
    words = []
    for line in text.splitlines():
        entry = ENTRY.match(line)
        if entry and (found := measures(entry[4])):
            words.append([entry[1], entry[2], entry[3], found])
    return {"source": "CC-CEDICT · CC BY-SA 4.0", "released": released[1] if released else None, "words": words}


def written(data: dict) -> str:
    """One word to a line, so an update's diff can be read."""
    dump = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    lines = ",\n".join(dump(word) for word in data["words"])
    return f'{{"source":{dump(data["source"])},"released":{dump(data["released"])},"words":[\n{lines}\n]}}\n'


def main() -> None:
    if len(sys.argv) > 1:
        payload = Path(sys.argv[1]).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=120) as answer:
            payload = answer.read()
    data = table(gzip.decompress(payload).decode("utf-8"))
    TARGET.write_text(written(data), encoding="utf-8")
    print(f"{len(data['words'])} words, CC-CEDICT of {data['released']}, {TARGET.stat().st_size // 1000} KB")


if __name__ == "__main__":
    main()
