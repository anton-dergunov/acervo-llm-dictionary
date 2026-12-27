"""A real vocabulary's rows (`out/private/rows.jsonl`: word, headword, pos, definition, glosses, topics)
into the application's text, for `embed.py own`. Private: nothing of it is committed but totals."""

import json
from pathlib import Path

from acervo.meaning.text import sense_text

PRIVATE = Path(__file__).parent / "out" / "private"
rows = [json.loads(line) for line in (PRIVATE / "rows.jsonl").read_text(encoding="utf-8").splitlines()]
(PRIVATE / "own.jsonl").write_text("".join(json.dumps({
    "word": r["word"], "headword": r["headword"], "topics": r["topics"],
    "text": sense_text(r["headword"], r["pos"] or "", r["definition"] or "", r["glosses"]),
}) + "\n" for r in rows), encoding="utf-8")
topics = {t for r in rows for t in r["topics"]}
print(len(rows), "meanings,", len({r["word"] for r in rows}), "words,", len(topics), "topics,",
      len({r["word"] for r in rows if not r["topics"]}), "words with none")
