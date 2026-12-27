"""The choice inside each provider: two arms on the same words, and the mean over the vocabularies.
Reads what `embed.py` and `score.py` left under `out/`; writes `choices.json`.

    .venv/bin/python experiments/map-embeddings/choose.py
"""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from score import MEASURES, interval, score
from vocab import STARTERS

PAIRS = (("gemini-2-cluster@768", "gemini-1-cluster@768"), ("gemini-2-topic@768", "gemini-2-cluster@768"),
         ("qwen3-0.6b-cluster", "bge-m3"), ("gemini-2-topic@768", "qwen3-0.6b-cluster"))
NAMES = ("own", *STARTERS)

if __name__ == "__main__":
    jobs = [(arm, name) for pair in PAIRS for arm in pair for name in NAMES]
    with ProcessPoolExecutor(4) as pool:
        found = dict(zip(jobs, pool.map(score, jobs)))
    lines = []
    for one, other in PAIRS:
        for what in MEASURES:
            gaps = {name: found[one, name][what] - found[other, name][what] for name in NAMES}
            line = {"arm": one, "against": other, "score": what,
                    "mean": round(sum(float(g.mean()) for g in gaps.values()) / len(gaps), 3),
                    **{name: [round(float(g.mean()), 3), *interval(g)] for name, g in gaps.items()}}
            lines.append(line)
            print(json.dumps(line))
    (Path(__file__).parent / "choices.json").write_text("[\n" + ",\n".join(map(json.dumps, lines)) + "\n]\n", encoding="utf-8")
