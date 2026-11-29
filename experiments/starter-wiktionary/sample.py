"""Draw the disagreements to read, blind.

Up to 30 a vocabulary, stratified by what disagrees (arm E's mismatch, its close, or stress), plus 8
controls where nothing does, so a labeller that calls everything wrong shows. Gender and tone
disagreements are all read. Transcriptions are `A` and `B` in an order fixed by a hash of the item, and
which is the draft's is in `key.jsonl`, which the labellers never see.
"""

from __future__ import annotations

import collections
import hashlib
import json
import re

from common import RESULTS, drafts

SAMPLES = RESULTS / "sample"
PER_VOCABULARY, CONTROLS = 30, 8


def rank(item: str) -> str:
    return hashlib.sha256(("starter-wiktionary:" + item).encode()).hexdigest()


def shown(ipa: str) -> str:
    return re.sub(r"[/\[\]]", "", ipa).strip()


def main() -> None:
    rows = [json.loads(line) for line in open(RESULTS / "rows.jsonl", encoding="utf-8")]
    glosses = {}
    for v in {r["vocabulary"] for r in rows}:
        for w in drafts(v):
            glosses[(v, w["key"])] = (w["draft"].get("primaryGloss"), w["draft"]["senses"][0].get("definition") if w["draft"]["senses"] else "")
    chosen, key = collections.defaultdict(list), []
    for v in sorted({r["vocabulary"] for r in rows}):
        mine = [r for r in rows if r["vocabulary"] == v and r["wiktionary"] and r.get("e")]
        strata = {
            "mismatch": [r for r in mine if r["e"]["kind"] == "mismatch"],
            "close": [r for r in mine if r["e"]["kind"] == "close"],
            "stress": [r for r in mine if r["e"]["kind"] == "match" and r["stress"] == "differ"],
        }
        picked, left = [], PER_VOCABULARY
        sizes = {k: len(x) for k, x in strata.items()}
        for name in strata:
            take = min(len(strata[name]), max(round(left * sizes[name] / max(sum(sizes.values()), 1)), min(5, len(strata[name]))))
            picked += [(name, r) for r in sorted(strata[name], key=lambda r: rank(v + r["key"]))[:take]]
        picked = picked[:PER_VOCABULARY + 8]
        clean = [r for r in mine if r["e"]["kind"] == "match" and r["stress"] != "differ"]
        picked += [("control", r) for r in sorted(clean, key=lambda r: rank(v + r["key"]))[:CONTROLS]]
        picked += [("tone", r) for r in mine if r.get("tone", {}).get("tone") in ("wrong", "missing", "missing-some")]
        for name, r in picked:
            item = rank(f"{v}/{r['key']}/{name}")[:10]
            draft_first = int(rank(item)[:2], 16) % 2 == 0
            a, b = shown(r["c"].get("said") or r["ipa"]), shown(r["c"].get("nearest") or r["wiktionary"][0])
            if not draft_first:
                a, b = b, a
            gloss, definition = glosses[(v, r["key"])]
            chosen[v].append({"id": item, "headword": r["headword"], "lemma": r["lemma"], "pos": r["pos"],
                              "gloss": gloss, "definition": definition[:120], "A": a, "B": b})
            key.append({"id": item, "stratum": name, "draft": "A" if draft_first else "B", "vocabulary": v, "word": r["key"], "draftIpa": r["ipa"], "wiktionaryIpa": r["c"].get("nearest"),
                        "kindE": r["e"]["kind"], "stress": r["stress"], "pos": r["pos"]})
        gender = [r for r in rows if r["vocabulary"] == v and r["pos"] == "noun" and r["genderA"]["kind"] == "mismatch" and v != "nl-NL"]
        for r in gender:
            item = rank(f"{v}/{r['key']}/gender")[:10]
            draft_first = int(rank(item)[:2], 16) % 2 == 0
            w = " / ".join(r["wiktionaryGenders"] or r["genderA"]["attested"])
            if w == r["gender"]:
                continue
            a, b = (r["gender"], w) if draft_first else (w, r["gender"])
            chosen[v].append({"id": item, "headword": r["headword"], "lemma": r["lemma"], "pos": "noun (gender)", "gloss": glosses[(v, r["key"])][0],
                              "definition": "", "A": a, "B": b})
            key.append({"id": item, "stratum": "gender", "draft": "A" if draft_first else "B", "vocabulary": v, "word": r["key"], "draftIpa": r["gender"], "wiktionaryIpa": w})
    SAMPLES.mkdir(parents=True, exist_ok=True)
    for v, items in chosen.items():
        (SAMPLES / f"{v}.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
    (RESULTS / "key.jsonl").write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in key), encoding="utf-8")
    print({v: len(i) for v, i in chosen.items()}, sum(map(len, chosen.values())))


if __name__ == "__main__":
    main()
