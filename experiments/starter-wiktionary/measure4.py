"""Round 4: the drafts against eSpeak NG, where Wiktionary has nothing to compare.

    .venv/bin/python experiments/starter-wiktionary/pronounce.py   # first
    .venv/bin/python experiments/starter-wiktionary/measure4.py    # writes results/report4.md and results/rows4.jsonl

A draft phone and eSpeak's are the same when the two are written so across a vocabulary. That is learnt as
*pairs* (id `e` is `ɛ` here), never as merged classes as `residual.py` does, because a merge is transitive
and hides errors (tr `y` and `ø` would become one). Learnt on half of the words that match Wiktionary, chosen
by hash; what eSpeak then says of the other half is noise, and what it says of the same words with one
thing broken is its detection power. The gate (`GATE`) was fixed before the residue was drawn.
"""

from __future__ import annotations

import collections
import functools
import json
import re
import unicodedata

from common import RESULTS, VOCABULARIES, drafts
from measure import TABLES, affricates, marks, measure, no_tone
from pronounce import CONFIG, notation
from residual import stressed_vowel
from sample import rank

from acervo.services.capture.dictionary_check import _VOWELS, phones

ORDER = ("match", "stress-only", "vowels-agree", "close", "mismatch")
#: Noise is the share of held-out words that match Wiktionary yet differ from eSpeak. Detection is the share
#: of those words, changed in one phone, that differ. Below either, a vocabulary is "not checkable".
#: `detection` is nearly given by construction (a clean word with one phone swapped can only be missed where the
#: swap is a learnt pair), so the gate also asks it of the phones writers really confuse.
GATE = {"noise": 0.20, "detection": 0.50}
MIN_COUNT, MIN_SHARE = 10, 0.25

CONSONANT_PAIRS = "pb td kɡ sz ʃʒ fv θð xɣ mn nŋ nɲ rl ʁr jw tʃ ɕʂ"
#: Phones a writer really confuses, for the second, harder measure.
CONFUSABLE = [("e", "ɛ"), ("o", "ɔ"), ("ə", "ɐ"), ("i", "ɪ"), ("u", "ʊ"), ("a", "ə"), ("s", "z"), ("y", "ø"),
              ("t", "d"), ("n", "ŋ"), ("ɡ", "k"), ("ɨ", "ɘ")]


def prepared(ipa: str) -> str:
    """Notation evened out, geminates as two phones, length off."""
    text = affricates(marks(unicodedata.normalize("NFD", ipa)))
    text = no_tone(text)
    text = re.sub(r"(tʃ|dʒ|tɕ|dʑ|ts|dz|tʂ|dʐ)ː", r"\1\1", text)
    text = re.sub(r"(t|d)([ʃʒɕʑszʂʐ])\.?\1\2", r"\1\1\2", text)
    text = re.sub(r"tːʃ", "ttʃ", text)
    text = re.sub(rf"([^{''.join(_VOWELS)}\sˈˌ.ʰʲʷː])ː", r"\1\1", text)
    return text.replace("ː", "").replace("ˑ", "")


def segments(ipa: str, vocabulary: str) -> list[str]:
    text = unicodedata.normalize("NFD", ipa)
    for find, put in CONFIG["vocabularies"][vocabulary].get("both", []):
        text = re.sub(unicodedata.normalize("NFD", find), put, text)
    return [p for p, _ in phones(prepared(text))]


def vowel(p: str | None) -> bool:
    return bool(p) and p[0] in _VOWELS


