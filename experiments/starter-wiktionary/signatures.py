"""Which kinds of edit are real errors: per vocabulary, the disagreement's edits (arm E) grouped by what
changes, with how many words of the vocabulary have that signature and what the labels said of the read ones."""
import collections, json
from common import RESULTS, VOCABULARIES

rows = {(r["vocabulary"], r["key"]): r for r in (json.loads(l) for l in open(RESULTS / "rows.jsonl", encoding="utf-8"))}
key = [json.loads(l) for l in open(RESULTS / "key.jsonl", encoding="utf-8")]
ov = json.loads((RESULTS.parent / "reread.json").read_text())
labels = {}
for v in VOCABULARIES:
    p = RESULTS / "labels" / f"{v}.jsonl"
    if p.exists():
        for l in map(json.loads, open(p, encoding="utf-8")):
            labels[l["id"]] = ov.get(l["id"], l)["verdict"]


def signature(r) -> str:
    e = r.get("e")
    if not e or e["kind"] == "match":
        return "stress" if r.get("stress") == "differ" else ""
    pairs = {tuple(sorted((a or "∅", b or "∅"))) for a, b in e["edits"]}
    return " ".join(f"{a}/{b}" for a, b in sorted(pairs))


# one row per vocabulary and signature
tab = collections.defaultdict(lambda: collections.Counter())
for (v, _), r in rows.items():
    s = signature(r)
    if s:
        tab[(v, s)]["pop"] += 1
for k in key:
    if k["stratum"] in ("control", "tone", "gender"):
        continue
    r = rows[(k["vocabulary"], k["word"])]
    s = signature(r)
    if not s:
        continue
    verdict = labels.get(k["id"])
    if verdict is None:
        continue
    who = ("draft" if verdict == k["draft"] else "wikt") if verdict in ("A", "B") else "both/unsure"
    tab[(v := k["vocabulary"], s)][who] += 1
out = ["# Disagreements by what changes", "", "Population, then the labels of the read ones: `wikt` = the draft is wrong.", ""]
for v in VOCABULARIES:
    got = sorted(((s, c) for (vv, s), c in tab.items() if vv == v and (c["pop"] >= 2 or c["wikt"])), key=lambda x: (-x[1]["pop"]))
    if not got:
        continue
    out += [f"## {v}", "", "| edit | words | wikt | draft | both or unsure |", "| --- | --- | --- | --- | --- |"]
    out += [f"| {s} | {c['pop']} | {c['wikt']} | {c['draft']} | {c['both/unsure']} |" for s, c in got[:18]] + [""]
(RESULTS / "signatures.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))
