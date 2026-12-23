"""How often does the Cantonese dictionary disagree with a right Jyutping reading, and with a wrong one?

    .venv/bin/python experiments/cantonese-readings/measure.py ask RUN      # one model call a word, resumable
    .venv/bin/python experiments/cantonese-readings/measure.py score RUN    # free

`ask` sends every word of `words.txt` to one model exactly as compose does (`compose_parts`), at the pace
the free key allows, and keeps the raw reply in `RUN/replies.jsonl`. `score` compares each reading with the installed dictionaries through
the shipped lookup and `jyutping_verdict`, and asks Wiktionary (`wiktionary.json`, taken once from the
kaikki.org dump) who is right where they differ. It writes `RUN/results.json` and `RUN/report.md`.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from acervo.models import call
from acervo.models.errors import ProviderUnavailable
from acervo.models.local import load_local
from acervo.services.capture.compose import compose_parts
from acervo.services.capture.dictionary_check import JYUTPING_CLASSES, attested, jyutping_verdict, keys_for
from acervo.services.capture.vet import reading_for
from acervo.services.dictionaries.lookup import articles_for

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DICTIONARIES = ROOT / "data" / "dictionaries" / "out"
DUMP = ROOT / "data" / "dictionaries" / "src" / "kaikki.org-dictionary-Chinese.jsonl"
PROVIDER, MODEL = "gemini-api", "gemini-3.5-flash-lite"
SECONDS_BETWEEN = 4.3  # 15 requests a minute is the free tier's limit for this model
VOCABULARY = {"language": "yue", "definitionLang": "en", "glossLangs": ["en"], "notesLang": "en", "level": "A2"}
TOPICS = [{"name": name} for name in ("People", "Home", "Food", "Travel", "Work", "Misc")]


def words() -> list[tuple[str, str]]:
    lines = (HERE / "words.txt").read_text(encoding="utf-8").splitlines()
    return [tuple(line.split()) for line in lines if line and not line.startswith("#")]


def replies(run: Path) -> dict[str, dict]:
    path = run / "replies.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return {row["word"]: row for row in map(json.loads, lines)}


def ask(run: Path, only: list[str], model: str, prompts: Path) -> None:
    run.mkdir(exist_ok=True)
    row, done, lock = load_local().find(PROVIDER), replies(run), threading.Lock()
    asked = [item for item in words() if item[0] not in done and (not only or item[0] in only)]
    started = time.monotonic()

    def one(numbered: tuple[int, tuple[str, str]]) -> None:
        place, (word, pos) = numbered
        time.sleep(max(0.0, started + place * SECONDS_BETWEEN - time.monotonic()))
        resolution = {"language": "yue", "headword": word, "lemma": word, "pos": pos, "sentences": []}
        system, user, _ = compose_parts(prompts, DICTIONARIES, resolution, {}, VOCABULARY, TOPICS)
        for attempt in range(6):
            try:
                result = call.text(user, row=row, model=model, system=system, as_json=True)
                break
            except ProviderUnavailable as error:
                if attempt == 5:
                    print(f"{word}: {error.reason}")
                    return
                time.sleep(15 * (attempt + 1))
        with lock, open(run / "replies.jsonl", "a", encoding="utf-8") as out:
            out.write(json.dumps({"word": word, "model": model, "answer": result.parsed,
                                  "text": None if result.parsed else result.text}, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, enumerate(asked)))
    print(f"{len(replies(run))} of {len(only or words())} answered")


def wiktionary() -> dict[str, list[str]]:
    """Each word's Guangzhou Jyutping in Wiktionary, a changed tone (`waa⁶⁻²`) as the one it changed to."""
    path = HERE / "wiktionary.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    digits = str.maketrans("¹²³⁴⁵⁶⁻", "123456-")
    held: dict[str, list[str]] = {word: [] for word, _ in words()}
    with open(DUMP, "rb") as dump:
        for line in dump:
            if b"Jyutping" not in line:
                continue
            record = json.loads(line)
            if record["word"] not in held:
                continue
            for sound in record.get("sounds") or []:
                if "Jyutping" in (sound.get("tags") or []) and sound.get("zh_pron"):
                    value = re.sub(r"[1-6]-([1-6])", r"\1", sound["zh_pron"].translate(digits))
                    if value not in held[record["word"]]:
                        held[record["word"]].append(value)
    path.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return held


def judged(dictionary: str, model_right: bool, dictionary_right: bool) -> str:
    if dictionary in ("match", "no-entry", "unparsed"):
        return ""
    if model_right:
        return "false alarm"
    return "catch" if dictionary_right else "undecided"


def score(run: Path) -> None:
    held, rows = wiktionary(), []
    for word, reply in replies(run).items():
        written = (reply["answer"] or {}).get("reading")
        reading = reading_for("yue", word, written)
        found = articles_for(DICTIONARIES, "yue", keys_for(word, word))
        listed = attested(article for item in found for article in item.articles)[0]
        verdict = jyutping_verdict(reading, listed)
        reference = jyutping_verdict(reading, held[word]).kind
        rows.append({"word": word, "written": written, "reading": reading, "dictionary": listed,
                     "wiktionary": held[word], "against_dictionary": verdict.kind, "against_wiktionary": reference,
                     "judged": judged(verdict.kind, reference == "match",
                                      jyutping_verdict(verdict.nearest, held[word]).kind == "match")})
    (run / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    lines = [f"# {len(rows)} common words, {next(iter(replies(run).values()))['model']}"]
    for title, part in (("One character", [row for row in rows if len(row["word"]) == 1]),
                        ("Two characters or more", [row for row in rows if len(row["word"]) > 1])):
        lines += ["", f"## {title}: {len(part)} words", "",
                  "| Against the dictionary | words | false alarm | catch | undecided |",
                  "| --- | ---: | ---: | ---: | ---: |"]
        for kind in (*JYUTPING_CLASSES, "no-entry", "unparsed"):
            of = collections.Counter(row["judged"] for row in part if row["against_dictionary"] == kind)
            lines.append(f"| `{kind}` | {sum(of.values())} | {of['false alarm']} | {of['catch']} | {of['undecided']} |")
    for title, wanted in (("Every disagreement with the dictionary", lambda row: row["judged"]),
                          ("Passed or not judged, and Wiktionary differs", lambda row: not row["judged"]
                           and row["against_wiktionary"] not in ("match", "no-entry"))):
        lines += ["", f"## {title}", "", "| word | model | dictionary | Wiktionary | |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| {row['word']} | {row['written']} | {', '.join(row['dictionary'])} | "
                  f"{', '.join(row['wiktionary'])} | {row['judged'] or row['against_dictionary']} |"
                  for row in rows if wanted(row)]
    (run / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=("ask", "score"))
    parser.add_argument("run", help="the run's directory, beside this file")
    parser.add_argument("--only", nargs="*", default=[], help="ask only these words")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--prompts", type=Path, default=ROOT / "prompts", help="another wording of the prompts")
    arguments = parser.parse_args()
    ask(HERE / arguments.run, arguments.only, arguments.model, arguments.prompts) if arguments.step == "ask" else score(HERE / arguments.run)
