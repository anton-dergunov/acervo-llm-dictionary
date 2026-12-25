"""Draw the sentences: 40 Chinese and 40 Japanese, 20 from the starters' stories and 20 from their examples.

    .venv/bin/python experiments/reading-taps/select_sentences.py

Seeded, so a run draws the same ones while the starters are unchanged. Writes `sentences.json`.
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEED = 20261225
SENTENCE = re.compile(r"[^。！？]+[。！？]+[」”』]?")


def drawn(folder: str, language: str) -> list[dict[str, str]]:
    base = ROOT / "vocabularies" / folder
    stories, examples = set(), set()
    for path in base.glob(f"stories/{language}/*/story.yaml"):
        for text in re.findall(r"^    text: (.+)$", path.read_text(encoding="utf-8"), re.M):
            stories.update(SENTENCE.findall(text.strip("'\"")))
    for path in base.glob(f"{language}/*.yaml"):
        examples.update(re.findall(r"^        text: (.+)$", path.read_text(encoding="utf-8"), re.M))
    fits = lambda texts: sorted(text.strip() for text in texts if 8 <= len(text.strip()) <= 60)  # noqa: E731
    pick = random.Random(SEED)
    chosen = [("story", text) for text in pick.sample(fits(stories), 20)]
    chosen += [("example", text) for text in pick.sample(fits(examples - stories), 20)]
    return [{"id": f"{language}{place:02d}", "language": language, "from": kind, "text": text}
            for place, (kind, text) in enumerate(chosen, 1)]


if __name__ == "__main__":
    rows = drawn("zh-CN", "zh") + drawn("ja-JP", "ja")
    (HERE / "sentences.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for row in rows:
        print(row["id"], row["from"], row["text"])
