"""Every starter word's IPA and gender against Wiktionary, four ways.

    .venv/bin/python experiments/starter-wiktionary/measure.py

Free: no model is called. Four arms (README, "Arms"): A compose's own check over the compiled
dictionaries, all of a headword's articles; B its articles of the same part of speech; C the raw
English-edition records of that part of speech and variety; D arm C with notation evened out, one
generic step at a time. Writes `results/rows.jsonl` and `results/report.md`.
"""

from __future__ import annotations

import collections
import json
import re
import sys
import unicodedata

from common import JUDGE, RECORDS, RESULTS, ROOT, SERVED, VOCABULARIES, drafts

import tones
from residual import align, learn, stressed_vowel

from acervo.dictionaries.converters import _genders_of
from acervo.dictionaries.model import resolve_pos
from acervo.services.capture.dictionary_check import (
    attested, gender_verdict, ipa_verdict, keys_for, per, reading_verdict, transcription_to_judge, unvowelled,
)
from acervo.grammatical_gender import gender_for
from acervo.services.capture.vet import disagreement
from acervo.services.dictionaries.lookup import Found, articles_for, primary

CONFIG = json.loads((RESULTS.parent / "varieties.json").read_text(encoding="utf-8"))
VETO, NEUTRAL = set(CONFIG["veto"]), set(CONFIG["neutral"])
CONTENT = {"noun", "verb", "adj", "adv"}


def same_pos(draft: str | None, label: str | None) -> bool:
    """Acervo files conjunctions, prepositions and pronouns as `expression`, so anything that is not a
    content word answers for one."""
    resolved = resolve_pos(label)[0]
    if draft in CONTENT:
        return resolved == draft
    return resolved not in CONTENT


# ── Arabic vowelling ──────────────────────────────────────────────────────────────────────────

_SILENT = re.compile("[ْـ]")              # sukun, tatweel
_BEFORE_LONG = re.compile("َ(?=[اى])|ِ(?=ي)|ُ(?=و)")
_FINAL = re.compile("[ً-ِٗ-ٟ]+$")     # case vowels and tanwin, at the end


def vowelled(text: str) -> str:
    """A vowelled Arabic spelling without what writers leave out: sukun, the vowel before its own long
    letter, the case ending."""
    text = unicodedata.normalize("NFC", text)
    text = _SILENT.sub("", text)
    return _FINAL.sub("", _BEFORE_LONG.sub("", text))


def vowelled_forms(record: dict) -> set[str]:
    found = [form for form in record["forms"] if form]
    found += [re.split(r"\s*[•(]", head["expansion"])[0].strip() for head in record["head_templates"]]
    return {vowelled(item) for item in found if item and unvowelled(item) != item}


# ── variety ───────────────────────────────────────────────────────────────────────────────────

def kind_of(sound: dict, config: dict) -> str:
    """`own`, `neutral`, or `other`."""
    tags = list(sound.get("tags") or []) + list(sound.get("raw_tags") or [])
    words = set(tags) | ({sound["note"]} if sound.get("note") else set())
    if words & VETO:
        return "other"
    if words & set(config.get("other", [])):
        return "other"
    if words & set(config.get("own", [])):
        return "own"
    neutral = NEUTRAL | set(config.get("neutral", []))
    return "neutral" if words <= neutral else "other"


def pick(ipas: list[tuple[str, str]], config: dict) -> list[str]:
    """The transcriptions of the vocabulary's variety, its own first, broad before narrow."""
    listed = [ipa for kind in ("own", "neutral") for k, ipa in ipas if k == kind]
    listed = list(dict.fromkeys(listed))
    for phone in config.get("drop", []):
        listed = [item for item in listed if phone not in item] or listed
    for phone in config.get("prefer", []):
        listed = [item for item in listed if phone in item] or listed
    return sorted(listed, key=lambda item: not item.startswith("/"))


# ── notation ──────────────────────────────────────────────────────────────────────────────────

_MARKS = dict.fromkeys(map(ord, "̟̠̝̞̹̜̪̺̩̯̽̈̚"))
_TONE = re.compile("[˥-˩꜀-ꜟ̀́̂̄̌ꜛꜜ]")
_AFFRICATES = {"ʧ": "tʃ", "ʤ": "dʒ", "ʨ": "tɕ", "ʥ": "dʑ", "ʦ": "ts", "ʣ": "dz", "ʈʂ": "tʂ"}


