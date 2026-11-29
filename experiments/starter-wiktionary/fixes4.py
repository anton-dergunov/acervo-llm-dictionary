"""Make `results/fixes4.json` (round 4) from the agreed errors and the fills; `--apply` writes them to data/starter.

    .venv/bin/python experiments/starter-wiktionary/fixes4.py          # write the list
    .venv/bin/python experiments/starter-wiktionary/fixes4.py --apply  # apply it

A correction is a transcription two blind readers agreed is wrong, in the notation its draft is written in. A
fill is the words of a headword in Wiktionary, put together, which eSpeak agrees with (or, where it does
not, both readers do).
"""
import json
import re
import sys

import tones
from common import RESULTS, VOCABULARIES, drafts
from fixes import apply

HAND = {
    ("ar", "بِطَانِيَّة"): "/bi.tˤaːˈnij.ja/", ("el-GR", "ντροπιασμένος"): "/dropçaˈzmenos/", ("el-GR", "ήσυχος"): "/ˈi.si.xos/",
    ("hi-IN", "जैकेट"): "/ˈdʒɛːkeːʈ/", ("hi-IN", "स्वेटर"): "/sʋeːʈəɾ/",
    ("nl-NL", "nodig hebben"): "/ˈnoːdəx ˈhɛbə(n)/", ("nl-NL", "de verkoudheid"): "/vərˈkʌut.ɦɛi̯t/",
    ("pt-BR", "sentir saudades"): "/sẽ.ˈtʃiʁ saw.ˈda.dʒis/", ("pt-BR", "com sede"): "/kõ ˈsedʒi/", ("tr-TR", "hiçbir zaman"): "/ˈhitʃ.biɾ za.man/",
    ("vi-VN", "tàu hỏa"): "/taw˨˩ hwaː˧˩/", ("vi-VN", "cảm ơn"): "/kaːm˧˩˧ əːn˧˧/", ("vi-VN", "taxi"): "/tak̚˧˦ si˧˧/",
}


def build() -> list[dict]:
    words = {(v, w["key"]): w["draft"] for v in VOCABULARIES for w in drafts(v)}
    labels = [{}, {}]
    for n, r in enumerate(("r1", "r2")):
        for path in (RESULTS / "labels4" / r).glob("*.jsonl"):
            labels[n].update({x["id"]: x for x in map(json.loads, open(path, encoding="utf-8"))})
    key = {(k["vocabulary"], k["word"]): k for k in map(json.loads, open(RESULTS / "key4.jsonl", encoding="utf-8")) if k["stratum"] == "fill"}
    out = []
    for r in map(json.loads, open(RESULTS / "agreed-errors4.jsonl", encoding="utf-8")):
        d = words[(r["vocabulary"], r["word"])]
        out.append({"vocabulary": r["vocabulary"], "key": r["word"], "headword": d["headword"], "field": "ipa", "from": r["draftIpa"],
                    "to": HAND[(r["vocabulary"], d["headword"])], "why": "two blind reads of the disagreement with eSpeak NG (round 4)"})
    for f in json.loads((RESULTS / "fills4.json").read_text(encoding="utf-8")):
        if f["state"] == "agree":
            why = "eSpeak NG agrees"
        elif f["state"] == "read":
            k = key[(f["vocabulary"], f["key"])]
            verdicts = {labels[n][k["id"]]["verdict"] for n in (0, 1)}
            if not (verdicts <= {"both"} or verdicts == {k["draft"]}):
                continue
            why = "two blind reads"
        else:
            continue
        if f["vocabulary"] == "vi-VN":
            got = [tones.vi_tone(s) for s in tones.syllables(f["value"])]
            assert got == tones.vi_spelled(f["headword"]), (f["headword"], got)
        out.append({"vocabulary": f["vocabulary"], "key": f["key"], "headword": f["headword"], "field": "ipa", "from": None, "to": f["value"],
                    "why": f"fill: Wiktionary, its words ({' '.join(re.sub('[/\\[\\]]', '', p) for p in f['parts'])}), {why}"})
    return out


def main() -> None:
    path = RESULTS / "fixes4.json"
    if "--apply" in sys.argv:
        apply(path)
        return
    fixes = build()
    path.write_text(json.dumps(fixes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f in fixes:
        print(f["vocabulary"], f["headword"], f["from"], "→", f["to"], "|", f["why"])
    print(len(fixes))


if __name__ == "__main__":
    main()
