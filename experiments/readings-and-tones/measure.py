"""Japanese readings and Vietnamese tones: what compose's two new checks catch, and what the prompt line does.

    .venv/bin/python experiments/readings-and-tones/measure.py starters          # free, offline
    .venv/bin/python experiments/readings-and-tones/measure.py ask RUN           # 80 calls on the free key, resumable
    .venv/bin/python experiments/readings-and-tones/measure.py score RUN         # free

`starters` reads every starter compose file of `ja-JP` and `vi-VN` (`data/starter/<id>/compose/`): the first
draft (`draftBefore`, or `draft` where nothing was corrected), the raw reply the model gave, and the corrected
`draft`. It classes each with the shipped code (`vet.reading_for`, `vietnamese_tones.verdict`), runs the
whole shipped check on the raw reply to see what compose would do with it now, and compares the tone
classes with the experiment's first reader (`../starter-wiktionary/tones.py`). It writes `starters.json`
and `starters.md`.

`ask` sends the 40 Vietnamese and 40 Thai words of `words-vi.txt` and `words-th.txt` to one model exactly as
compose does (`compose_parts`), with the starter's own request, and keeps the raw replies in
`RUN/replies.jsonl`. `score` classes each transcription's tone notation and writes `RUN/report.md`, beside
the notation the same words had in their first drafts.
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import re
import sys
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from acervo.services.capture.compose import compose_parts
from acervo.services.capture.vet import _HAN, reading_for
from acervo.services.models import Demoted, Unusable
from acervo.vietnamese_tones import syllables, verdict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STARTERS = ROOT / "data" / "starter"
DICTIONARIES = ROOT / "data" / "dictionaries" / "out"
PROVIDER, MODEL = "gemini-api", "gemini-3.5-flash-lite"
SECONDS_BETWEEN = 4.3  # 15 requests a minute is the free tier's limit for this model
WORDS_PER_LANGUAGE = 40
VOCABULARIES = {"vi": "vi-VN", "th": "th-TH"}

sys.path.insert(0, str(HERE.parent / "starter-wiktionary"))
import tones as first_reader  # noqa: E402  (the experiment's own reader, compared, never shipped)


def vocabulary_record(vocabulary: str) -> tuple[dict, list[dict]]:
    """What compose is told about a starter vocabulary, and its topics, as `scripts/starter/build.py` does."""
    document = yaml.safe_load((ROOT / "scripts" / "starter" / "vocabularies.yaml").read_text(encoding="utf-8"))
    item = {**document["defaults"], **next(one for one in document["vocabularies"] if one["id"] == vocabulary)}
    keys = ("language", "definitionLang", "glossLangs", "notesLang", "level", "region")
    return {key: item[key] for key in keys if item.get(key) is not None}, [
        {"name": name} for name in document["topics"].values()]


def compose_files(vocabulary: str) -> list[tuple[str, dict]]:
    return [(path.stem, json.loads(path.read_text(encoding="utf-8")))
            for path in sorted((STARTERS / vocabulary / "compose").glob("*.json"))
            if not path.name.endswith(".failed.json")]


def raw_reply(document: dict) -> dict | None:
    """The reply the first draft was built from: the last one the starter builder kept."""
    for reply in reversed(document.get("replies") or []):
        try:
            return json.loads(reply.get("text") or "")
        except ValueError:
            continue
    return None


def shipped_check(vocabulary: str, document: dict, reply: dict | None) -> str:
    """What compose's whole check, as shipped now, does with the raw reply."""
    if reply is None:
        return "no reply"
    record, topics = vocabulary_record(vocabulary)
    resolution = document["request"]["resolution"]
    _, _, check = compose_parts(ROOT / "prompts", DICTIONARIES, resolution, document["request"]["request"],
                                record, topics)
    try:
        check(reply)
    except Demoted as doubt:
        return f"demoted by {doubt.by}{' (incomplete)' if doubt.incomplete else ''}"
    except Unusable:
        return "passed over by another check"
    return "passes"


# ── Japanese ─────────────────────────────────────────────────────────────────