def marks(text: str) -> str:
    return unicodedata.normalize("NFD", text).translate(_MARKS)


def no_tone(text: str) -> str:
    return _TONE.sub("", unicodedata.normalize("NFD", text))


def affricates(text: str) -> str:
    for ligature, pair in _AFFRICATES.items():
        text = text.replace(ligature, pair)
    return text


def no_length(text: str) -> str:
    return text.replace("ː", "").replace("ˑ", "")


LADDER = (("marks", marks), ("affricates", affricates), ("tone", no_tone), ("length", no_length))


def normalised(value: str, steps: int) -> str:
    for _, step in LADDER[:steps]:
        value = step(value)
    return value


# ── the arms ──────────────────────────────────────────────────────────────────────────────────

def verdict_of(headword: str, ipa: str | None, found: list[Found], steps: int = 0) -> dict:
    judged = transcription_to_judge(headword, ipa, found) if ipa else None
    if not judged:
        return {"kind": "no-entry" if ipa else "no-ipa"}
    said, held = judged
    said, held = normalised(said, steps), [normalised(item, steps) for item in held]
    verdict = ipa_verdict(said, held)
    if verdict.nearest is None:
        return {"kind": verdict.kind}
    return {"kind": verdict.kind, "said": said, "nearest": verdict.nearest, "per": round(per(said, verdict.nearest), 3)}


def arm_c(word: dict, records: dict[str, list[dict]], config: dict) -> dict:
    """The word's own records: key, part of speech, spelling, variety; and why, when there are none."""
    draft = word["draft"]
    headword = draft["headword"]
    info: dict = {"key": None, "pos": None, "ambiguous": False, "kinds": []}
    for key in keys_for(headword, draft["lemma"] or ""):
        if records.get(key):
            break
    else:
        return {**info, "why": "no-entry"}
    entries = records[key]
    info["key"] = key
    if unvowelled(headword) != headword:
        spelled = [r for r in entries if vowelled(headword) in vowelled_forms(r)]
        if not spelled:
            return {**info, "why": "other-vowelling"}
        entries = spelled
    chosen = [r for r in entries if same_pos(draft["pos"], r["pos"])]
    if not chosen:
        return {**info, "why": "pos-absent"}
    info["pos"] = sorted({r["pos"] for r in chosen})
    if draft["gender"]:
        gendered = [r for r in chosen if draft["gender"] in _genders_of([r])] or chosen
        info["genderNarrowed"] = len(gendered) < len(chosen)
        chosen = gendered
    by_etymology: dict = {}
    for record in chosen:
        listed = [(kind_of(s, config), s["ipa"]) for s in record["sounds"] if s.get("ipa")]
        own = [(kind, ipa) for kind, ipa in listed if kind != "other"]
        by_etymology.setdefault(record["etymology"], []).extend(own)
    info["kinds"] = sorted({kind for listed in by_etymology.values() for kind, _ in listed})
    sets = {tuple(sorted({ipa for _, ipa in listed})) for listed in by_etymology.values() if listed}
    info["ambiguous"] = len(sets) > 1
    ipas = pick([item for listed in by_etymology.values() for item in listed], config)
    info["ipas"] = ipas
    info["genders"] = _genders_of(chosen)
    info["records"] = chosen
    info["why"] = "ok" if ipas else "other-variety-only" if any(
        s.get("ipa") for r in chosen for s in r["sounds"]) else "no-ipa"
    return info


def found_for(headword: str, c: dict) -> list[Found]:
    """Arm C in the shape the shipped comparison reads. An Arabic key is the word's own spelling here,
    since the record was matched by its vowels, so it is filed under the headword itself."""
    words = headword.split()
    key = c["key"]
    # `l'abeille` is one written word, so `keys_for` finds the lemma and the shipped comparison calls it
    # another form; here it is filed under the headword, and counted as a gap of compose's.
    elided = bool(re.match(r"^\w+['’]", headword)) and bool(key) and headword.endswith(key)
    if unvowelled(headword) != headword or elided:
        key = " ".join(words)
    return [Found("raw", key, [{"ipas": c["ipas"]}])] if c.get("ipas") else []


