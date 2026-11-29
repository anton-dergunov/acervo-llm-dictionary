"""Round 4 of the blind read: the residue of the words with nothing to compare, and the missing transcriptions.

    .venv/bin/python experiments/starter-wiktionary/sample4.py

A pair is the draft and the draft with eSpeak's phone, stress or length put in where the two disagree, so
both are written the same way and only the disagreement shows. About a fifth more items are planted: a word
that matches Wiktionary, with one phone changed, which a reader who reads at all must catch. `key4.jsonl` says
which side is the draft's. The missing transcriptions (`results/fills4.json`) are put together from the
words of the headword in Wiktionary, and taken where eSpeak agrees with the result; what it disputes is read.
"""

from __future__ import annotations

import collections
import json
import re
import unicodedata

from common import RESULTS, SOURCES, VOCABULARIES, drafts
from fixes import broad
from measure import CONFIG as VARIETIES, kind_of, pick
from measure4 import (disagrees, edits_of, everything, half, lengths, odd, pairs, passes,
                      segments, uncompared)
from pronounce import CONFIG, notation
from residual import stressed_vowel
from sample import rank

from acervo.services.capture.dictionary_check import _VOWELS, phones

OUT = RESULTS / "sample4"
CONTROLS = 2    # planted items per vocabulary
#: eSpeak's side of a pair whose disagreement spans several phones at once and cannot be put in mechanically.
HAND = {("ar", "شُرْطِيّ"): "ʃurtˤiː", ("pt-BR", "com fome"): "kõ fˈomi", ("pt-BR", "com vergonha"): "kõ veʁɡˈoɲɐ",
        ("pt-BR", "o dinheiro em espécie"): "dʒiɲˈejɾu ẽ espˈɛsji"}


def display(phone_list: list[str], stressed_at: int | None, breaks: set[int] = frozenset()) -> str:
    """Phones with the stress mark before the stressed vowel and no dots, so nothing says whose they are."""
    out, seen = [], 0
    for i, p in enumerate(phone_list):
        if p[0] in _VOWELS:
            out.append("ˈ" if seen == stressed_at else "")
            seen += 1
        out.append(p + (" " if i in breaks else ""))
    return "".join(out).strip()


def own(ipa: str) -> tuple[list[str], int | None, set[int]]:
    """The draft's own phones, which vowel it stresses, and after which phones a word ends."""
    text = re.sub(r"[/\[\]()]", "", unicodedata.normalize("NFD", ipa)).replace("‿", "")
    stress, out, breaks = stressed_vowel(text), [], set()
    for word in text.split():
        out += [p for p, _ in phones(word)]
        breaks.add(len(out) - 1)
    return out, stress[0] if stress else None, breaks - {len(out) - 1}


def rewritten(vocabulary: str, ipa: str, speaker: str, free: frozenset, d: dict) -> tuple[str, str, bool]:
    """(draft, draft with eSpeak's side put in, whether eSpeak's side really came out so)."""
    mine, at, breaks = own(ipa)
    a = display(mine, at, breaks)
    said, other = segments(ipa, vocabulary), segments(speaker, vocabulary)
    place, i, j = {}, 0, 0
    for x, y in pairs(mine, said, frozenset()):
        if x is not None and y is not None:
            place[j], i, j = i, i + 1, j + 1
        elif x is not None:
            i += 1
        else:
            place[j], j = max(i - 1, 0), j + 1
    new, pos = list(mine), 0
    added: dict[int, list[str]] = collections.defaultdict(list)
    for x, y in pairs(said, other, free):
        if x is not None:
            where = place[pos]
            pos += 1
            if x != y and (x, y) not in free:
                new[where] = None if y is None else y
        elif (x, y) not in free:
            added[place[pos - 1] if pos else -1].append(y)
    built, new_breaks = list(added[-1]), set()
    for i, p in enumerate(new):
        built += ([p] if p else []) + added[i]
        if i in breaks:
            new_breaks.add(len(built) - 1)
    theirs = stressed_vowel(speaker)
    target = theirs[0] if d["stress"] and theirs else at
    if d["length"]:
        flags, seen = lengths(speaker), 0
        for i, p in enumerate(built):
            if p[0] in _VOWELS:
                if seen < len(flags):
                    built[i] = p.replace("ː", "") + ("ː" if flags[seen] else "")
                seen += 1
    b = display(built, target, new_breaks)
    good = not edits_of(segments(b, vocabulary), other, free)
    return a, b, good


def planted(vocabulary: str, key: str, ipa: str, a: dict) -> tuple[str, str] | None:
    """A matching word and the same with one phone changed to a near one."""
    mine, at, breaks = own(ipa)
    pick_of = lambda salt, n: int(rank(salt + vocabulary + key)[:6], 16) % max(n, 1)
    near = {"e": "ɛ", "ɛ": "e", "o": "ɔ", "ɔ": "o", "a": "e", "i": "e", "u": "o", "s": "z", "z": "s", "t": "d", "d": "t",
            "k": "ɡ", "p": "b", "b": "p", "m": "n", "n": "m", "f": "v", "ʃ": "s", "x": "ɡ", "ə": "i", "ɪ": "e", "ʊ": "o", "y": "u"}
    spots = [i for i, p in enumerate(mine) if p in near]
    if not spots or len(mine) < 3:
        return None
    changed = list(mine)
    i = spots[pick_of("spot", len(spots))]
    changed[i] = near[changed[i]]
    return display(mine, at, breaks), display(changed, at, breaks)