def japanese_class(headword: str, reading: str | None) -> str:
    if not _HAN.search(headword):
        return "no kanji"
    kept = reading_for("ja", headword, reading)
    if kept:
        return "reading"
    return "not kana" if (reading or "").strip() else "no reading"


# ── Vietnamese ───────────────────────────────────────────────────────────────

VI_ORDER = ("match", "differ", "missing", "none", "uncounted")
VI_NAMES = {"match": "match", "differ": "differ", "missing": "no tone it can read", "none": "no transcription",
            "uncounted": "syllables do not line up"}


def first_reader_class(headword: str, ipa: str | None) -> str:
    """`../starter-wiktionary/tones.py`'s verdict, in this file's names, to show what changed."""
    if not (ipa or "").strip():
        return "none"
    kind = first_reader.compare("vi-VN", headword, ipa, [])["tone"]
    return {"ok": "match", "wrong": "differ", "missing": "missing", "missing-some": "missing",
            "syllables-differ": "uncounted"}[kind]


def accents_over_vowels(ipa: str | None) -> bool:
    """A transcription writing tones as marks over the vowel (`/ɓaː̀/`), as some first drafts did."""
    marks = {"\u0300", "\u0301", "\u0309", "\u0303", "\u0323", "\u0302", "\u030c"}
    return any(char in marks for char in unicodedata.normalize("NFD", ipa or ""))