def measure(vocabulary: str, language: str) -> list[dict]:
    records: dict[str, list[dict]] = collections.defaultdict(list)
    for line in open(RECORDS / f"{language}.jsonl", encoding="utf-8"):
        record = json.loads(line)
        record["senses"] = [{"tags": record["senseTags"]}]    # the shape `_genders_of` reads
        records[record["word"]].append(record)
    config = CONFIG["vocabularies"][vocabulary]
    rows = []
    for word in drafts(vocabulary):
        draft, before = word["draft"], word.get("draftBefore") or {}
        headword, lemma, ipa = draft["headword"], draft["lemma"] or "", draft["ipa"]
        lang = draft["language"]
        directory = JUDGE if primary(lang) in {"ar", "el", "hi", "id", "ko", "nl", "pl", "th", "tr", "vi"} else SERVED
        found = articles_for(directory, lang, keys_for(headword, lemma))
        # Arm A must be compose's own check, on every draft.
        sentence = disagreement({"reading": draft["reading"], "ipa": ipa, "gender": draft["gender"]},
                                {"headword": headword, "language": lang}, found)
        a = verdict_of(headword, ipa, found)
        # The shipped check never compares a Mandarin transcription: it is derived from the reading.
        flagged = lang.split("-")[0] != "zh" and a["kind"] == "mismatch"
        _, _, genders = attested(x for f in found for x in f.articles)
        gender = gender_verdict(draft["gender"], [gender_for(lang, g) or g for g in genders])
        reading_flag = False
        if lang.startswith("zh"):
            reading = reading_verdict(draft["reading"], attested(x for f in found for x in f.articles)[0])
            reading_flag = reading.kind in {"neutral-only", "tone-mismatch", "mismatch"}
        assert bool(sentence) == (flagged or reading_flag or gender.kind == "mismatch"), (vocabulary, headword, sentence, a)
        inpos = [Found(f.dictionary_id, f.key, [x for x in f.articles if same_pos(draft["pos"], x.get("posLabel") or x.get("pos"))]) for f in found]
        inpos = [f for f in inpos if f.articles]
        b = verdict_of(headword, ipa, inpos) if inpos or not found else {"kind": "pos-absent"}
        c = arm_c(word, records, config)
        c_found = found_for(headword, c)
        c_verdict = verdict_of(headword, ipa, c_found) if c["why"] in ("ok",) else {"kind": c["why"] if ipa else "no-ipa"}
        ladder = [verdict_of(headword, ipa, c_found, n) if c["why"] == "ok" else {"kind": c_verdict["kind"]}
                  for n in range(1, len(LADDER) + 1)]
        claims = [f for f in (word.get("corrected") or {}).get("faults", []) if f["category"] in ("field.ipa", "field.gender", "field.reading")]
        row = {"vocabulary": vocabulary, "key": word["key"], "headword": headword, "lemma": lemma,
               "pos": draft["pos"], "ipa": ipa, "reading": draft["reading"], "gender": draft["gender"],
               "a": a, "b": b, "c": c_verdict, "d": ladder, "cWhy": c["why"], "elided": bool(re.match(r"^\w+['’]", headword)),
               "wiktionary": c.get("ipas", [])[:4], "wiktionaryGenders": c.get("genders", []),
               "etymologies": len({r["etymology"] for r in c.get("records", [])}),
               "ownTagged": "own" in c["kinds"], "ambiguous": c["ambiguous"],
               "genderA": {"kind": gender.kind, "attested": genders},
               "before": {"ipa": before.get("ipa"), "gender": before.get("gender"), "reading": before.get("reading")} if before else None,
               "claims": [[f["category"], f["severity"], f.get("quote"), f.get("why")] for f in claims]}
        # The article the judge corrected: does the old transcription stand against the same dictionary?
        if before:
            row["beforeC"] = verdict_of(headword, before.get("ipa"), c_found, len(LADDER)) if c["why"] == "ok" else {"kind": c_verdict["kind"]}
            row["afterC"] = ladder[-1]
        if vocabulary in ("vi-VN", "th-TH") and ipa:
            row["tone"] = tones.compare(vocabulary, headword, ipa, c.get("ipas", []))
        if vocabulary == "ja-JP":
            row["kana"] = kana_of(headword, draft["reading"])
        rows.append(row)
    residuals(rows)
    return rows