def pairs(said: list[str], other: list[str], free: frozenset = frozenset()) -> list[tuple[str | None, str | None]]:
    """The cheapest alignment: a vowel never stands against a consonant, a pair in `free` costs nothing."""
    gap = lambda p: 0 if p in free else 1
    cost = lambda a, b: 0 if a == b or (a, b) in free else 1 if vowel(a) == vowel(b) else 2.5
    n, m = len(said), len(other)
    table = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if not i or not j:
                table[i][j] = sum(gap((x, None)) for x in said[:i]) + sum(gap((None, x)) for x in other[:j])
            else:
                table[i][j] = min(table[i - 1][j] + gap((said[i - 1], None)), table[i][j - 1] + gap((None, other[j - 1])),
                                  table[i - 1][j - 1] + cost(said[i - 1], other[j - 1]))
    out, i, j = [], n, m
    while i or j:
        here = table[i][j]
        if i and j and abs(here - table[i - 1][j - 1] - cost(said[i - 1], other[j - 1])) < 1e-9:
            out.append((said[i - 1], other[j - 1])); i, j = i - 1, j - 1
        elif i and abs(here - table[i - 1][j] - gap((said[i - 1], None))) < 1e-9:
            out.append((said[i - 1], None)); i -= 1
        else:
            out.append((None, other[j - 1])); j -= 1
    return out[::-1]


def learn_pairs(words: list[tuple[list[str], list[str]]]) -> frozenset:
    """The pairs a vocabulary and eSpeak write as one sound: often enough, and in a real share of the phone's
    own alignments, on one side or the other. Deletions need the same evidence."""
    free: frozenset = frozenset()
    for _ in range(2):
        seen: collections.Counter = collections.Counter()
        for said, other in words:
            if abs(len(said) - len(other)) <= 3:
                seen.update(p for p in pairs(said, other, free) if p[0] != p[1])
        totals: dict = collections.Counter()
        for said, other in words:
            for p in said:
                totals[("said", p)] += 1
            for p in other:
                totals[("other", p)] += 1
        free = frozenset(
            p for p, n in seen.items()
            if any(n >= MIN_COUNT and share >= MIN_SHARE or n >= 6 and share >= 0.6 for share in (
                n / max(totals[("said", p[0])] if p[0] else totals[("other", p[1])], 1),
                n / max(totals[("other", p[1])] if p[1] else totals[("said", p[0])], 1)))
        ) | free
    return free


def edits_of(said: list[str], other: list[str], free: frozenset) -> list[tuple[str | None, str | None]]:
    return [p for p in pairs(said, other, free) if p[0] != p[1] and p not in free]


def lengths(ipa: str) -> list[bool]:
    """Which vowels are long, in order."""
    text = re.sub(r"(tʃ|dʒ)ː", r"\1", affricates(unicodedata.normalize("NFD", ipa)))
    return ["ː" in p for p, _ in phones(text) if p[0] in _VOWELS]


def same_stress(a: str, b: str) -> bool | None:
    one, two = stressed_vowel(a), stressed_vowel(b)
    if not one or not two:
        return None
    return one == two if one[1] == two[1] else None


def disagrees(vocabulary: str, ipa: str, speaker: str, free: frozenset, checks: set[str]) -> dict:
    out = {"edits": edits_of(segments(ipa, vocabulary), segments(speaker, vocabulary), free)}
    out["stress"] = "stress" in checks and same_stress(ipa, speaker) is False
    one, two = lengths(ipa), lengths(speaker)
    out["length"] = "length" in checks and len(one) == len(two) and one != two
    return out


def odd(d: dict) -> bool:
    return bool(d["edits"] or d["stress"] or d["length"])


def half(vocabulary: str, key: str) -> str:
    return "train" if int(rank("half" + vocabulary + key)[:2], 16) % 2 else "held"


def swapped(segs: list[str], at: int, new: str) -> list[str]:
    return segs[:at] + [new] + segs[at + 1:]


def broken(vocabulary: str, key: str, ipa: str, inventory: dict) -> dict[str, list[str]]:
    """The same word with one thing wrong, chosen by hash: one vowel, one consonant, one confusable phone."""
    segs, out = segments(ipa, vocabulary), {}
    pick = lambda salt, n: int(rank(salt + vocabulary + key)[:6], 16) % max(n, 1)
    for kind in ("vowel", "consonant"):
        places = [i for i, p in enumerate(segs) if vowel(p) == (kind == "vowel")]
        pool = inventory[kind]
        if places and len(pool) > 1:
            at = places[pick(kind, len(places))]
            choices = [p for p in pool if p != segs[at]]
            out[kind] = swapped(segs, at, choices[pick(kind + "x", len(choices))])
    spots = [(i, b if p == a else a) for i, p in enumerate(segs) for a, b in CONFUSABLE if p in (a, b)]
    if spots:
        at, new = spots[pick("confusable", len(spots))]
        out["confusable"] = swapped(segs, at, new)
    return out


