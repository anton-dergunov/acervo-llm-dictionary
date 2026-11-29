"""Round 3: a second blind reader for what one reader decided in round 1, under the headword rule.

Every round-1 item that was not `both` (and every tone item), hidden among 60 that were, with A and B
ordered afresh. Two files, `a` and `b`, so two readers share the work.
"""
import json
from common import RESULTS, VOCABULARIES
from sample import rank, shown

ov = json.loads((RESULTS.parent / "reread.json").read_text(encoding="utf-8"))
rows = {(r["vocabulary"], r["key"]): r for r in map(json.loads, open(RESULTS / "rows.jsonl", encoding="utf-8"))}
labels, items = {}, {}
for v in VOCABULARIES:
    if (RESULTS / "labels" / f"{v}.jsonl").exists():
        labels.update({l["id"]: ov.get(l["id"], l)["verdict"] for l in map(json.loads, open(RESULTS / "labels" / f"{v}.jsonl", encoding="utf-8"))})
        items.update({i["id"]: i for i in map(json.loads, open(RESULTS / "sample" / f"{v}.jsonl", encoding="utf-8"))})
keys, seen = [], set()
chosen = [k for k in map(json.loads, open(RESULTS / "key.jsonl", encoding="utf-8")) if k["stratum"] != "gender"]
wanted = [k for k in chosen if labels[k["id"]] != "both" or k["stratum"] == "tone"]
filler = sorted((k for k in chosen if labels[k["id"]] == "both" and k["stratum"] not in ("control", "tone")), key=lambda k: rank("3" + k["id"]))[:60]
out = {"a": [], "b": []}
for k in sorted(wanted + filler, key=lambda k: rank("3o" + k["id"])):
    at = (k["vocabulary"], k["word"])
    if at in seen:
        continue
    seen.add(at)
    i, item = items[k["id"]], rank("round3/" + k["id"])[:10]
    first = int(rank(item)[:2], 16) % 2 == 0
    r = rows[at]
    d, w = shown(r["c"].get("said") or k["draftIpa"]), shown(k["wiktionaryIpa"])
    part = "a" if k["vocabulary"] in ("es-ES", "es-MX", "pt-BR", "it-IT", "fr-FR", "de-DE", "nl-NL", "en-US", "pl-PL", "ru") else "b"
    out[part].append({"id": item, "vocabulary": k["vocabulary"], "headword": i["headword"], "pos": i["pos"], "gloss": i["gloss"],
                      "definition": i["definition"][:100], "A": d if first else w, "B": w if first else d})
    keys.append({**k, "id": item, "round1": k["id"], "draft": "A" if first else "B", "filler": k in filler})
(RESULTS / "sample3").mkdir(exist_ok=True)
(RESULTS / "labels3").mkdir(exist_ok=True)
for part, lines in out.items():
    (RESULTS / "sample3" / f"{part}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
(RESULTS / "key3.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in keys), encoding="utf-8")
print({p: len(x) for p, x in out.items()})
