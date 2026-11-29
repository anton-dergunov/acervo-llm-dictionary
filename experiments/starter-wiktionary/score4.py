"""Round 4: where two blind readers agree. Writes `results/scores4.md` and `results/agreed-errors4.jsonl`."""

from __future__ import annotations

import collections
import json

from common import RESULTS, VOCABULARIES

key = {k["id"]: k for k in map(json.loads, open(RESULTS / "key4.jsonl", encoding="utf-8"))}
items = {i["id"]: i for v in VOCABULARIES if (RESULTS / "sample4" / f"{v}.jsonl").exists()
         for i in map(json.loads, open(RESULTS / "sample4" / f"{v}.jsonl", encoding="utf-8"))}
read: list[dict] = [{}, {}]
for n, r in enumerate(("r1", "r2")):
    for v in VOCABULARIES:
        path = RESULTS / "labels4" / r / f"{v}.jsonl"
        if path.exists():
            for label in map(json.loads, open(path, encoding="utf-8")):
                read[n][label["id"]] = label
missing = [i for i in key if i not in read[0] or i not in read[1]]
assert not missing, f"{len(missing)} items without two labels"


def who(label: dict, k: dict) -> str:
    """`draft`: the draft's side is right; `other`: eSpeak's, or the planted, side is."""
    return ("draft" if label["verdict"] == k["draft"] else "other") if label["verdict"] in ("A", "B") else label["verdict"]


pairs, table, agreed, split = collections.Counter(), collections.defaultdict(collections.Counter), [], []
planted = collections.Counter()
for i, k in key.items():
    a, b = who(read[0][i], k), who(read[1][i], k)
    result = a if a == b else "split"
    if k["stratum"] == "planted":
        planted["both readers keep the true word" if a == b == "draft" else "one reader" if "draft" in (a, b) else "neither reader"] += 1
        continue
    pairs[(a, b)] += 1
    table[(k["stratum"], "all")][result] += 1
    table[("by vocabulary", k["vocabulary"])][result] += 1
    row = {**{x: k[x] for x in ("vocabulary", "word", "stratum", "draftIpa", "draftShown", "otherShown")}, "headword": items[i]["headword"],
           "r1": a, "r2": b, "right1": read[0][i].get("right"), "right2": read[1][i].get("right"),
           "why1": read[0][i].get("why"), "why2": read[1][i].get("why")}
    if a == b and a in ("other", "neither"):
        agreed.append(row)
    elif a != b and {"other", "neither"} & {a, b}:
        split.append(row)
total = sum(pairs.values())
same = sum(n for (a, b), n in pairs.items() if a == b)
kinds = {x for p in pairs for x in p}
pe = sum(sum(n for (a, _), n in pairs.items() if a == x) * sum(n for (_, b), n in pairs.items() if b == x) for x in kinds) / total ** 2
out = ["# Round 4: two blind readers, the residue against eSpeak", "",
       f"{total} items (the planted ones apart), agreement {same} ({100 * same / total:.1f}%), Cohen's kappa {(same / total - pe) / (1 - pe):.2f}. "
       "Both readers are the same model, so agreement measures steadiness, not correctness.", "",
       "Planted errors (a word that matches Wiktionary with one phone changed): " + ", ".join(f"{k} {n}" for k, n in planted.most_common()) + ".", "",
       "| stratum | items | both: draft wrong | draft right | both fine | neither | unsure | split |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
for (s, x), c in table.items():
    if x == "all":
        out.append(f"| {s} | {sum(c.values())} | " + " | ".join(str(c[k]) for k in ("other", "draft", "both", "neither", "unsure", "split")) + " |")
out += ["", "| vocabulary | items | draft wrong | draft right | both fine | neither | unsure | split |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
for (s, x), c in table.items():
    if s == "by vocabulary":
        out.append(f"| {x} | {sum(c.values())} | " + " | ".join(str(c[k]) for k in ("other", "draft", "both", "neither", "unsure", "split")) + " |")
for title, rows in (("Agreed: the draft is wrong", agreed), ("Split, one reader says the draft is wrong", split)):
    out += ["", f"## {title} ({len(rows)})", ""]
    out += [f"- {r['vocabulary']} {r['headword']}: `{r['draftIpa']}` shown `{r['draftShown']}`, other `{r['otherShown']}` → {r['right1']} ; {r['right2']} ({r['why1']} / {r['why2']})" for r in rows]
(RESULTS / "scores4.md").write_text("\n".join(out) + "\n", encoding="utf-8")
(RESULTS / "agreed-errors4.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in agreed), encoding="utf-8")
print("\n".join(out))