def fills() -> list[dict]:
    """Every headword of th, vi, id and hi with no transcription, put together from its words in Wiktionary."""
    out = []
    for v in ("vi-VN", "id-ID", "hi-IN", "th-TH"):
        missing = [w for w in drafts(v) if not w["draft"]["ipa"]]
        parts = {p for w in missing for p in w["draft"]["headword"].split()}
        found: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
        with open(SOURCES / f"kaikki.org-dictionary-{VOCABULARIES[v]}.jsonl", encoding="utf-8") as handle:
            for line in handle:
                if any(f'"word": "{p}"' in line for p in parts):
                    record = json.loads(line)
                    if record.get("word") in parts:
                        found[record["word"]] += [(kind_of(s, VARIETIES["vocabularies"][v]), s["ipa"]) for s in record.get("sounds") or [] if s.get("ipa")]
        speaker, a = everything()[v][1]["speaker"], everything()[v][1]
        for w in missing:
            d, words = w["draft"], w["draft"]["headword"].split()
            of = [pick(found.get(p, []), VARIETIES["vocabularies"][v])[:1] for p in words]
            row = {"vocabulary": v, "key": w["key"], "headword": d["headword"], "espeak": notation(v, speaker[w["key"]]), "parts": [x[0] if x else None for x in of]}
            if len(words) < 2 or not all(of):
                out.append({**row, "state": "empty", "why": "no transcription of every word, and no other source" if v != "th-TH" else "eSpeak's Thai is not usable"})
                continue
            value = "/" + " ".join(broad(x[0], v).strip("/") for x in of) + "/"
            check = disagrees(v, value, speaker[w["key"]], a["free"], set(a["checks"]))
            row["value"] = value
            row["state"] = "read" if odd(check) or v == "id-ID" else "agree"
            row["edits"] = check["edits"]
            out.append(row)
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    keys, counts, bad = [], collections.Counter(), []
    cases = fills()
    (RESULTS / "fills4.json").write_text(json.dumps(cases, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for v, (rows, a) in everything().items():
        if not passes(a):
            continue
        words = {w["key"]: w["draft"] for w in drafts(v)}
        picked: list[tuple[str, str, str, str, str]] = []   # key, stratum, A-draft, B-other, draft ipa
        for k in uncompared(v, rows):
            d = disagrees(v, a["words"][k]["ipa"], a["speaker"][k], a["free"], set(a["checks"]))
            if odd(d):
                x, y, good = rewritten(v, a["words"][k]["ipa"], a["speaker"][k], a["free"], d)
                if not good:
                    bad.append((v, a["words"][k]["headword"], x, y, a["speaker"][k]))
                y = HAND.get((v, a["words"][k]["headword"]), y)
                if x != y:
                    picked.append((k, "residue", x, y, a["words"][k]["ipa"]))
                else:
                    counts["identical"] += 1
        for f in cases:
            if f["vocabulary"] == v and f["state"] == "read":
                d = disagrees(v, f["value"], f["espeak"], frozenset() if v == "id-ID" else a["free"], set(a["checks"]))
                x, y, good = rewritten(v, f["value"], f["espeak"], frozenset() if v == "id-ID" else a["free"], d)
                picked.append((f["key"], "fill", x, y, f["value"]))
        matching = [k for k in a["words"] if rows[k].get("e", {}).get("kind") == "match" and half(v, k) == "held"
                    and not odd(disagrees(v, a["words"][k]["ipa"], a["speaker"][k], a["free"], set(a["checks"])))]
        plants = 0
        for k in sorted(matching, key=lambda k: rank("plant" + v + k)):
            if plants >= CONTROLS:
                break
            made = planted(v, k, a["words"][k]["ipa"], a)
            if made:
                picked.append((k, "planted", made[0], made[1], a["words"][k]["ipa"]))
                plants += 1
        lines = []
        for k, name, x, y, ipa in sorted(picked, key=lambda p: rank("4o" + v + p[0] + p[1])):
            item = rank(f"round4/{v}/{k}/{name}")[:10]
            first = int(rank(item)[:2], 16) % 2 == 0
            w = words[k]
            lines.append({"id": item, "headword": w["headword"], "lemma": w["lemma"], "pos": w["pos"], "gloss": w.get("primaryGloss"),
                          "definition": (w["senses"] or [{}])[0].get("definition", "")[:100],
                          "A": x if first else y, "B": y if first else x})
            keys.append({"id": item, "vocabulary": v, "word": k, "stratum": name, "draft": "A" if first else "B", "draftIpa": ipa,
                         "draftShown": x, "otherShown": y, "wiktionaryIpa": None})
            counts[name] += 1
        (OUT / f"{v}.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in lines), encoding="utf-8")
        print(v, len(lines), end="; ")
    (RESULTS / "key4.jsonl").write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in keys), encoding="utf-8")
    print("\n", dict(counts), len(keys), "fills:", collections.Counter(f["state"] for f in cases))
    for b in bad:
        print("  eSpeak's side did not come out as it says:", *b)


if __name__ == "__main__":
    main()