def restressed(vocabulary: str, key: str, ipa: str) -> str | None:
    """The same word with its primary stress on another vowel, chosen by hash."""
    at = stressed_vowel(ipa)
    if not at or at[1] < 2:
        return None
    others = [i for i in range(at[1]) if i != at[0]]
    target, seen, out = others[int(rank("stress" + vocabulary + key)[:6], 16) % len(others)], 0, []
    for p, _ in phones(ipa.replace("ˌ", "")):
        if p[0] in _VOWELS:
            out.append("ˈ" if seen == target else "")
            seen += 1
        out.append(p)
    return "".join(out)


def known_errors(vocabulary: str, a: dict) -> list[dict]:
    """The wrong values rounds 1 to 3 found and replaced: the one test nobody constructed. A useful flag is one
    the wrong value raises and the right value does not."""
    out = []
    for f in json.loads((RESULTS / "fixes.json").read_text(encoding="utf-8")):
        if f["vocabulary"] == vocabulary and f["field"] == "ipa" and f["from"] and f["key"] in a["speaker"]:
            was, now = (odd(disagrees(vocabulary, f[x], a["speaker"][f["key"]], a["free"], set(a["checks"]))) for x in ("from", "to"))
            out.append({"headword": f["headword"], "from": f["from"], "to": f["to"], "was": was, "now": now})
    return out


def analysed(vocabulary: str, rows: dict, speaker: dict) -> dict:
    words = {w["key"]: w["draft"] for w in drafts(vocabulary) if w["draft"]["ipa"]}
    agree = [k for k, d in words.items() if rows[k].get("e", {}).get("kind") == "match"]
    train = [k for k in agree if half(vocabulary, k) == "train"]
    held = [k for k in agree if half(vocabulary, k) == "held"]
    free = learn_pairs([(segments(words[k]["ipa"], vocabulary), segments(speaker[k], vocabulary)) for k in train])
    inventory = {kind: sorted({p for k in train for p in segments(words[k]["ipa"], vocabulary) if vowel(p) == (kind == "vowel")})
                 for kind in ("vowel", "consonant")}
    checks: set[str] = set()
    share = lambda f, ks: sum(map(f, ks)) / max(len(ks), 1)
    # Stress and length enter only where eSpeak's are as good as its phones, judged on the training half.
    if any("ˈ" in words[k]["ipa"] for k in train) and len([k for k in train if same_stress(words[k]["ipa"], speaker[k]) is not None]) >= 30:
        known = [k for k in train if same_stress(words[k]["ipa"], speaker[k]) is not None]
        if share(lambda k: same_stress(words[k]["ipa"], speaker[k]) is False, known) <= GATE["noise"] / 2:
            checks.add("stress")
    known = [k for k in train if len(lengths(words[k]["ipa"])) == len(lengths(speaker[k]))]
    if any("ː" in words[k]["ipa"] for k in train) and share(lambda k: lengths(words[k]["ipa"]) != lengths(speaker[k]), known) <= GATE["noise"] / 2:
        checks.add("length")
    clean = [k for k in held if not odd(disagrees(vocabulary, words[k]["ipa"], speaker[k], free, checks))]
    caught: dict[str, list[bool]] = collections.defaultdict(list)
    for k in clean:
        for kind, segs in broken(vocabulary, k, words[k]["ipa"], inventory).items():
            caught[kind].append(bool(edits_of(segs, segments(speaker[k], vocabulary), free)))
        if "stress" in checks and (moved := restressed(vocabulary, k, words[k]["ipa"])):
            caught["stress"].append(disagrees(vocabulary, moved, speaker[k], free, checks)["stress"])
    both = caught["vowel"] + caught["consonant"]
    return {"free": free, "train": len(train), "held": len(held), "checks": sorted(checks), "words": words, "speaker": speaker,
            "noise": 1 - len(clean) / max(len(held), 1), "detection": sum(both) / max(len(both), 1),
            "by": {k: sum(v) / len(v) for k, v in caught.items()}, "confusables": len(caught["confusable"]),
            "held_odd": [k for k in held if k not in clean], "inventory": inventory}


