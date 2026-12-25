"""Turn `labels.txt` into `words.json` (every labelled word) with the taps drawn from it, and check the labels.

    .venv/bin/python experiments/reading-taps/taps.py

A label must reproduce its sentence once the marks are taken out. Up to three words a sentence are tapped,
each at one of its characters, both drawn by seed. The dictionary forms are then looked for in the installed
dictionaries, and the ones no dictionary has are printed to be read again: compounds and names, or a slip.
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

from acervo.services.dictionaries.lookup import articles_for

HERE = Path(__file__).resolve().parent
DICTIONARIES = HERE.parents[1] / "data" / "dictionaries" / "out"
MARK = re.compile(r"\[([^\]=]+)(?:=([^\]]+))?\]")


def main() -> None:
    sentences = {row["id"]: row for row in json.loads((HERE / "sentences.json").read_text(encoding="utf-8"))}
    pick, words = random.Random(20261225), []
    for line in (HERE / "labels.txt").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        key, marked = line.split(" ", 1)
        plain, found, at = "", [], 0
        for match in MARK.finditer(marked):
            plain += marked[at:match.start()]
            surface = match[1]
            found.append({"id": f"{key}-{len(found) + 1}", "sentence": key, "language": key[:2], "start": len(plain),
                          "end": len(plain) + len(surface), "surface": surface,
                          "accept": (match[2] or surface).split(";")})
            plain, at = plain + surface, match.end()
        plain += marked[at:]
        assert plain == sentences[key]["text"], (key, plain, sentences[key]["text"])
        for word in pick.sample(found, min(3, len(found))):
            word["tap"] = pick.randrange(word["start"], word["end"])
        words += found
    assert {word["sentence"] for word in words} == set(sentences)
    (HERE / "words.json").write_text(json.dumps(words, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for language in ("zh", "ja"):
        rows = [word for word in words if word["language"] == language]
        missing = [word["accept"][0] for word in rows if not articles_for(DICTIONARIES, language, word["accept"][:1])]
        print(language, len(rows), "words,", sum("tap" in word for word in rows), "tapped; in no dictionary:", missing)


if __name__ == "__main__":
    main()
