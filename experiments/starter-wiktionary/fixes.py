"""Make `results/fixes.json` (every change, from and to) from the agreed errors, the fills and the hand list.

    .venv/bin/python experiments/starter-wiktionary/fixes.py          # write the list
    .venv/bin/python experiments/starter-wiktionary/fixes.py --apply  # apply it to data/starter

A correction is a transcription two blind reads agreed is wrong; its value is the reader's broad one, or the
hand value here where that loses a distinction the draft keeps. A fill is Wiktionary's transcription of the
vocabulary's variety for a word that had none. Applying checks every old value first and refuses the lot if
one has changed.
"""
import json
import re
import sys
from datetime import datetime, timezone

from common import RESULTS, STARTERS, VOCABULARIES, drafts

HAND = {  # (vocabulary, headword): value
    ("es-MX", "los pantalones"): "/pan.taˈlo.nes/", ("es-MX", "el sueldo"): "/ˈswel.do/",
    ("pl-PL", "pieniądze"): "/pjɛˈɲɔn.d͡zɛ/", ("ru", "выходные"): "/vɨxɐdˈnɨjə/", ("ru", "может быть"): "/ˈmoʐɨd bɨtʲ/",
    ("ru", "молодой"): "/məɫɐˈdoj/", ("ru", "голова"): "/ɡəɫɐˈva/", ("ru", "футболка"): "/fʊdˈboɫkə/",
    ("ru", "домашнее задание"): "/dɐˈmaʂnʲɪjə zɐˈdanʲɪjə/", ("ru", "холодильник"): "/xəɫɐˈdʲilʲnʲɪk/",
    ("ru", "обеспокоенный"): "/ɐbʲɪspɐˈkoɪn(ː)ɨj/", ("ko-KR", "호수"): "ho̞sʰu", ("ko-KR", "손가락"): "[sonk͈aɾak̚]",
    ("ko-KR", "관광객"): "/kwa̠n.ɡwa̠ŋ.ɡɛk̚/", ("ko-KR", "놀라다"): "noɭɭada", ("ko-KR", "스웨터"): "sɯwetʰʌ",
    ("ko-KR", "신호등"): "ɕinɦodɯŋ", ("id-ID", "telepon"): "/teˈlepɔn/", ("id-ID", "menelepon"): "/mə.neˈle.pɔn/",
    ("id-ID", "kereta api"): "/kəˈreta ˈapi/", ("de-DE", "lächeln"): "/ˈlɛçəln/", ("tr-TR", "dakika"): "/daciːˈka/",
    ("de-DE", "der Geburtstag"): "/ɡəˈbuːɐ̯tstaːk/", ("ar", "بَنَى"): "/ˈbanaː/",
}
# Headwords that show a plural and were transcribed as the singular (the headword rule), and lemmas that are
# not the word's: none of these was a disagreement with Wiktionary. And the new гостиница article's own slip.
DIRECT = [
    ("es-ES", "las escaleras", "ipa", "/eskaˈleɾa/", "/eskaˈleɾas/"), ("es-MX", "las escaleras", "ipa", "/es.kaˈle.ɾa/", "/es.kaˈle.ɾas/"),
    ("es-MX", "los papás", "ipa", "/paˈpa/", "/paˈpas/"), ("es-ES", "la cerveza", "lemma", "cervezas", "cerveza"),
    ("es-MX", "la cerveza", "lemma", "cervezas", "cerveza"), ("es-ES", "la carretera", "lemma", "carreterá", "carretera"),
    ("ru", "гостиница", "ipa", "/ɡɐˈsʲitʲɪnʲɪt͡sə/", "/ɡɐˈsʲtʲinʲɪt͡sə/"),
]


def styled(value: str, old: str) -> str:
    bare = value.strip().strip("/[]").replace("‿", " ")
    return f"/{bare}/" if old[:1] in "/" else f"[{bare}]" if old[:1] == "[" else bare


def broad(ipa: str, vocabulary: str) -> str:
    """Wiktionary's value for a word with none: without the marks of narrow detail."""
    bare = re.sub("[̩̯̟̠̝̞̹̜̺̍̈̽]", "", ipa.strip("/[]"))
    # A predictable onset, which the vocabulary's own transcriptions leave out.
    return "/" + re.sub(r"(^|\s)ʔ", r"\1", re.sub("ʔ(?=[ɓɗ])", "", bare)) + "/" if vocabulary == "vi-VN" else "/" + bare + "/"


