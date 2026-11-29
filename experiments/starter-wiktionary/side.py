"""The measurements that need no reading: what Wiktionary could fill, gender with common = either of
Dutch's two, Chinese readings, and what the judge's corrections did. Prints markdown for the README."""
import collections, json
from common import RESULTS, SERVED, VOCABULARIES, drafts
from acervo.services.capture.dictionary_check import attested, gender_verdict, keys_for, reading_verdict
from acervo.services.dictionaries.lookup import articles_for

rows = [json.loads(line) for line in open(RESULTS / "rows.jsonl", encoding="utf-8")]
by = lambda v: [r for r in rows if r["vocabulary"] == v]
print("## No IPA in the draft, and what Wiktionary has for the variety\n\n| vocabulary | no IPA | Wiktionary has one | of them broad |\n| --- | --- | --- | --- |")
for v in VOCABULARIES:
    m = [r for r in by(v) if not r["ipa"]]
    if m:
        has = [r for r in m if r["wiktionary"]]
        print(f"| {v} | {len(m)} | {len(has)} | {sum(r['wiktionary'][0].startswith('/') for r in has)} |")
print("\n## Coverage: words with an IPA and at least one Wiktionary transcription of the variety\n\n| vocabulary | words | ok | own-tagged | why not |\n| --- | --- | --- | --- | --- |")
for v in VOCABULARIES:
    m = by(v); ok = [r for r in m if r["cWhy"] == "ok"]
    why = collections.Counter(r["cWhy"] for r in m if r["cWhy"] != "ok")
    print(f"| {v} | {len(m)} | {len(ok)} | {sum(r['ownTagged'] for r in ok)} | " + ", ".join(f"{k} {n}" for k, n in why.most_common(4)) + " |")
print("\n## Gender with `common` accepted for a masculine or feminine noun\n")
for v in ("nl-NL",):
    m = [r for r in by(v) if r["gender"] and r["pos"] == "noun"]
    bad = [r for r in m if r["genderA"]["kind"] == "mismatch"]
    fixed = [r for r in bad if not (r["gender"] == "common" and set(r["genderA"]["attested"]) & {"masculine", "feminine"})]
    print(f"- {v}: {len(bad)} mismatches of {len(m)} nouns; {len(fixed)} left when common answers for m or f: " + ", ".join(f"{r['headword']} ({r['gender']} / {', '.join(r['genderA']['attested'])})" for r in fixed[:30]))
print("\n## Chinese readings against CC-CEDICT and Wiktionary\n")
c, c2 = collections.Counter(), collections.Counter(); ex = []
for w in drafts("zh-CN"):
    d = w["draft"]; f = articles_for(SERVED, "zh-Hans", keys_for(d["headword"], d["lemma"]))
    k = reading_verdict(d["reading"], attested(x for i in f for x in i.articles)[0]); c[k.kind] += 1
    if k.kind not in ("match", "no-entry", "sandhi-only"): ex.append((d["headword"], d["reading"], k.nearest, k.kind))
print("-", dict(c)); print("-", ex[:40])
print("\n## What the judge's IPA corrections did, all classes (arm C, notation evened out)\n\n| vocabulary | IPAs changed and comparable | closer to Wiktionary | further | same class |\n| --- | --- | --- | --- | --- |")
order = ("match", "stress-only", "vowels-agree", "close", "mismatch")
for v in VOCABULARIES:
    m = [r for r in by(v) if r.get("before") and r["before"]["ipa"] != r["ipa"] and r["before"]["ipa"] and r["beforeC"]["kind"] in order and r["afterC"]["kind"] in order]
    d = [order.index(r["beforeC"]["kind"]) - order.index(r["afterC"]["kind"]) for r in m]
    if m: print(f"| {v} | {len(m)} | {sum(x > 0 for x in d)} | {sum(x < 0 for x in d)} | {d.count(0)} |")
print("\n## Kana\n")
k = by("ja-JP")
none = [r for r in k if r["kana"]["kind"] == "no-entry"]
print("- no-entry:", len(none), [r["headword"] for r in none[:25]])
print("- no-reading, JMdict has one:", [(r["headword"], r["kana"]["held"][:2]) for r in k if r["kana"]["kind"] == "no-reading"][:12])
