"""Round 2 of the blind read: everything round 1 left, read twice, by readers who know the headword rule.

Per vocabulary: every disagreement not read in round 1; every correction that moved an IPA away from
Wiktionary into `close` or `mismatch`; every noun whose headword is another form than its lemma; and 16 more
matching controls. A and B are ordered by a hash; `key2.jsonl` says which is the draft's.
"""

from __future__ import annotations

import collections
import json

from common import RESULTS, drafts
from sample import rank, shown

OUT, CONTROLS = RESULTS / "sample2", 16
ORDER = ("match", "stress-only", "vowels-agree", "close", "mismatch")


def main() -> None:
    rows = [json.loads(line) for line in open(RESULTS / "rows.jsonl", encoding="utf-8")]
    read = {(k["vocabulary"], k["word"]) for k in map(json.loads, open(RESULTS / "key.jsonl", encoding="utf-8"))}
    OUT.mkdir(exist_ok=True)
    keys, counts = [], collections.Counter()
    for v in sorted({r["vocabulary"] for r in rows if r.get("e")}):
        about = {w["key"]: (w["draft"].get("primaryGloss"), (w["draft"]["senses"] or [{}])[0].get("definition", "")) for w in drafts(v)}
        mine = [r for r in rows if r["vocabulary"] == v and r.get("e") and r["wiktionary"]]
        picked: dict[str, tuple[str, dict]] = {}
        for r in mine:
            before, after = r.get("beforeC", {}).get("kind"), r["d"][-1]["kind"]
            worse = (r.get("before") and r["before"]["ipa"] != r["ipa"] and before in ORDER and after in ("close", "mismatch")
                     and ORDER.index(after) > ORDER.index(before))
            head, lemma = r["headword"].split(), (r["lemma"] or "").split()
            inflected = (r["pos"] == "noun" and head and lemma and head[-1] != lemma[-1] and len(head) - len(lemma) in (0, 1)
                         and "'" not in r["headword"] and "’" not in r["headword"])
            disagrees = r["e"]["kind"] != "match" or r["stress"] == "differ"
            if inflected:
                picked[r["key"]] = ("inflected", r)
            elif worse:
                picked[r["key"]] = ("regression", r)
            elif disagrees and (v, r["key"]) not in read:
                picked[r["key"]] = ("disagreement", r)
        clean = [r for r in mine if r["key"] not in picked and (v, r["key"]) not in read
                 and r["e"]["kind"] == "match" and r["stress"] != "differ"]
        for r in sorted(clean, key=lambda r: rank("2" + v + r["key"]))[:CONTROLS]:
            picked[r["key"]] = ("control", r)
        lines = []
        for k, (name, r) in sorted(picked.items(), key=lambda x: rank("2o" + v + x[0])):
            item = rank(f"round2/{v}/{k}")[:10]
            draft_first = int(rank(item)[:2], 16) % 2 == 0
            a, b = shown(r["c"]["said"]), shown(r["c"]["nearest"])
            gloss, definition = about[k]
            lines.append({"id": item, "headword": r["headword"], "lemma": r["lemma"], "pos": r["pos"], "gloss": gloss,
                          "definition": definition[:100], "A": a if draft_first else b, "B": b if draft_first else a})
            keys.append({"id": item, "vocabulary": v, "word": k, "stratum": name, "draft": "A" if draft_first else "B",
                         "draftIpa": r["ipa"], "wiktionaryIpa": r["c"]["nearest"]})
            counts[name] += 1
        (OUT / f"{v}.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in lines), encoding="utf-8")
        print(v, len(lines), end="; ")
    (RESULTS / "key2.jsonl").write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in keys), encoding="utf-8")
    print("\n", dict(counts), len(keys))


if __name__ == "__main__":
    main()