def whole(headword: str, ipa: str) -> bool:
    """A phrase is looked up without its first word too, and then Wiktionary's value is of its last words
    only (`anh họ` → that of `họ`): a fill has to cover every word."""
    return len(ipa.strip("/[]").split()) == len(headword.split())


def build() -> list[dict]:
    words = {(v, w["key"]): w["draft"] for v in VOCABULARIES for w in drafts(v)}
    by_headword = {(v, d["headword"]): k for (v, k), d in words.items()}
    rows = {(r["vocabulary"], r["key"]): r for r in map(json.loads, open(RESULTS / "rows.jsonl", encoding="utf-8"))}
    out: dict[tuple, dict] = {}
    for name, why in (("agreed-errors-r13.jsonl", "two blind reads (rounds 1, 3)"), ("agreed-errors.jsonl", "two blind reads (round 2)")):
        for r in map(json.loads, open(RESULTS / name, encoding="utf-8")):
            at = (r["vocabulary"], r["word"])
            if at not in words:
                continue
            old = words[at]["ipa"]
            value = r.get("right") or r.get("right1") or r.get("right2")
            new = HAND.get((r["vocabulary"], words[at]["headword"])) or styled(value, old)
            out[(*at, "ipa")] = {"vocabulary": at[0], "key": at[1], "headword": words[at]["headword"], "field": "ipa", "from": old, "to": new, "why": why}
    for v in ("th-TH", "vi-VN", "hi-IN", "id-ID"):
        for (vv, k), d in words.items():
            r = rows.get((vv, k))
            if vv == v and not d["ipa"] and r and r["wiktionary"] and whole(d["headword"], r["wiktionary"][0]) and not r["ambiguous"]:
                out[(v, k, "ipa")] = {"vocabulary": v, "key": k, "headword": d["headword"], "field": "ipa", "from": None,
                                      "to": broad(r["wiktionary"][0], v), "why": "fill: Wiktionary, " + r["wiktionary"][0], "lemma": d["lemma"], "ambiguous": r["ambiguous"]}
    for v, headword, field, old, new in DIRECT:
        k = by_headword[(v, headword)]
        out[(v, k, field)] = {"vocabulary": v, "key": k, "headword": headword, "field": field, "from": old, "to": new, "why": "by hand"}
    return [f for f in out.values() if f["from"] != f["to"]]


def holder(draft: dict, field: str) -> tuple[dict, str]:
    """The record a field is on, and its name there: `senses[0].examples[0].text` is on that example."""
    *steps, name = re.findall(r"\w+", field)
    for step in steps:
        draft = draft[int(step) if step.isdigit() else step]
    return draft, name


def apply(path) -> None:
    """Apply a list of changes to `data/starter`, each checked against its old value first; nothing is written if
    one has changed."""
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    fixes, documents = json.loads(path.read_text(encoding="utf-8")), {}
    for f in fixes:
        file = STARTERS / f["vocabulary"] / "compose" / f"{f['key']}.json"
        documents.setdefault(file, json.loads(file.read_text(encoding="utf-8")))
        at_field, name = holder(documents[file]["draft"], f["field"])
        now = at_field[name]
        if now != f["from"]:
            sys.exit(f"{f['vocabulary']} {f['headword']}: {f['field']} is {now!r}, not {f['from']!r}; nothing written")
    for f in fixes:
        document = documents[STARTERS / f["vocabulary"] / "compose" / f"{f['key']}.json"]
        at_field, name = holder(document["draft"], f["field"])
        at_field[name] = f["to"]
        # The mark `build.py revet` leaves an article alone for.
        document.setdefault("handFixed", []).append({"field": f["field"], "from": f["from"], "to": f["to"], "why": f["why"], "at": at})
    for file, document in documents.items():
        file.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(len(fixes), "fixes in", len(documents), "articles")


def main() -> None:
    path = RESULTS / "fixes.json"
    if "--apply" not in sys.argv:
        fixes = build()
        path.write_text(json.dumps(fixes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        for f in fixes:
            print(f["vocabulary"], f["headword"], f["field"], f["from"], "→", f["to"], "" if not f["why"].startswith("fill") else f"(fill{' AMBIGUOUS' if f['ambiguous'] else ''})")
        print(len(fixes))
        return
    apply(path)


if __name__ == "__main__":
    main()
