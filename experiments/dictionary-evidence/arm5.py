"""Arm 5, no model: one etymology, the vocabulary's variety, a broad form covering the headword, else none.

    .venv/bin/python experiments/dictionary-evidence/arm5.py

5 picks from the raw records (`measure.py`'s `arm_c`), which carry the variety tags. 5b picks from what the app
has (`articles_for`): the entry is alone and lists one broad transcription. Writes `results/arm5.json`.
"""

from __future__ import annotations

import collections
import json
import sys

import evidence  # first: it puts the sibling experiment on the path
from evidence import RESULTS, SETS, common, drafts, entries_for, jsonl, same, tail
import measure

from acervo.services.capture.dictionary_check import attested


def whole(at, key: str) -> bool:
    """A phrase looked up without its first word answers for the last words only; a noun's article may go."""
    d = drafts[at]["draft"]
    words = d["headword"].split()
    return len(key.split()) >= len(words) or d["headword"] != d["lemma"]


def picked(at, records, config) -> str | None:
    word = drafts[at]
    info = measure.arm_c(word, records, config)
    ipas = [i for i in info.get("ipas", []) if i.startswith("/")]
    return ipas[0] if info.get("why") == "ok" and not info["ambiguous"] and ipas and whole(at, info["key"]) else None


def picked_app(at) -> str | None:
    entries = entries_for(at)
    if len({tuple(e["ipas"]) for e in entries}) != 1 or not whole(at, entries[0]["key"]):
        return None
    broad = [i for i in entries[0]["ipas"] if i.startswith("/")]
    return broad[0] if len(broad) == 1 else None


def main() -> None:
    config_all = measure.CONFIG["vocabularies"]
    by_language: dict = {}
    for vocabulary, language in common.VOCABULARIES.items():
        records = collections.defaultdict(list)
        path = common.RECORDS / f"{language}.jsonl"
        if not path.exists():
            sys.exit(f"{path.name} is missing: run extract.py in starter-wiktionary first")
        for line in open(path, encoding="utf-8"):
            r = json.loads(line)
            r["senses"] = [{"tags": r["senseTags"]}]
            records[r["word"]].append(r)
        by_language[vocabulary] = (records, config_all[vocabulary])
    out: dict = {"5": {}, "5b": {}}
    for name in ("trap", "gain", "neutral"):
        for item in jsonl(SETS / f"{name}.jsonl"):
            at = (item["vocabulary"], item["key"])
            records, config = by_language[at[0]]
            for label, value in (("5", picked(at, records, config)), ("5b", picked_app(at))):
                kind = "none"
                if value:
                    said = tail(value, item["covers"]) if item.get("covers") else value
                    truth = tail(item["truth"], item["covers"]) if item.get("covers") else item["truth"]
                    kind = "right" if same(said, truth, at[0]) else "wrong" if name == "trap" and same(said, item["wrong"], at[0]) else "other"
                out[label].setdefault(name, {})["/".join(at)] = kind
    (RESULTS / "arm5.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    for label in out:
        for name, kinds in out[label].items():
            print(label, name, dict(collections.Counter(kinds.values())), "of", len(kinds))
            by = collections.Counter((k.split("/")[0], x) for k, x in kinds.items())
            if name == "gain":
                print("   gain per vocabulary (right, of set):", {v: f"{by[(v, 'right')]}/{sum(by[(v, x)] for x in ('right', 'other', 'none'))}" for v in sorted({k.split('/')[0] for k in kinds})})


if __name__ == "__main__":
    main()
