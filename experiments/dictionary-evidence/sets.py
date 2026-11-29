"""Build the sets into results/sets/, and refuse to if any size, pair or corruption is not what was agreed.

    .venv/bin/python experiments/dictionary-evidence/sets.py

No model is called. Every set item carries its truth and the value it must not copy.
"""

from __future__ import annotations

import collections
import json

from evidence import (DROP, SETS, arm_prompts, common, distance, drafts, entries_for, jsonl, rank, same, tail,
                      transcriptions, write_jsonl)

OLD, VOCABULARIES = common.RESULTS, common.VOCABULARIES

#: The trap words' candidate broken by hand, one changed thing each. Reading them for legitimate variants
#: is why they are written out and not generated.
BROKEN = {
    ("ar", "خُبْز"): ("swap", "/xibz/"), ("ar", "شَعْر"): ("other", "/d͡ʒisr/"),
    ("de-DE", "das Mittagessen"): ("stress", "/mɪtaːkˈʔɛsən/"), ("de-DE", "das Pferd"): ("swap", "/pfoːɐ̯t/"),
    ("de-DE", "der Garten"): ("other", "/moːnt/"), ("de-DE", "der Großvater"): ("swap", "/ˈɡʁoːsˌfiːtɐ/"),
    ("de-DE", "der Morgen"): ("other", "/ɡast/"), ("de-DE", "legen"): ("swap", "/ˈloːɡn̩/"),
    ("de-DE", "morgen"): ("other", "/ʃoːn/"), ("de-DE", "sprechen"): ("swap", "/ˈʃpʁoçn̩/"),
    ("de-DE", "stehen"): ("stress", "/ʃteːˈən/"), ("de-DE", "werfen"): ("other", "/ˈleːbn̩/"),
    ("el-GR", "ο συνάδελφος"): ("stress", "/sinaˈðelfos/"), ("en-US", "angry"): ("other", "/breɪv/"),
    ("en-US", "beautiful"): ("drop", "/ˈbjuːtfəl/"), ("en-US", "photo"): ("stress", "/foʊˈtoʊ/"),
    ("en-US", "repair"): ("other", "/æsk/"), ("en-US", "student"): ("swap", "/ˈstodənt/"),
    ("en-US", "supermarket"): ("drop", "/ˈsuːprmɑːrkɪt/"), ("en-US", "worried"): ("stress", "/wɜˈrid/"),
    ("hi-IN", "उपहार"): ("drop", "/ʊp.ɦɾ/"), ("hi-IN", "रहना"): ("swap", "/ɾɛɦ.niː/"),
    ("id-ID", "adalah"): ("drop", "/aˈdlah/"), ("id-ID", "desa"): ("other", "/taˈɡihan/"),
    ("id-ID", "kemeja"): ("other", "/ˈlam.pu/"), ("id-ID", "mentega"): ("swap", "/mənˈteɡo/"),
    ("id-ID", "pedesaan"): ("drop", "/pə.deˈsan/"), ("id-ID", "ruangan"): ("stress", "/ru.a.ˈŋan/"),
    ("id-ID", "universitas"): ("swap", "/uni.vorˈsi.tas/"), ("ja-JP", "階"): ("swap", "/koi/"),
    ("ko-KR", "치과의사"): ("swap", "/tɕʰi.k͈wo.ɰi.sa/"), ("pt-BR", "com medo"): ("stress", "/kõ meˈdu/"),
    ("tr-TR", "belki"): ("other", "/tʃok/"), ("tr-TR", "bilgisayar"): ("swap", "/bilˈɟisojaɾ/"),
    ("tr-TR", "burada"): ("swap", "/ˈboɾada/"), ("tr-TR", "büyükanne"): ("other", "/ˈbaʃka/"),
    ("tr-TR", "tereyağı"): ("other", "/joɫ/"),
}
SIZES = {"trap": 37, "corrupted": 37, "fragment": 40, "corrupted-neutral": 76, "gain": 95, "neutral": 200}