def starters() -> None:
    rows: list[dict] = []
    for key, document in compose_files("ja-JP"):
        first, corrected, reply = document.get("draftBefore") or document["draft"], document["draft"], raw_reply(document)
        headword = corrected["headword"]
        rows.append({"vocabulary": "ja-JP", "key": key, "headword": headword, "model": document["model"],
                     "reply": japanese_class(headword, (reply or {}).get("reading")),
                     "first": japanese_class(headword, first.get("reading")),
                     "corrected": japanese_class(headword, corrected.get("reading")),
                     "check": shipped_check("ja-JP", document, reply)})
    for key, document in compose_files("vi-VN"):
        first, corrected, reply = document.get("draftBefore") or document["draft"], document["draft"], raw_reply(document)
        headword = corrected["headword"]
        row = {"vocabulary": "vi-VN", "key": key, "headword": headword, "model": document["model"]}
        for name, ipa in (("reply", (reply or {}).get("ipa")), ("first", first.get("ipa")),
                          ("corrected", corrected.get("ipa"))):
            found = verdict(headword, ipa)
            row[name] = found.kind
            row[f"{name}Ipa"] = ipa
            row[f"{name}Got"] = found.got
            row[f"{name}Before"] = first_reader_class(headword, ipa)
        row["want"] = verdict(headword, None).want
        row["accents"] = accents_over_vowels(first.get("ipa"))
        row["check"] = shipped_check("vi-VN", document, reply)
        rows.append(row)
    (HERE / "starters.json").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")

    ja = [row for row in rows if row["vocabulary"] == "ja-JP"]
    vi = [row for row in rows if row["vocabulary"] == "vi-VN"]
    lines = ["# Japanese readings and Vietnamese tones in the starters", "",
             f"## Japanese: {len(ja)} words, {sum(row['first'] != 'no kanji' for row in ja)} with kanji", "",
             "| | reading | no reading | reading not in kana | no kanji |", "| --- | ---: | ---: | ---: | ---: |"]
    for name, title in (("reply", "raw reply"), ("first", "first draft"), ("corrected", "corrected")):
        count = collections.Counter(row[name] for row in ja)
        lines.append(f"| {title} | {count['reading']} | {count['no reading']} | {count['not kana']} | {count['no kanji']} |")
    missing = [row for row in ja if row["first"] in ("no reading", "not kana")]
    lines += ["", "First drafts without a reading, by model: " + ", ".join(
        f"{model} {count}" for model, count in collections.Counter(row["model"] for row in missing).most_common())]

    lines += ["", f"## Vietnamese: {len(vi)} words", "",
              "| | " + " | ".join(VI_NAMES[kind] for kind in VI_ORDER) + " |",
              "| --- |" + " ---: |" * len(VI_ORDER)]
    for name, title in (("reply", "raw reply"), ("first", "first draft"), ("corrected", "corrected"),
                        ("firstBefore", "first draft, first reader"), ("correctedBefore", "corrected, first reader")):
        count = collections.Counter(row[name] for row in vi)
        lines.append(f"| {title} | " + " | ".join(str(count[kind]) for kind in VI_ORDER) + " |")
    accented = [row for row in vi if row["accents"]]
    lines += ["", f"First drafts writing tones as marks over the vowel: {len(accented)}, classed " + ", ".join(
        f"{VI_NAMES[kind]} {count}" for kind, count in collections.Counter(row["first"] for row in accented).most_common())]
    lines += ["", "By model, first drafts: " + "; ".join(
        f"{model}: " + ", ".join(f"{VI_NAMES[kind]} {count}" for kind, count in
                                 collections.Counter(row["first"] for row in vi if row["model"] == model).most_common())
        for model in sorted({row["model"] for row in vi}))]

    changed = [row for row in vi for stage in ("first", "corrected") if row[stage] != row[f"{stage}Before"]]
    lines += ["", "### Where this reader and the first one differ", "",
              "| word | stage | transcription | first reader | this one |", "| --- | --- | --- | --- | --- |"]
    for row in vi:
        for stage in ("first", "corrected"):
            if row[stage] != row[f"{stage}Before"]:
                lines.append(f"| {row['headword']} | {stage} | `{row[stage + 'Ipa']}` | {row[stage + 'Before']} | {row[stage]} |")
    if not changed:
        lines.append("| none | | | | |")

    lines += ["", "### Corrected articles the check doubts", "",
              "| word | spelled | transcription | read | class |", "| --- | --- | --- | --- | --- |"]
    for row in vi:
        if row["corrected"] not in ("match",):
            lines.append(f"| {row['headword']} | {' '.join(row['want'])} | `{row['correctedIpa']}` | "
                         f"{' '.join(str(tone) for tone in row['correctedGot'])} | {VI_NAMES[row['corrected']]} |")

    lines += ["", "## What the whole shipped check does with the raw reply", "",
              "| vocabulary | outcome | words |", "| --- | --- | ---: |"]
    for vocabulary, part in (("ja-JP", ja), ("vi-VN", vi)):
        for outcome, count in collections.Counter(row["check"] for row in part).most_common():
            lines.append(f"| {vocabulary} | {outcome} | {count} |")
    (HERE / "starters.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


# ── the prompt line on fresh replies ─────────────────────────────────────────


def words(language: str) -> list[str]:
    """The words asked, drawn once from the starter with a fixed seed and kept in a file before any call."""
    path = HERE / f"words-{language}.txt"
    if not path.exists():
        keys = [key for key, _ in compose_files(VOCABULARIES[language])]
        chosen = sorted(random.Random(f"readings-and-tones-{language}").sample(keys, WORDS_PER_LANGUAGE))
        path.write_text("\n".join(chosen) + "\n", encoding="utf-8")
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]


def replies(run: Path) -> dict[str, dict]:
    path = run / "replies.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return {row["key"]: row for row in map(json.loads, lines)}


def ask(run: Path, model: str, prompts: Path, languages: list[str]) -> None:
    from acervo.models import call
    from acervo.models.errors import ProviderUnavailable
    from acervo.models.local import load_local

    run.mkdir(exist_ok=True)
    row, done, lock = load_local().find(PROVIDER), replies(run), threading.Lock()
    asked = [(language, key) for language in languages for key in words(language) if key not in done]
    started = time.monotonic()

    def one(numbered: tuple[int, tuple[str, str]]) -> None:
        place, (language, key) = numbered
        vocabulary = VOCABULARIES[language]
        document = json.loads((STARTERS / vocabulary / "compose" / f"{key}.json").read_text(encoding="utf-8"))
        record, topics = vocabulary_record(vocabulary)
        system, user, _ = compose_parts(prompts, DICTIONARIES, document["request"]["resolution"],
                                        document["request"]["request"], record, topics)
        time.sleep(max(0.0, started + place * SECONDS_BETWEEN - time.monotonic()))
        for attempt in range(6):
            try:
                result = call.text(user, row=row, model=model, system=system, as_json=True)
                break
            except ProviderUnavailable as error:
                if attempt == 5:
                    print(f"{key}: {error.reason}")
                    return
                time.sleep(15 * (attempt + 1))
        with lock, open(run / "replies.jsonl", "a", encoding="utf-8") as out:
            out.write(json.dumps({"key": key, "vocabulary": vocabulary, "model": model, "answer": result.parsed,
                                  "text": None if result.parsed else result.text}, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, enumerate(asked)))
    print(f"{len(replies(run))} of {WORDS_PER_LANGUAGE * len(languages)} answered")


