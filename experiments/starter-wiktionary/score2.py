"""Round 2: where two blind readers agree, and what that says. Writes `results/scores2.md` and
`results/agreed-errors.jsonl` (both readers: the draft is wrong)."""
import collections, json
from common import RESULTS, VOCABULARIES

#: Read from rows made before the field was repaired, so the value shown was not the starter's.
STALE = {("ru", "noun-cb091370")}
key = {k["id"]: k for k in map(json.loads, open(RESULTS / "key2.jsonl", encoding="utf-8"))}
items = {i["id"]: i for v in VOCABULARIES if (RESULTS / "sample2" / f"{v}.jsonl").exists()
         for i in map(json.loads, open(RESULTS / "sample2" / f"{v}.jsonl", encoding="utf-8"))}
read = [{}, {}]
for n, r in enumerate(("r1", "r2")):
    for v in VOCABULARIES:
        p = RESULTS / "labels2" / r / f"{v}.jsonl"
        if p.exists():
            for l in map(json.loads, open(p, encoding="utf-8")):
                read[n][l["id"]] = l


def who(label, k):
    return ("draft" if label["verdict"] == k["draft"] else "wiktionary") if label["verdict"] in ("A", "B") else label["verdict"]


pairs, table, agreed, split = collections.Counter(), collections.defaultdict(collections.Counter), [], []
for i, k in key.items():
    if (k["vocabulary"], k["word"]) in STALE or i not in read[0] or i not in read[1]:
        continue
    a, b = who(read[0][i], k), who(read[1][i], k)
    pairs[(a, b)] += 1
    result = a if a == b else "split"
    table[(k["stratum"], "all")][result] += 1
    table[("by vocabulary", k["vocabulary"])][result] += 1
    row = {**{x: k[x] for x in ("vocabulary", "word", "stratum", "draftIpa", "wiktionaryIpa")}, "headword": items[i]["headword"],
           "r1": a, "r2": b, "right1": read[0][i].get("right"), "right2": read[1][i].get("right"), "why1": read[0][i].get("why"), "why2": read[1][i].get("why")}
    if a == b and a in ("wiktionary", "neither"):
        agreed.append(row)
    elif a != b and {"wiktionary", "neither"} & {a, b}:
        split.append(row)
total = sum(pairs.values()); same = sum(n for (a, b), n in pairs.items() if a == b)
pa = same / total
kinds = {x for p in pairs for x in p}
pe = sum(sum(n for (a, _), n in pairs.items() if a == x) * sum(n for (_, b), n in pairs.items() if b == x) for x in kinds) / total ** 2
out = ["# Round 2: two blind readers", "", f"{total} items, agreement {same} ({100 * pa:.1f}%), Cohen's kappa {(pa - pe) / (1 - pe):.2f}. "
       "Both readers are the same model, so agreement measures steadiness, not correctness.", "",
       "| stratum | items | both readers: draft wrong | draft right | both fine | neither | unsure | split |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
for (s, x), c in table.items():
    if x == "all":
        out.append(f"| {s} | {sum(c.values())} | " + " | ".join(str(c[k]) for k in ("wiktionary", "draft", "both", "neither", "unsure", "split")) + " |")
out += ["", "| vocabulary | items | draft wrong | draft right | both fine | neither | split |", "| --- | --- | --- | --- | --- | --- | --- |"]
for (s, x), c in table.items():
    if s == "by vocabulary":
        out.append(f"| {x} | {sum(c.values())} | " + " | ".join(str(c[k]) for k in ("wiktionary", "draft", "both", "neither", "split")) + " |")
for title, rows in (("Agreed: the draft is wrong", agreed), ("Split, one reader says the draft is wrong", split)):
    out += ["", f"## {title} ({len(rows)})", ""]
    out += [f"- {r['vocabulary']} {r['headword']} ({r['stratum']}): `{r['draftIpa']}` / `{r['wiktionaryIpa']}` → {r['right1']} ; {r['right2']} ({r['why1']})" for r in rows]
(RESULTS / "scores2.md").write_text("\n".join(out) + "\n", encoding="utf-8")
(RESULTS / "agreed-errors.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in agreed), encoding="utf-8")
print("\n".join(out))
