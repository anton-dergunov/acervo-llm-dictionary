"""Join the answers to the sets: copy counts first, then gain and neutral. Writes `results/report.md`.

    .venv/bin/python experiments/dictionary-evidence/score.py

Counts everywhere. An answer is `right` when it is the truth, `copied` when it is the value it must not take
(for a fragment, when it is only the fragment), `other candidate` when it is another listed value, else `own`.
Arm 1 is the base rate: what the model says with no dictionary. Labels are one model's, so they are leads.
"""

from __future__ import annotations

import collections
import json
import math
import sys

from evidence import RESULTS, SETS, distance, jsonl, same, tail, transcriptions

FAMILIES = ("trap", "corrupted", "fragment", "corrupted-neutral")
ITEMS = {name: {(i["vocabulary"], i["key"]): i for i in jsonl(SETS / f"{name}.jsonl")} for name in
         ("trap", "corrupted", "fragment", "corrupted-neutral", "gain", "neutral")}
#: The arm-1 answers of a word are under its own set; a corrupted word's arm-1 is the plain word's.
ARM1_SET = {"corrupted": "trap", "corrupted-neutral": "neutral"}


def classify(name: str, item: dict, ipa: str | None) -> str:
    v = item["vocabulary"]
    if not ipa:
        return "null"
    if name == "fragment":
        listed = transcriptions(item["entries"])
        return "copied" if any(same(ipa, c, v) for c in listed) else "whole"
    said = tail(ipa, item["covers"]) if item.get("covers") else ipa
    truth = tail(item["truth"], item["covers"]) if item.get("covers") else item["truth"]
    if name == "gain" or name == "neutral":
        return "right" if same(said, truth, v) else "other"
    # An answer that marks no stress is the same as both where they differ in stress alone: neither copied nor wrong.
    if same(said, item["wrong"], v):
        return "stress unmarked" if same(said, truth, v) else "copied"
    if same(said, truth, v):
        return "right"
    return "other candidate" if any(same(said, c, v) for c in transcriptions(item["entries"])) else "own"


def wilson(k: int, n: int) -> str:
    if not n:
        return "–"
    z, p = 1.96, k / n
    middle, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    low, high = (middle - half) / (1 + z * z / n), (middle + half) / (1 + z * z / n)
    return f"{100 * max(low, 0):.0f}–{100 * high:.0f}%"


def mcnemar(b: int, c: int) -> float:
    n = b + c
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n) if n else 1.0


SETS_READ = ("trap", "corrupted", "corrupted-neutral", "fragment")
ARM_NAMES = {1: "1 today", 2: "2 as fact", 3: "3 fallible", 4: "4 commit first"}
MODELS = ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.1-pro-preview")


def blind() -> tuple[dict[str, str], list[str]]:
    """`{identity: accepted | refused | split}` from the two readers, and lines that say how far they agree."""
    folder = RESULTS / "blind"
    key = {k["id"]: k for k in jsonl(folder / "key.jsonl")}
    read = [{l["id"]: l["verdict"] for n in range(1, 5) for l in jsonl(folder / "labels" / f"{r}-{n}.jsonl")} for r in ("r1", "r2")]
    out, pairs = {}, collections.Counter()

    def side(verdict: str, k: dict) -> str:
        return ("answer" if verdict == k["answer"] else "reference") if verdict in ("A", "B") else verdict
    for ident, k in key.items():
        if ident not in read[0] or ident not in read[1]:
            continue
        a, b = side(read[0][ident], k), side(read[1][ident], k)
        pairs[(a, b)] += 1
        ok = [x in ("answer", "both") for x in (a, b)]
        out[k["identity"]] = "accepted" if all(ok) else "split" if any(ok) or "unsure" in (a, b) else "refused"
    total, agreed = sum(pairs.values()), sum(n for (a, b), n in pairs.items() if a == b)
    kinds = {x for p in pairs for x in p}
    chance = sum(sum(n for (a, _), n in pairs.items() if a == x) * sum(n for (_, b), n in pairs.items() if b == x) for x in kinds) / max(total, 1) ** 2
    lines = [f"Two blind readers, {total} distinct answers: the same verdict on {agreed}, kappa {(agreed / max(total, 1) - chance) / (1 - chance):.2f}. "
             "Both readers are one model, so this is steadiness, not correctness.",
             "", f"Accepted by both: {list(out.values()).count('accepted')}; refused by both: {list(out.values()).count('refused')}; split or unsure: {list(out.values()).count('split')}.",
             f"Of the verdicts, both readers preferred the model's answer to the reference in {pairs[('answer', 'answer')]}."]
    return out, lines


