"""Number 2: what the quick look-up answers for each drawn tap, through the shipped prompt and parser.

    .venv/bin/python experiments/reading-taps/look_up.py RUN [--prompts DIR] [--provider ID] [--model ID]
    .venv/bin/python experiments/reading-taps/look_up.py RUN --spanish    # the photo spike's 59 taps

One call for each distinct sentence and cut, both browsers' cuts together, at the free key's pace. Replies go to
`runs/RUN.jsonl` as they arrive and a second start asks only what is missing. The Spanish taps' sentences come from a
book, so their run keeps the tap's id and the answered word and not the sentence.
"""

from __future__ import annotations

import argparse
import json
import re
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from acervo.errors import ApiError
from acervo.models import call
from acervo.models.errors import ProviderError
from acervo.models.local import load_local
from acervo.services.capture import resolve as resolving

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPANISH = ROOT / "experiments" / "photo-capture" / "runs" / "taps-vision-full-2048-sat.json"
NAMES = {"zh": "Chinese", "ja": "Japanese", "es": "Spanish"}


def bare(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    return re.sub(r"^(el|la|los|las|un|una) ", "", text).strip()


def questions(spanish: bool) -> list[dict]:
    if spanish:
        return [{"key": tap["id"], "language": "es", "source": "photo", "text": tap["ocrSentence"],
                 "cut": [tap["wordStart"], tap["wordEnd"]], "want": tap["unit"]}
                for tap in json.loads(SPANISH.read_text(encoding="utf-8"))]
    read = lambda name: json.loads((HERE / name).read_text(encoding="utf-8"))  # noqa: E731
    sentences = {row["id"]: row for row in read("sentences.json")}
    drawn = {(word["id"], word["tap"]): word["sentence"] for word in read("words.json") if "tap" in word}
    found = {}
    for run in read("cuts-after.json").values():
        for tap in run["taps"]:
            sentence = drawn.get((tap["word"], tap["at"]))
            if sentence and tap["cut"]:
                found[f"{sentence}:{tap['cut'][0]}-{tap['cut'][1]}"] = {
                    "key": f"{sentence}:{tap['cut'][0]}-{tap['cut'][1]}", "sentence": sentence, "cut": tap["cut"],
                    "language": sentences[sentence]["language"], "source": "reading", "text": sentences[sentence]["text"]}
    return [found[key] for key in sorted(found)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--prompts", type=Path, default=ROOT / "prompts")
    parser.add_argument("--provider", default="gemini-api")
    parser.add_argument("--model", default="gemini-3.5-flash-lite")
    parser.add_argument("--pace", type=float, default=4.3, help="seconds between calls: 15 a minute on the free key")
    parser.add_argument("--spanish", action="store_true")
    parser.add_argument("--half", choices=("tune", "judge"), help="the odd sentences, or the even ones")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    out = HERE / "runs" / f"{args.run}.jsonl"
    out.parent.mkdir(exist_ok=True)
    kept = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()] if out.exists() else []
    done = {row["key"] for row in kept}
    asked = [one for one in questions(args.spanish) if one["key"] not in done
             and (not args.half or (int(one["sentence"][2:]) % 2 == 1) == (args.half == "tune"))][:args.limit]
    row, lock, started = load_local().find(args.provider), threading.Lock(), time.monotonic()

    def answered(settings, owner, system, user, **_):
        result = call.text(user, row=row, model=args.model, system=system, as_json=True, timeout=30)
        return result.parsed, result

    resolving.llm_json = answered
    settings = SimpleNamespace(prompts_path=args.prompts)

    def one(numbered) -> None:
        place, question = numbered
        time.sleep(max(0.0, started + place * args.pace - time.monotonic()))
        request = {"text": question["text"], "source": question["source"], "language": question["language"],
                   "selection": {"start": question["cut"][0], "end": question["cut"][1]}}
        vocabulary = [{"language": question["language"], "displayName": NAMES[question["language"]], "glossLangs": ["en"]}]
        for attempt in range(4):
            began, answer, error = time.perf_counter(), None, None
            try:
                answer, _ = resolving.resolve(settings, "", request, vocabulary, quick=True)
                break
            except ApiError as refused:
                if refused.code != "unreadable_input":
                    raise  # the run is set up wrongly; only the model's own refusal is an answer
                error = refused.code
                break
            except ProviderError as refused:
                error = str(refused)[:200]
                if attempt == 3:
                    print(question["key"], error, flush=True)
                    return
                time.sleep(15 * (attempt + 1))
        entry = {"key": question["key"], "seconds": round(time.perf_counter() - began, 3), "error": error}
        if args.spanish:
            got = {name: (answer or {}).get(name) for name in ("headword", "lemma", "gloss")}
            entry |= {**got, "want": question["want"], "right": bare(question["want"]) in
                      {bare(got["lemma"] or ""), bare(got["headword"] or "")}}
        else:
            entry |= {"sentence": question["sentence"], "cut": question["cut"], "answer": answer}
        with lock, out.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, enumerate(asked)))
    print(f"{args.run}: asked {len(asked)}, {sum(1 for _ in out.open(encoding='utf-8'))} kept", flush=True)


if __name__ == "__main__":
    main()
