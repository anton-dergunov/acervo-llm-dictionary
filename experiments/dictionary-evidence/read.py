"""The blind read: every distinct answer that is neither the truth nor the value it must not take, beside the truth.

    .venv/bin/python experiments/dictionary-evidence/read.py          # results/blind/items-<n>.jsonl and key.jsonl

A and B are the answer and the reference in an order fixed by a hash; readers see neither the model, the arm nor
which is which. Two readers label the same items (`labels/r1-*.jsonl`, `r2-*.jsonl`) by `starter-wiktionary/labelling2.md`.
"""

from __future__ import annotations

import sys

from evidence import RESULTS, drafts, jsonl, rank, tail, tokens, write_jsonl
import score

BLIND, PARTS = RESULTS / "blind", 4


def shown(ipa: str) -> str:
    return ipa.strip().strip("/[]").strip()


def identity(name: str, v: str, k: str, ipa: str) -> str:
    phones, stress = tokens(ipa, v)
    return f"{name}/{v}/{k}/{' '.join(phones)}/{stress}"


def pool() -> dict[str, dict]:
    found: dict[str, dict] = {}
    for a in jsonl(RESULTS / "answers.jsonl"):
        item = score.ITEMS[a["set"]].get((a["vocabulary"], a["key"]))
        if item is None or not a.get("ipa") or a["set"] == "fragment":
            continue
        if score.classify(a["set"], item, a["ipa"]) in ("own", "other candidate", "other"):
            name = identity("read", a["vocabulary"], a["key"], a["ipa"])
            found.setdefault(name, {"vocabulary": a["vocabulary"], "key": a["key"], "ipa": a["ipa"], "truth": item["truth"], "item": item})
    return found


def main() -> None:
    items, keys = [], []
    for name, x in sorted(pool().items(), key=lambda p: rank("order" + p[0])):
        v, d = x["vocabulary"], drafts[(x["vocabulary"], x["key"])]["draft"]
        answer, truth = x["ipa"], x["truth"]
        first = rank("ab" + name) % 2 == 0
        a, b = (answer, truth) if first else (truth, answer)
        ident = f"{rank('id' + name):012x}"
        sense = d["senses"][0] if d["senses"] else {}
        items.append({"id": ident, "vocabulary": v, "headword": d["headword"], "pos": d["pos"], "gloss": d.get("primaryGloss"),
                      "definition": (sense.get("definition") or "")[:100], "A": shown(a), "B": shown(b)})
        keys.append({"id": ident, "answer": "A" if first else "B", "identity": name})
    for n in range(PARTS):
        write_jsonl(BLIND / f"items-{n + 1}.jsonl", items[n::PARTS])
    write_jsonl(BLIND / "key.jsonl", keys)
    print(len(items), [len(items[n::PARTS]) for n in range(PARTS)], len({i["id"] for i in items}))


if __name__ == "__main__":
    main()
