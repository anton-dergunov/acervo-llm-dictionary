"""Does the prompt for a clip the owner chose translate the whole passage?

`prompts/acervo_clip_translate.md` is a second, shorter prompt: the owner already chose the passage,
so there is nothing to select. The same ten passages and the same clause scoring as the selector's
experiment, asked through the shipped `acervo.clips.translate`, one (provider, model) pair at a time.

    PYTHONPATH=experiments/clip-translation .venv/bin/python experiments/clip-translation/chosen.py \
        --pair gemini-api --repeats 2

Writes `chosen-results.json`: every reply with its score. Re-running replaces the pairs it asks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dataset
import run
import score

from acervo.clips.translate import build_request, parse_reply
from acervo.models import call
from acervo.models.errors import ProviderError

HERE = Path(__file__).resolve().parent
PROMPT = HERE.parents[1] / "prompts/acervo_clip_translate.md"
RESULTS = HERE / "chosen-results.json"


def ask(template: str, passage: dataset.Passage, target: str, pair: dict, tries: int = 4) -> dict:
    article = dataset.article_for(passage, target, with_decoy=False)
    candidate = dataset.candidate_for(passage)
    request = build_request(article, article.senses[0], candidate, target)
    prompt = f"{template}\n\n{json.dumps(request, ensure_ascii=False, indent=2)}\n"
    for attempt in range(1, tries + 1):
        try:
            answered = call.text(prompt, row=pair["row"], model=pair["model"], as_json=True,
                                 timeout=call.SHORT_TIMEOUT_SECONDS)
            break
        except ProviderError as error:
            if attempt == tries:
                return {"error": getattr(error, "reason", "refused")}
            time.sleep(15 * attempt)
    row = {"reply": answered.text, "seconds": round(answered.answer.seconds, 2),
           "costUsd": answered.answer.cost_usd}
    try:
        translation, matched = parse_reply(answered.parsed, article, candidate, target)
    except ValueError as unusable:
        return {**row, "error": str(unusable)}
    covered = score.coverage(translation, passage.clauses(target))
    return {**row, "translation": translation, "matched": matched, "coverage": covered.score,
            "full": covered.full, "script": score.in_target_script(translation, target)}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pair", action="append", required=True, help="provider or provider:model")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--passage", action="append", help="only these passages; nothing is written")
    parser.add_argument("--at-once", type=int, default=4, help="calls in flight per pair")
    args = parser.parse_args(argv)
    template = PROMPT.read_text(encoding="utf-8").strip()
    digest = hashlib.sha256(PROMPT.read_bytes()).hexdigest()
    held = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
    rows = held.get("rows", []) if held.get("promptSha256") == digest else []
    chosen = {f"{pair['provider']}:{pair['model']}": pair for pair in run.pairs() if pair["available"]}
    chosen = {name: pair for name, pair in chosen.items() if {pair["provider"], name} & set(args.pair)}
    wanted = [(repeat, passage, target) for repeat in range(1, args.repeats + 1)
              for passage in dataset.load() if not args.passage or passage.id in args.passage
              for target in passage.targets]
    # A pool per pair, so one provider's allowance never holds up another's answers.
    pools = {name: ThreadPoolExecutor(args.at_once) for name in chosen}
    asked = {name: [pools[name].submit(ask, template, passage, target, pair)
                    for _, passage, target in wanted] for name, pair in chosen.items()}
    for name, answers in asked.items():
        mine = [{"pair": name, "passage": passage.id, "target": target, "repeat": repeat, **answer.result()}
                for (repeat, passage, target), answer in zip(wanted, answers)]
        rows = [row for row in rows if row["pair"] != name] + mine
        good = [row for row in mine if "coverage" in row]
        mean = sum(row["coverage"] for row in good) / len(good) if good else 0
        print(f"== {name}: {len(mine)} asked, {len(mine) - len(good)} unusable, "
              f"{sum(row['full'] for row in good)} complete, mean coverage {mean:.3f}, "
              f"{sum(row['matched'] is not None for row in good)} with a matched form")
        for row in mine:
            if not row.get("full"):
                print("  ", row["passage"], row["target"], row.get("coverage", row.get("error")))
    if args.passage:
        return 0
    RESULTS.write_text(json.dumps({"promptSha256": digest, "rows": rows},
                                  ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