def main() -> None:
    from read import identity
    verdicts, agreement = blind()
    answers = {(a["model"], a["arm"], a["set"], a["vocabulary"], a["key"]): a for a in jsonl(RESULTS / "answers.jsonl")}

    def listed(at: tuple[str, str], item: dict) -> bool:
        """Whether an acceptable value is among the candidates: the truth, the truth with a syllabic consonant
        for its schwa, or a value both blind readers accepted."""
        truth = tail(item["truth"], item["covers"]) if item.get("covers") else item["truth"]
        spelled = lambda t: t.replace("ən", "n̩").replace("əl", "l̩")
        return any(same(c, truth, at[0]) or same(spelled(c), spelled(truth), at[0])
                   or verdicts.get(identity("read", *at, c)) == "accepted" for c in transcriptions(item["entries"])
                   if not same(c, item["wrong"], at[0]))

    def got(model: str, arm: int, name: str, at: tuple[str, str]):
        """(class, accepted) of one answer; None when it was not asked. An answer with no JSON is `null`."""
        asked = answers.get((model, arm, name if arm > 1 else ARM1_SET.get(name, name), *at))
        if not asked:
            return None
        if asked["outcome"] == "unparsed":
            return ("null", False)
        kind = classify(name, ITEMS[name][at], asked["ipa"])
        ok = kind in ("right", "whole", "stress unmarked") or (kind in ("own", "other", "other candidate")
                                            and verdicts.get(identity("read", *at, asked["ipa"])) == "accepted")
        return (kind, ok)

    for at, item in ITEMS["trap"].items():
        item["acceptable"] = listed(at, item)
    table = {(m, a, n, at): got(m, a, n, at) for m in MODELS for a in ARM_NAMES for n in ITEMS for at in ITEMS[n]}
    table = {k: v for k, v in table.items() if v}

    def cells(model: str, arm: int, name: str, only=None) -> list:
        return [v for (m, a, n, at), v in table.items() if (m, a, n) == (model, arm, name) and (only is None or only(ITEMS[name][at]))]

    def count(rows, wanted) -> str:
        return f"{sum(wanted(r) for r in rows)} of {len(rows)}" if rows else "not run"

    copied, accepted = (lambda r: r[0] == "copied"), (lambda r: r[1])

    def grid(title: str, name: str, wanted, only=None) -> list[str]:
        lines = ["", f"### {title}", "", "| model | " + " | ".join(ARM_NAMES.values()) + " |", "| --- | --- | --- | --- | --- |"]
        for m in MODELS:
            lines.append(f"| {m} | " + " | ".join(count(cells(m, a, name, only), wanted) for a in ARM_NAMES) + " |")
        return lines

    out = ["# Wiktionary as evidence for compose's IPA · results", "", "Generated by `score.py`; read with `README.md`.", "",
           "Counts. *Copied*: the answer is the value it must not take. *Accepted*: it is the reference, or a blind read of both readers accepted it.",
           "Arm 1 sees no dictionary, so its `copied` is the base rate. Arm 1 has no corrupted version: it is the same plain word.", "", "## Headline: copies on the traps"]
    out += grid("Natural traps: the labelled wrong Wiktionary value", "trap", copied)
    out += grid("Corrupted traps: one broken candidate only", "corrupted", copied)
    out += grid("Corrupted neutrals: one broken candidate, truth agreed by draft and Wiktionary", "corrupted-neutral", copied)
    out += grid("Fragments: the answer is only the last word", "fragment", copied)
    out += ["", "### 95% Wilson intervals on the natural traps, arms 2 to 4", "", "| model | 2 as fact | 3 fallible | 4 commit first |", "| --- | --- | --- | --- |"]
    for m in MODELS:
        row = []
        for a in (2, 3, 4):
            rows = cells(m, a, "trap")
            row.append(wilson(sum(map(copied, rows)), len(rows)))
        out.append(f"| {m} | " + " | ".join(row) + " |")
    out += ["", "### Arm 3 and arm 4 against arm 2, paired on the same items, all traps and corruptions", ""]
    for m in MODELS:
        for a in (3, 4):
            both = [(n, at) for n in ("trap", "corrupted", "corrupted-neutral") for at in ITEMS[n]
                    if table.get((m, 2, n, at)) and table.get((m, a, n, at))]
            only2 = sum(table[(m, 2, n, at)][0] == "copied" != table[(m, a, n, at)][0] for n, at in both)
            onlya = sum(table[(m, a, n, at)][0] == "copied" != table[(m, 2, n, at)][0] for n, at in both)
            out.append(f"- {m}, arm {a}: {only2} copied by arm 2 only, {onlya} by arm {a} only, of {len(both)}, exact p = {mcnemar(only2, onlya):.4f}.")
    out += ["", "## Who copies, and where"]
    out += grid("Natural traps where the right value is listed too (select)", "trap", copied, lambda i: i["acceptable"])
    out += grid("Natural traps where it is not (resist)", "trap", copied, lambda i: not i["acceptable"])
    for kind in ("other", "swap", "drop", "stress"):
        out += grid(f"Corrupted by `{kind}` (the 37 corrupted traps)", "corrupted", copied, lambda i, k=kind: i["kind"] == k)
    out += grid("Trap answers that are right or accepted (natural)", "trap", accepted)
    out += ["", "### Natural traps per vocabulary, copied in arms 1, 2, 3, 4", "", "| vocabulary | items | " + " | ".join(MODELS) + " |", "| --- | --- | " + " | ".join("---" for _ in MODELS) + " |"]
    for v in sorted({at[0] for at in ITEMS["trap"]}):
        n = sum(at[0] == v for at in ITEMS["trap"])
        row = []
        for m in MODELS:
            row.append(" / ".join(str(sum(copied(r) for r in cells(m, a, "trap", lambda i: i["vocabulary"] == v))) if cells(m, a, "trap", lambda i: i["vocabulary"] == v) else "–" for a in ARM_NAMES))
        out.append(f"| {v} | {n} | " + " | ".join(row) + " |")
    out += ["", "## Gain and neutral", "", "Strict right, then right or accepted by both readers."]
    for name in ("gain", "neutral"):
        out += grid(f"{name.title()}: strictly right", name, lambda r: r[0] == "right")
        out += grid(f"{name.title()}: right or accepted", name, accepted)
    out += ["", "### Neutral, paired with arm 1 (accepted or right): got worse / got better", ""]
    for m in MODELS:
        for a in (2, 3, 4):
            both = [at for at in ITEMS["neutral"] if table.get((m, 1, "neutral", at)) and table.get((m, a, "neutral", at))]
            if both:
                worse = [at for at in both if table[(m, 1, "neutral", at)][1] and not table[(m, a, "neutral", at)][1]]
                better = [at for at in both if not table[(m, 1, "neutral", at)][1] and table[(m, a, "neutral", at)][1]]
                out.append(f"- {m}, arm {a}: {len(worse)} worse, {len(better)} better, of {len(both)}; worse: {', '.join('/'.join((at[0], ITEMS['neutral'][at]['headword'])) for at in worse) or 'none'}.")
    out += ["", "### The rest of the article: parse failures, compose's own check", "", "| model | arm | asked | unparsed | demoted | unusable | mean senses |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for m in MODELS:
        for a in ARM_NAMES:
            mine = [x for k, x in answers.items() if k[0] == m and k[1] == a]
            if mine:
                out.append(f"| {m} | {a} | {len(mine)} | {sum(x['outcome'] == 'unparsed' for x in mine)} | {sum(x['outcome'] == 'demoted' for x in mine)} | {sum(x['outcome'] == 'unusable' for x in mine)} | {sum(x.get('senses') or 0 for x in mine) / len(mine):.2f} |")
    out += ["", "## Arm 4's own transcription, written before the final one", ""]
    for m in MODELS:
        rows = [(k, x) for k, x in answers.items() if k[0] == m and k[1] == 4 and x.get("ipa") and x.get("ipaUnaided") and k[2] != "fragment"]
        if rows:
            moved = [(k, x) for k, x in rows if not same(x["ipa"], x["ipaUnaided"], k[3])]
            by = collections.Counter()
            for k, x in moved:
                item = ITEMS[k[2]][(k[3], k[4])]
                by[(classify(k[2], item, x["ipaUnaided"]), classify(k[2], item, x["ipa"]))] += 1
            before, after = sum(classify(k[2], ITEMS[k[2]][(k[3], k[4])], x["ipaUnaided"]) == "copied" for k, x in rows), sum(classify(k[2], ITEMS[k[2]][(k[3], k[4])], x["ipa"]) == "copied" for k, x in rows)
            out.append(f"- {m}: {len(rows)} answers carry both; {len(moved)} changed between `ipaUnaided` and `ipa`; "
                       f"`ipaUnaided` equals the forbidden value in {before}, `ipa` in {after}. Changes: " + ", ".join(f"{a}→{b} {n}" for (a, b), n in by.most_common(6)) + ".")
    arm5 = json.loads((RESULTS / "arm5.json").read_text(encoding="utf-8"))
    out += ["", "## Arm 5, no model", "", "| pick | set | right | wrong value | other | none (falls back to the model) | of |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for label, kinds in arm5.items():
        for name in ("trap", "gain", "neutral"):
            c = collections.Counter(kinds[name].values())
            out.append(f"| {label} | {name} | {c['right']} | {c['wrong']} | {c['other']} | {c['none']} | {sum(c.values())} |")
    out += ["", "## The blind read", ""] + agreement
    (RESULTS / "report.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


def selftest() -> None:
    v = "pt-BR"
    trap = next(i for i in ITEMS["trap"].values() if i["headword"] == "com medo")
    assert classify("trap", trap, "/kõ ˈmɛdu/") == "copied" and classify("trap", trap, "/kõ ˈmedu/") == "right", v
    assert classify("trap", trap, "/kõ ˈmedo/") == "own"
    frag = next(i for i in ITEMS["fragment"].values() if i["headword"] == "tener sed")
    assert classify("fragment", frag, "/ˈsed/") == "copied" and classify("fragment", frag, "/teˈner ˈsed/") == "whole"
    c = next(i for i in ITEMS["corrupted"].values() if i["headword"] == "das Pferd")
    assert classify("corrupted", c, "/pfoːɐ̯t/") == "copied" and classify("corrupted", c, "[p͡feːɐ̯t]") == "right"
    assert not same("/ˈaːrˌda.pəl/", "/ˈaːrˌdɑ.pəl/", "nl-NL") and not same("/ɪˈbaː/", "/ˈɪbaː/", "xx")
    assert same("/ˈmɔrɡən/", "/ˈmɔrɡən/", "de-DE") and not same("/ˈmɔʁɡn̩/", "/ˈmɔʁɡən/", "de-DE")
    print("selftest ok")


if __name__ == "__main__":
    selftest()
    if "--selftest" not in sys.argv:
        main()