@functools.cache
def everything() -> dict:
    said = collections.defaultdict(dict)
    for line in open(RESULTS / "espeak.jsonl", encoding="utf-8"):
        r = json.loads(line)
        said[r["vocabulary"]][r["key"]] = notation(r["vocabulary"], r["raw"])
    out = {}
    for v in CONFIG["vocabularies"]:
        rows = {r["key"]: r for r in measure(v, VOCABULARIES[v])}
        out[v] = (rows, analysed(v, rows, said[v]))
    return out


def uncompared(vocabulary: str, rows: dict) -> list[str]:
    """The words with an IPA that Wiktionary has nothing to compare with, but not those round 3 filled from it."""
    out = []
    for w in drafts(vocabulary):
        filled = any(f["why"].startswith("fill") for f in w.get("handFixed") or [])
        if w["draft"]["ipa"] and rows[w["key"]]["c"]["kind"] not in ORDER and not filled:
            out.append(w["key"])
    return out


def passes(a: dict) -> bool:
    return (a["noise"] <= GATE["noise"] and a["detection"] >= GATE["detection"]
            and a["by"].get("confusable", 1.0) >= GATE["detection"])


def main() -> None:
    out, rows4 = ["# Round 4: the drafts against eSpeak NG", "",
                  "Generated by `measure4.py`. Pairs are learnt on half of the words that match Wiktionary; noise and detection are on the",
                  "other half. `detection`: the same words with one vowel or consonant swapped; nearly given by construction, so read",
                  "`confusable` and `real errors` instead. `real errors`: the wrong values rounds 1 to 3 replaced; *useful* is flagged, and the",
                  "right value not.", "",
                  "| vocabulary | trained on | noise | detection | confusable | stress/length checked | real errors useful | passes | words with nothing to compare | agree with eSpeak | residue | cannot check |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"], []
    total = collections.Counter()
    for v, (rows, a) in everything().items():
        e, ok = known_errors(v, a), passes(a)
        for k in uncompared(v, rows):
            d = disagrees(v, a["words"][k]["ipa"], a["speaker"][k], a["free"], set(a["checks"]))
            state = "cannot check" if not ok else "residue" if odd(d) else "agree"
            total[state] += 1
            rows4.append({"vocabulary": v, "key": k, "headword": a["words"][k]["headword"], "ipa": a["words"][k]["ipa"],
                          "espeak": a["speaker"][k], "state": state, "edits": d["edits"], "stress": d["stress"], "length": d["length"]})
        mine = collections.Counter(r["state"] for r in rows4 if r["vocabulary"] == v)
        useful = sum(x["was"] and not x["now"] for x in e)
        out.append(f"| {v} | {a['train']} | {a['noise']:.1%} | {a['detection']:.0%} | {a['by'].get('confusable', float('nan')):.0%} | "
                   f"{', '.join(a['checks']) or '-'} | {useful} of {len(e)} | {'yes' if ok else 'no'} | {sum(mine.values())} | {mine['agree']} | {mine['residue']} | {mine['cannot check']} |")
        total["useful"] += useful if ok else 0
        total["errors"] += len(e) if ok else 0
    out += ["", f"Total: {total['agree']} agree, {total['residue']} in the residue, {total['cannot check']} cannot be checked. "
            f"Real errors usefully flagged in the vocabularies that pass: {total['useful']} of {total['errors']}.", "",
            "## The pairs learnt, per vocabulary (a contrast eSpeak cannot see)", ""]
    for v, (_, a) in everything().items():
        if passes(a):
            out.append(f"- {v}: " + (", ".join(f"{x or '∅'}~{y or '∅'}" for x, y in sorted(a["free"], key=str)) or "none"))
    (RESULTS / "report4.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    with open(RESULTS / "rows4.jsonl", "w", encoding="utf-8") as f:
        for r in rows4:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