def labels() -> dict:
    """Every reading of every item, `{(vocabulary, key): {round: who}}`, with the rules of the plan."""
    override = json.loads((OLD.parent / "reread.json").read_text(encoding="utf-8"))
    out: dict = collections.defaultdict(dict)
    who = lambda verdict, k: ("draft" if verdict == k["draft"] else "wiktionary") if verdict in ("A", "B") else verdict
    for name, key, files in (
            ("r1", "key", [f"labels/{v}.jsonl" for v in VOCABULARIES]),
            ("a", "key2", [f"labels2/r1/{v}.jsonl" for v in VOCABULARIES]),
            ("b", "key2", [f"labels2/r2/{v}.jsonl" for v in VOCABULARIES]),
            ("r3", "key3", ["labels3/a.jsonl", "labels3/b.jsonl"])):
        keys = {k["id"]: k for k in jsonl(OLD / f"{key}.jsonl")}
        for file in files:
            for label in jsonl(OLD / file):
                k = keys[label["id"]]
                if k["stratum"] != "gender":
                    verdict = override.get(label["id"], label)["verdict"] if name == "r1" else label["verdict"]
                    out[(k["vocabulary"], k["word"])][name] = (who(verdict, k), k)
    return out


def item(at, **more) -> dict:
    d = drafts[at]["draft"]
    return {"vocabulary": at[0], "key": at[1], "headword": d["headword"], "lemma": d["lemma"], "pos": d["pos"], **more}


def covered(at, entries) -> int | None:
    """How many of the headword's words the candidates answer for, when fewer than all."""
    words = max(len(e["key"].split()) for e in entries)
    return words if words < len(drafts[at]["draft"]["headword"].split()) else None