def kana_of(headword: str, reading: str | None) -> dict:
    """JMdict's readings of the headword. `reading` is absent there for a word written in kana."""
    found = articles_for(SERVED, "ja", [headword])
    held = [a.get("reading") for f in found if f.dictionary_id == "jmdict-eng" for a in f.articles]
    held = list(dict.fromkeys(r for r in held if r))
    if not held:
        return {"kind": "no-entry", "held": []}
    if not reading:
        return {"kind": "no-reading", "held": held}
    hira = lambda t: "".join(chr(ord(c) - 0x60) if 0x30A1 <= ord(c) <= 0x30F6 else c for c in t)
    return {"kind": "match" if hira(reading) in {hira(h) for h in held} else "mismatch", "held": held}


def flat(ipa: str) -> list[str]:
    from acervo.services.capture.dictionary_check import phones
    return [p for p, _ in phones(no_length(normalised(ipa, len(LADDER))))]


def residuals(rows: list[dict]) -> None:
    """Arm E: the phones left over once the vocabulary's regular correspondences are written as one."""
    usable = [r for r in rows if r["c"].get("nearest") and r["c"].get("said")]
    table = learn([(flat(r["c"]["said"]), flat(r["c"]["nearest"])) for r in usable])
    for r in usable:
        said = [table.get(p, p) for p in flat(r["c"]["said"])]
        reference = [table.get(p, p) for p in flat(r["c"]["nearest"])]
        edits = [(a, b) for a, b in align(said, reference) if a != b]
        mine, theirs = stressed_vowel(r["c"]["said"]), stressed_vowel(r["c"]["nearest"])
        r["e"] = {"per": round(len(edits) / max(len(reference), 1), 3), "edits": edits[:8],
                  "kind": "match" if not edits else "close" if len(edits) / max(len(reference), 1) <= 0.2 else "mismatch"}
        r["stress"] = ("unmarked" if not mine or not theirs else "same" if mine == theirs
                       else "differ" if mine[1] == theirs[1] else "counts-differ")
    if rows:
        TABLES[rows[0]["vocabulary"]] = table


TABLES: dict[str, dict] = {}


# ── the report ────────────────────────────────────────────────────────────────────────────────

ORDER = ("match", "stress-only", "vowels-agree", "close", "mismatch")


def counts(kinds: list[str]) -> collections.Counter:
    return collections.Counter(kinds)


