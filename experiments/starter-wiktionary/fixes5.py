"""Make `results/fixes5.json` (round 5): the starter words that had no reading; `--apply` writes them to data/starter.

    .venv/bin/python experiments/starter-wiktionary/fixes5.py          # write the list
    .venv/bin/python experiments/starter-wiktionary/fixes5.py --apply  # apply it

The app works a Thai reading out from the transcription and an Arabic one from the spelling
(`experiments/computed-readings/`). These transcriptions were missing, malformed or short of a tone, and one
Arabic word was spelled without the mark for its long ā. The values are Wiktionary's, written as the drafts are.
"""
import json
import sys

from common import RESULTS, drafts
from fixes import apply

WIKTIONARY = {
    "กระจก": "/krà.tɕòk/", "กระต่าย": "/krà.tàːj/", "จมูก": "/tɕà.mùːk/", "จักรยาน": "/tɕàk.krà.jaːn/", "ชนบท": "/tɕʰon.ná.bòt/",
    "ชนะ": "/tɕʰá.náʔ/", "ถนน": "/tʰà.nǒn/", "น้ำผลไม้": "/náːm pʰǒn.lá.máːj/", "พยาบาล": "/pʰá.jaː.baːn/", "ภรรยา": "/pʰan.rá.jaː/",
    "มหาวิทยาลัย": "/má.hǎː.wít.tʰá.jaː.laj/", "มะเขือเทศ": "/má.kʰɯ̌a.tʰêːt/", "สงบ": "/sà.ŋòp/", "อร่อย": "/ʔà.rɔ̀j/",
    "แสงสว่าง": "/sɛ̌ːŋ.sà.wàːŋ/", "โทรศัพท์": "/tʰoː.rá.sàp/", "ทำอาหาร": "/tʰam ʔaː.hǎːn/", "เมนู": "/meː.nuː/",
}
# Not in Wiktionary as they are: (value, what it was put together from).
PARTS = {
    "สีฟ้า": ("/sǐː.fáː/", "สี + ฟ้า"), "หัวมุมถนน": ("/hǔa.mum tʰà.nǒn/", "หัวมุม + ถนน"), "สีเขียว": ("/sǐː.kʰǐaw/", "สี + เขียว"),
    "สีเหลือง": ("/sǐː.lɯ̌aŋ/", "สี + เหลือง"), "พาสต้า": ("/pʰáːs.tâː/", "its other spelling, พาสตา"),
}
OLD, NEW = "لَكِن", "لٰكِن"  # with its last mark left off, so that لَكِنَّ in the notes follows


def build() -> list[dict]:
    out = []
    for word in drafts("th-TH"):
        d = word["draft"]
        if d["headword"] in WIKTIONARY:
            to, why = WIKTIONARY[d["headword"]], "Wiktionary; the transcription left out a tone or was malformed"
        elif d["headword"] in PARTS:
            to, parts = PARTS[d["headword"]]
            why = f"Wiktionary, put together from {parts}"
        else:
            continue
        out.append({"vocabulary": "th-TH", "key": word["key"], "headword": d["headword"], "field": "ipa", "from": d["ipa"], "to": to, "why": why})
    assert len(out) == len(WIKTIONARY) + len(PARTS), len(out)
    (word,) = [w for w in drafts("ar") if w["draft"]["headword"].startswith(OLD)]
    d = word["draft"]
    example = d["senses"][0]["examples"][0]
    for field, old in (("headword", d["headword"]), ("lemma", d["lemma"]), ("notes", d["notes"]),
                       ("senses[0].examples[0].text", example["text"]), ("senses[0].examples[0].matchedForm", example["matchedForm"])):
        new = [line.replace(OLD, NEW) for line in old] if isinstance(old, list) else old.replace(OLD, NEW)
        assert new != old, field
        out.append({"vocabulary": "ar", "key": word["key"], "headword": d["headword"], "field": field, "from": old, "to": new,
                    "why": "spelled with the mark for its long ā, as the starter writes هٰذَا"})
    return out


def main() -> None:
    path = RESULTS / "fixes5.json"
    if "--apply" in sys.argv:
        apply(path)
        return
    fixes = build()
    path.write_text(json.dumps(fixes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f in fixes:
        print(f["vocabulary"], f["headword"], f["field"], f["from"], "→", f["to"])
    print(len(fixes))


if __name__ == "__main__":
    main()