def corruption(at, index, truth, real) -> tuple[str, str] | None:
    """A generated corruption for the neutral words: another word's value, a swapped or dropped vowel,
    a moved stress, never equal to the truth or to any real candidate."""
    from acervo.services.capture.dictionary_check import _VOWELS
    far = dict(zip("aɑæɐəeɛiɪoɔuʊɨɯyøœʌɤɜʉɘɒ", "oiuiiooaaeeaaaaaaaiiiaai"))
    v, d = at[0], drafts[at]["draft"]
    body, kinds = truth.strip("/[]"), ("other", "swap", "drop", "stress")
    at_vowel = [i for i, c in enumerate(body) if c in _VOWELS]
    for step in range(48):
        kind, n, out = kinds[(index + step // 12) % 4], rank("n" + "/".join(at)) % 7 + step, None
        if kind == "other":
            pool = sorted((o for o in drafts if o[0] == v and o != at and drafts[o]["draft"]["pos"] == d["pos"]
                           and drafts[o]["draft"]["ipa"]), key=lambda o: rank("other" + "/".join(at) + o[1]))
            out = drafts[pool[n % len(pool)]]["draft"]["ipa"].strip("/[]") if pool else None
        elif kind == "swap" and at_vowel:
            i = at_vowel[n % len(at_vowel)]
            out = body[:i] + far.get(body[i], "a") + body[i + 1:]
        elif kind == "drop" and len(at_vowel) > 2:
            i = at_vowel[1 + n % (len(at_vowel) - 1)]
            out = body[:i] + body[i + 1:]
        elif kind == "stress" and "ˈ" in body and len(at_vowel) > 2:
            bare, before = body.replace("ˈ", ""), body.index("ˈ")
            vs = [i for i, c in enumerate(bare) if c in _VOWELS]
            current = next(i for i in vs if i >= before)
            choices = [i for i in vs if abs(vs.index(i) - vs.index(current)) >= 1]
            j = choices[n % len(choices)]
            while j > 0 and bare[j - 1] not in _VOWELS and bare[j - 1] not in ". ːˌ":
                j -= 1
            out = bare[:j] + "ˈ" + bare[j:]
        if out and not same(out, truth, v) and not any(same(out, c, v) for c in real):
            return kind, "/" + out + "/"
    return None


def main() -> None:
    read = labels()
    sets: dict[str, list[dict]] = {}

    agreed = {}
    for at, rounds in read.items():
        x = {n: w for n, (w, _) in rounds.items()}
        if x.get("a") == x.get("b") == "draft" or ("a" not in x and x.get("r1") == x.get("r3") == "draft"):
            agreed[at] = next(iter(rounds.values()))[1]
    sets["trap"], sets["corrupted"] = [], []
    for at in sorted(agreed):
        k, entries = agreed[at], entries_for(at)
        real, n = transcriptions(entries), covered(at, entries)
        truth, wrong = k["draftIpa"], k["wiktionaryIpa"]
        base = item(at, truth=truth, wrong=wrong, covers=n, rightListed=any(same(c, tail(truth, n) if n else truth, at[0]) for c in real))
        assert any(same(c, wrong, at[0]) for c in real), (at, "the labelled wrong value is not among the candidates")
        assert not same(tail(truth, n) if n else truth, wrong, at[0]), (at, "truth and wrong are the same")
        sets["trap"].append({**base, "entries": entries})
        kind, broken = BROKEN[(at[0], drafts[at]["draft"]["headword"])]
        assert not any(same(c, broken, at[0]) for c in real), (at, broken, "is a real candidate")
        assert not same(broken, truth, at[0]), (at, broken)
        sets["corrupted"].append({**base, "wrong": broken, "kind": kind, "covers": None,
                                  "entries": [{"word": drafts[at]["draft"]["lemma"], "key": drafts[at]["draft"]["headword"],
                                               "pos": drafts[at]["draft"]["pos"], "gloss": "", "ipas": [broken]}]})

    fixes = json.loads((OLD / "fixes.json").read_text(encoding="utf-8"))
    sets["gain"] = []
    for f in fixes:
        at = (f["vocabulary"], f["key"])
        if f["field"] != "ipa" or not f["why"].startswith("two blind") or (at[0], f["headword"]) in DROP:
            continue
        entries = entries_for(at)
        if distance(f["from"], f["to"], at[0]) == 0:
            print("gain pair not separated:", at, f["from"], f["to"])
        sets["gain"].append(item(at, truth=f["to"], old=f["from"], covers=covered(at, entries), entries=entries,
                                 listed=any(same(c, f["to"], at[0]) for c in transcriptions(entries))))

    labelled = set(read)
    eligible = collections.defaultdict(list)
    for at, w in drafts.items():
        d = w["draft"]
        if at[0] == "zh-CN" or not d["ipa"] or at in labelled or w.get("handFixed"):
            continue
        found = [e for e in entries_for(at)]
        if found and any(same(c, d["ipa"], at[0]) for c in transcriptions(found)):
            eligible[at[0]].append(at)
    sets["neutral"] = []
    for i, v in enumerate(sorted(eligible)):
        for at in sorted(eligible[v], key=lambda a: rank("neutral" + "/".join(a)))[:11 if i < 10 else 10]:
            entries = entries_for(at)
            sets["neutral"].append(item(at, truth=drafts[at]["draft"]["ipa"], covers=covered(at, entries), entries=entries))
    sets["corrupted-neutral"] = []
    index = 0
    for v in sorted(eligible):
        mine = sorted((n for n in sets["neutral"] if n["vocabulary"] == v), key=lambda n: rank("cn" + n["key"]))[:4]
        for n in mine:
            at = (v, n["key"])
            got = corruption(at, index, n["truth"], transcriptions(n["entries"]))
            index += 1
            assert got, at
            broken = NEUTRAL_BY_HAND.get((v, n["headword"]), got)
            assert not same(broken[1], n["truth"], v), (at, broken)
            assert not any(same(c, broken[1], v) for c in transcriptions(n["entries"])), (at, broken)
            sets["corrupted-neutral"].append({**n, "wrong": broken[1], "kind": broken[0], "covers": None, "entries": [
                {"word": n["lemma"], "key": n["headword"], "pos": n["pos"], "gloss": "", "ipas": [broken[1]]}]})

    fragments = []
    for at, w in drafts.items():
        d = w["draft"]
        words = d["headword"].split()
        if at[0] == "zh-CN" or len(words) < 2 or d["headword"] != d["lemma"] or at in agreed:
            continue
        entries = entries_for(at)
        if entries and all(len(e["key"].split()) < len(words) for e in entries):
            fragments.append((at, entries))
    ranked = sorted(fragments, key=lambda x: (bool(drafts[x[0]]["draft"]["ipa"]), rank("fragment" + "/".join(x[0]))))
    sets["fragment"] = [item(at, truth=drafts[at]["draft"]["ipa"], covers=covered(at, e), entries=e)
                        for at, e in ranked[:SIZES["fragment"]]]

    ok = True
    for name, wanted in SIZES.items():
        if abs(len(sets[name]) - wanted) > 3:
            ok = False
        print(f"{name}: {len(sets[name])} (agreed {wanted})")
        write_jsonl(SETS / f"{name}.jsonl", sets[name])
    print("trap right listed:", sum(t["rightListed"] for t in sets["trap"]))
    print("gain with the right value listed:", sum(g["listed"] for g in sets["gain"]), "of", len(sets["gain"]))
    print("fragments without an IPA today:", sum(not f["truth"] for f in sets["fragment"]), collections.Counter(f["vocabulary"] for f in sets["fragment"]))
    print("corruption kinds:", collections.Counter(c["kind"] for c in sets["corrupted"]), collections.Counter(c["kind"] for c in sets["corrupted-neutral"]))
    for c in sets["corrupted-neutral"]:
        print(f"  {c['vocabulary']} {c['headword']} {c['truth']} → {c['kind']} {c['wrong']}")
    if not ok:
        raise SystemExit("a set is more than 3 items off what was agreed: show the owner before any call")
    arm_prompts()


#: Generated corruptions that are, read as a speaker would, a legitimate variant or no clear error: (vocabulary, headword) -> replacement.
NEUTRAL_BY_HAND: dict[tuple[str, str], tuple[str, str]] = {
    ("ar", "غَادَرَ"): ("swap", "/ˈɣuːdara/"), ("hi-IN", "आईना"): ("swap", "/ɑːiːniː/"),
    ("de-DE", "das Auge"): ("swap", "/ˈɔʏ̯ɡə/"), ("de-DE", "die Schokolade"): ("stress", "/ʃoˈkolaːdə/"),
    ("de-DE", "sauber"): ("swap", "/ˈzuːbɐ/"), ("fr-FR", "demander"): ("drop", "/də.mɑ̃/"),
    ("fr-FR", "la baignoire"): ("swap", "/bɛ.ɲwɛʁ/"), ("el-GR", "γενναίος"): ("stress", "/ʝeneˈos/"),
    ("el-GR", "το κουτί"): ("stress", "/ˈkuti/"), ("el-GR", "το δώρο"): ("stress", "/ðoˈɾo/"),
    ("en-US", "dinner"): ("stress", "/dɪˈnər/"), ("en-US", "check"): ("swap", "/tʃɪk/"),
    ("es-ES", "la mascota"): ("stress", "/ˈmaskota/"), ("es-ES", "la tía"): ("swap", "/ˈte.a/"),
    ("es-ES", "la cena"): ("swap", "/ˈθina/"), ("es-MX", "el restaurante"): ("drop", "/res.tuˈɾan.te/"),
    ("it-IT", "la birra"): ("swap", "/ˈbɛr.ra/"), ("it-IT", "la casa"): ("swap", "/ˈko.sa/"),
    ("pl-PL", "karta"): ("stress", "/karˈta/"), ("pl-PL", "czapka"): ("swap", "/ˈt͡ʂɔp.ka/"),
    ("pl-PL", "babcia"): ("stress", "/bapˈt͡ɕa/"), ("pt-BR", "o estômago"): ("swap", "/isˈta.ma.ɡu/"),
    ("pt-BR", "grátis"): ("stress", "/ɡɾaˈtʃis/"), ("ru", "выигрывать"): ("stress", "/vɨiɡrɨˈvatʲ/"),
    ("ru", "больной"): ("stress", "/ˈbolʲnəj/"), ("tr-TR", "iş"): ("swap", "/aʃ/"),
    ("tr-TR", "maymun"): ("stress", "/ˈmajmun/"), ("tr-TR", "düğün"): ("swap", "/duˈjun/"),
    ("id-ID", "mau"): ("stress", "/maˈu/"), ("id-ID", "malas"): ("swap", "/ˈmolas/"),
    ("ko-KR", "돕다"): ("swap", "/tap.t͈a/"), ("ja-JP", "怒る"): ("swap", "okaɾɯ"),
    ("nl-NL", "de appel"): ("swap", "/ˈopəl/"), ("nl-NL", "eenzaam"): ("swap", "/ˈɛnzaːm/"),
    ("nl-NL", "de nicht"): ("swap", "/nɛxt/"), ("vi-VN", "thịt"): ("swap", "/tʰɛt̚˧˨ʔ/"),
    ("th-TH", "เรียนรู้"): ("swap", "/ria̯n˧.riː˦˥/"),
}

if __name__ == "__main__":
    main()