def report(rows: list[dict]) -> str:
    out = ["# The starters against Wiktionary · the measurement", "",
           "Generated by `measure.py`; the reading of it is in `README.md`.", "",
           "## Transcriptions, per arm", "",
           "Counts of words. `mismatch` is what compose's check flags (PER over 0.2).", "",
           "| vocabulary | words | with IPA | A mismatch | B mismatch | C compared | C mismatch | C→D mismatch (marks) | +affricates | +tone | +length | not compared (C) | pos-absent | ambiguous |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for v in VOCABULARIES:
        mine = [r for r in rows if r["vocabulary"] == v]
        c = [r for r in mine if r["c"]["kind"] in ORDER]
        a = [r for r in mine if r["a"]["kind"] in ORDER]
        out.append(f"| {v} | {len(mine)} | {sum(bool(r['ipa']) for r in mine)} | "
                   f"{sum(r['a']['kind'] == 'mismatch' for r in a)} | {sum(r['b']['kind'] == 'mismatch' for r in mine)} | {len(c)} | "
                   f"{sum(r['c']['kind'] == 'mismatch' for r in c)} | "
                   + " | ".join(str(sum(r["d"][n]["kind"] == "mismatch" for r in c)) for n in range(len(LADDER)))
                   + f" | {sum(r['cWhy'] not in ('ok',) for r in mine)} | {sum(r['cWhy'] == 'pos-absent' for r in mine)} | {sum(r['ambiguous'] for r in mine)} |")
    out += ["", "## C classes with every notation step, words compared", "",
            "| vocabulary | " + " | ".join(ORDER) + " |", "| --- | " + " | ".join("---" for _ in ORDER) + " |"]
    for v in VOCABULARIES:
        c = collections.Counter(r["d"][-1]["kind"] for r in rows if r["vocabulary"] == v)
        out.append(f"| {v} | " + " | ".join(str(c[k]) for k in ORDER) + " |")
    out += ["", "## Where arms disagree (words both compare)", "",
            "| vocabulary | A flags, B not | B flags, A not | B flags, C not | C flags, B not |", "| --- | --- | --- | --- | --- |"]
    for v in VOCABULARIES:
        m = [r for r in rows if r["vocabulary"] == v]
        f = lambda r, arm: r[arm]["kind"] == "mismatch"
        out.append(f"| {v} | {sum(f(r, 'a') and not f(r, 'b') for r in m)} | {sum(f(r, 'b') and not f(r, 'a') for r in m)} | "
                   f"{sum(f(r, 'b') and not f(r, 'c') for r in m)} | {sum(f(r, 'c') and not f(r, 'b') for r in m)} |")
    out += ["", "## Gender (nouns)", "", "| vocabulary | compared (A) | A mismatch | C mismatch | C has none |", "| --- | --- | --- | --- | --- |"]
    for v in VOCABULARIES:
        m = [r for r in rows if r["vocabulary"] == v and r["pos"] == "noun" and r["gender"]]
        gc = [gender_verdict(r["gender"], r["wiktionaryGenders"]).kind for r in m]
        out.append(f"| {v} | {sum(r['genderA']['kind'] != 'no-entry' for r in m)} | {sum(r['genderA']['kind'] == 'mismatch' for r in m)} | "
                   f"{gc.count('mismatch')} | {gc.count('no-entry')} |")
    out += ["", "## The judge's IPA claims, against arm C with notation evened out", "",
            "The judge's severity-3 `field.ipa` claims; `before`/`after` is the transcription's class before and after its correction.", "",
            "| vocabulary | claims | before: bad | before: fine | not compared | after: bad | after: fine |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for v in VOCABULARIES:
        m = [r for r in rows if r["vocabulary"] == v and r["before"] and any(c[0] == "field.ipa" and c[1] == 3 for c in r["claims"])]
        held = [r for r in m if r["beforeC"]["kind"] in ORDER and r["afterC"]["kind"] in ORDER]
        bad = lambda k: k in ("mismatch", "close")
        out.append(f"| {v} | {len(m)} | {sum(bad(r['beforeC']['kind']) for r in held)} | {sum(not bad(r['beforeC']['kind']) for r in held)} | {len(m) - len(held)} | "
                   f"{sum(bad(r['afterC']['kind']) for r in held)} | {sum(not bad(r['afterC']['kind']) for r in held)} |")
    out += ["", "## Arm E: regular correspondences taken out, and stress", "",
            "Learnt per vocabulary (draft phone -> Wiktionary's), then the words left with any edit (`close` PER at most 0.2).", "",
            "| vocabulary | compared | no edits | close | mismatch | stress differs | learnt |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for v in VOCABULARIES:
        m = [r for r in rows if r["vocabulary"] == v and "e" in r]
        k = collections.Counter(r["e"]["kind"] for r in m)
        out.append(f"| {v} | {len(m)} | {k['match']} | {k['close']} | {k['mismatch']} | {sum(r['stress'] == 'differ' for r in m)} | "
                   + ", ".join(f"{a}→{b}" for a, b in sorted(TABLES.get(v, {}).items())) + " |")
    out += ["", "## Tones (vi against the spelling, th against Wiktionary)", ""]
    for v in ("vi-VN", "th-TH"):
        c = collections.Counter(r["tone"]["tone"] for r in rows if r["vocabulary"] == v and "tone" in r)
        out.append(f"- {v}: " + ", ".join(f"{k} {n}" for k, n in c.most_common()) + f"; no IPA at all: {sum(not r['ipa'] for r in rows if r['vocabulary'] == v)}")
    kana = [r for r in rows if r["vocabulary"] == "ja-JP"]
    c = collections.Counter(r["kana"]["kind"] for r in kana)
    out += ["", "## Japanese readings against JMdict", "", "- " + ", ".join(f"{k} {n}" for k, n in c.most_common())]
    out += ["", "Elided headwords (`l'…`) compose's own lookup cannot compare: " + ", ".join(
        f"{v} {sum(r['elided'] and r['a']['kind'] == 'no-entry' for r in rows if r['vocabulary'] == v)}" for v in ("fr-FR", "it-IT")) + "."]
    return "\n".join(out)


def main() -> None:
    rows = [row for v, language in VOCABULARIES.items() for row in measure(v, language)]
    with open(RESULTS / "rows.jsonl", "w", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    (RESULTS / "report.md").write_text(report(rows) + "\n", encoding="utf-8")
    print((RESULTS / "report.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