_CHAO = re.compile(r"[˥-˩]")


def notation(ipa: str | None) -> str:
    """How a transcription writes its tones: Chao letters on every syllable, on some, accents, or none."""
    if not (ipa or "").strip():
        return "no transcription"
    parts = syllables(ipa or "")
    with_letters = sum(bool(_CHAO.search(part)) for part in parts)
    if with_letters == len(parts):
        return "Chao on every syllable"
    if accents_over_vowels(ipa):
        return "accents over the vowel"
    return "Chao on some syllables" if with_letters else "no tone written"


NOTATIONS = ("Chao on every syllable", "Chao on some syllables", "accents over the vowel", "no tone written",
             "no transcription")


def score(run: Path) -> None:
    rows = []
    for key, reply in replies(run).items():
        vocabulary = reply["vocabulary"]
        document = json.loads((STARTERS / vocabulary / "compose" / f"{key}.json").read_text(encoding="utf-8"))
        headword = document["draft"]["headword"]
        before = raw_reply(document) or {}
        ipa = (reply["answer"] or {}).get("ipa")
        row = {"key": key, "vocabulary": vocabulary, "headword": headword, "ipa": ipa,
               "notation": notation(ipa), "firstIpa": before.get("ipa"), "firstNotation": notation(before.get("ipa")),
               "firstModel": document["model"], "correctedIpa": document["draft"].get("ipa")}
        if vocabulary == "vi-VN":
            row["tones"] = verdict(headword, ipa).kind
            row["firstTones"] = verdict(headword, before.get("ipa")).kind
        rows.append(row)
    (run / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    model = next(iter(replies(run).values()))["model"]
    lines = [f"# The Chao line: {len(rows)} starter words, {model}", ""]
    for vocabulary in VOCABULARIES.values():
        part = [row for row in rows if row["vocabulary"] == vocabulary]
        if not part:
            continue
        lines += [f"## {vocabulary}: {len(part)} words", "", "| notation | this run | first drafts of the same words |",
                  "| --- | ---: | ---: |"]
        now, then = (collections.Counter(row[name] for row in part) for name in ("notation", "firstNotation"))
        lines += [f"| {name} | {now[name]} | {then[name]} |" for name in NOTATIONS]
        if vocabulary == "vi-VN":
            lines += ["", "| tones against the spelling | this run | first drafts |", "| --- | ---: | ---: |"]
            now, then = (collections.Counter(row[name] for row in part) for name in ("tones", "firstTones"))
            lines += [f"| {VI_NAMES[kind]} | {now[kind]} | {then[kind]} |" for kind in VI_ORDER]
        lines += ["", "| word | this run | first draft | corrected |", "| --- | --- | --- | --- |"]
        lines += [f"| {row['headword']} | `{row['ipa']}` | `{row['firstIpa']}` | `{row['correctedIpa']}` |" for row in part]
        lines.append("")
    (run / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=("starters", "ask", "score"))
    parser.add_argument("run", nargs="?", help="the run's directory, beside this file")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--languages", nargs="*", default=list(VOCABULARIES), choices=list(VOCABULARIES))
    parser.add_argument("--prompts", type=Path, default=ROOT / "prompts", help="another wording of the prompts")
    arguments = parser.parse_args()
    if arguments.step == "starters":
        starters()
    elif arguments.step == "ask":
        ask(HERE / arguments.run, arguments.model, arguments.prompts, arguments.languages)
    else:
        score(HERE / arguments.run)
