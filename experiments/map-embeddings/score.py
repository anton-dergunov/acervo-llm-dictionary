"""Score every embedded vocabulary by itself, beside chance, and write `scores.json`.

    .venv/bin/python experiments/map-embeddings/score.py

- **near**: of a meaning's ten nearest meanings of other words, how many share one of its word's topics.
- **map**: the same after the application's own layout, by distance on the plane.
- **nearSubject**, **mapSubject**: the same with only the topics that are subjects. Some topics are parts of speech in
  other words ("Actions" holds the verbs) or no subject at all ("Misc"), and with them a model scores for
  sorting words by grammar. Only words with a subject are asked about, and only they are neighbours.
- **grammar**: of the ten nearest on the map, how many are the same part of speech. High is not good: it is a map of
  verbs and nouns.

All are averaged over a word's meanings and then over words, and the interval is a bootstrap over words
(2,000 draws). `less` compares two arms on the same words. Topics come from the vocabulary, so no model's
answer is taken as right. A layout is cached under `out/layouts/`.
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from embed import ARMS, OUT, vocabulary

HERE = Path(__file__).parent
K = 10
DRAWS = 2000
NOT_SUBJECTS = {"Actions", "Describing", "Little words", "Misc"}
MEASURES = ("near", "map", "nearSubject", "mapSubject")
# Gemini's vectors may be cut to a prefix (Google's documentation), so a shorter size needs no second call.
SHORTER = {"gemini-1-cluster@768": ("gemini-1-cluster", 768), "gemini-2-cluster@768": ("gemini-2-cluster", 768),
           "gemini-2-topic@768": ("gemini-2-topic", 768)}


def vectors(arm: str, name: str) -> np.ndarray:
    base, size = SHORTER.get(arm, (arm, None))
    found = np.load(OUT / "vectors" / f"{base}.{name}.npy")
    if size:
        found = found[:, :size]
        found = found / np.linalg.norm(found, axis=1, keepdims=True)
    return found


def plane(arm: str, name: str) -> np.ndarray:
    from acervo.meaning.layout import layout

    path = OUT / "layouts" / f"{arm}.{name}.npy"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, layout(vectors(arm, name)))
    return np.load(path)


def agreement(closeness: np.ndarray, words: np.ndarray, topics: list[frozenset[str]]) -> tuple[np.ndarray, float]:
    """One score a word, and what ten meanings of other words drawn at random would score."""
    names = sorted(set().union(*topics))
    has = np.array([[t in one for t in names] for one in topics], dtype=np.float32)
    share = (has @ has.T) > 0
    other = words[:, None] != words[None, :]
    ranked = np.argpartition(-np.where(other, closeness, -np.inf), K, axis=1)[:, :K]
    labelled = has.any(axis=1)
    each = np.take_along_axis(share, ranked, axis=1).mean(axis=1)
    chance = ((share & other).sum(axis=1) / other.sum(axis=1))[labelled].mean()
    found = [each[(words == w) & labelled].mean() for w in np.unique(words[labelled])]
    return np.array(found), float(chance)


def score(job: tuple[str, str]) -> dict:
    arm, name = job
    meanings = vocabulary(name)
    words = np.unique([m.word for m in meanings], return_inverse=True)[1]
    topics = [m.topics for m in meanings]
    v, xy = vectors(arm, name), plane(arm, name)
    close, flat = v @ v.T, -np.linalg.norm(xy[:, None] - xy[None], axis=2)
    near, chance = agreement(close, words, topics)
    onmap, _ = agreement(flat, words, topics)
    subjects = [one - NOT_SUBJECTS for one in topics]
    kept = np.array([bool(one) for one in subjects])
    some = [one for one in subjects if one]
    near_subject, chance_subject = agreement(close[np.ix_(kept, kept)], words[kept], some)
    map_subject, _ = agreement(flat[np.ix_(kept, kept)], words[kept], some)
    pos = [frozenset(re.findall(r" \(([^)]*)\) — ", m.text)[:1]) for m in meanings]
    grammar, grammar_chance = agreement(flat, words, pos)
    return {"arm": arm, "vocabulary": name, "chance": chance, "near": near, "map": onmap, "nearSubject": near_subject,
            "mapSubject": map_subject, "chanceSubject": chance_subject, "grammar": float(grammar.mean()),
            "grammarChance": grammar_chance}


def interval(values: np.ndarray) -> list[float]:
    picks = np.random.default_rng(1).integers(0, len(values), (DRAWS, len(values)))
    return [round(float(q), 3) for q in np.quantile(values[picks].mean(axis=1), (0.025, 0.975))]


if __name__ == "__main__":
    names = sorted({p.name.rsplit(".", 2)[1] for p in (OUT / "vectors").glob("*.npy")})
    jobs = [(arm, name) for name in names for arm in (*ARMS, *SHORTER)
            if (OUT / "vectors" / f"{SHORTER.get(arm, (arm,))[0]}.{name}.npy").exists()]
    with ProcessPoolExecutor(4) as pool:
        found = list(pool.map(score, jobs))
    today = {one["vocabulary"]: one for one in found if one["arm"] == "e5-small"}
    lines = []
    for one in found:
        line = {"vocabulary": one["vocabulary"], "arm": one["arm"], **{k: round(one[k], 3) for k in ("chance", "chanceSubject", "grammar", "grammarChance")}}
        for what in MEASURES:
            line[what] = round(float(one[what].mean()), 3)
            line[f"{what}95"] = interval(one[what])
            line[f"{what}AgainstToday95"] = interval(one[what] - today[one["vocabulary"]][what])
        lines.append(line)
        print(f"{line['vocabulary']:6} {line['arm']:22}" + "".join(
            f"  {what} {line[what]:.3f} {line[what + 'AgainstToday95']}" for what in MEASURES[2:])
            + f"  chance {line['chanceSubject']:.3f}  grammar {line['grammar']:.2f} ({line['grammarChance']:.2f})")
    (HERE / "scores.json").write_text("[\n" + ",\n".join(json.dumps(x) for x in lines) + "\n]\n", encoding="utf-8")
