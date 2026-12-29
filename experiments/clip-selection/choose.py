"""Let a model choose clips, one arm of the prompt at a time.

    P=.venv/bin/python; D=experiments/clip-selection
    $P $D/choose.py --arm shipped --arm new --split work --model gemini-3.8-flash
    $P $D/choose.py --arm new --split work --dry-run

The request and the reading of the reply are Acervo's own (`build_request`, `parse_reply`); an arm in
`arms.json` names the prompt, its optional blocks and what the model is shown. One model is asked, never
the chain, so that an answer is credited to the model that gave it. Only what is missing is asked for.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from common import (CANDIDATES, HERE, RUNS, WORDS, append, article_of, candidate_of, clips_of, config, digest,
                    lines, read, sense_id, shuffled)

from acervo.clips.select import build_request, parse_reply
from acervo.models import call
from acervo.models.errors import TRANSIENT, ProviderError
from acervo.models.local import load_local
from acervo.services.prompts import sections

SPEND = HERE / "spend.jsonl"
# USD per 1M tokens (in, out; thinking is billed as output), as in article-benchmark, and the most that one
# call is taken to cost while it is in flight.
PRICES = {"gemini-3.8-flash": (0.75, 3.75), "gemini-3.5-flash-lite": (0.30, 2.50)}
RESERVE = {"gemini-3.8-flash": 0.06, "gemini-3.5-flash-lite": 0.02}
PROVENANCE = ("channel", "speechStyle", "captionKind", "boundary")


def arms() -> dict[str, Any]:
    return json.loads((HERE / "arms.json").read_text(encoding="utf-8"))


def prompt_of(arm: dict[str, Any]) -> str:
    return sections((HERE / "arms" / f"{arm['prompt']}.md").read_text(encoding="utf-8").strip(), arm["options"])


def request_of(arm: dict[str, Any], word: dict[str, Any], clips: list[dict[str, Any]], repeat: int) -> tuple:
    """What this arm shows the model: the shipped request, with fields added or taken away."""
    article = article_of(word)
    shown = clips[:arm["candidates"]]
    if arm.get("shuffled"):
        shown = shuffled(shown, config()["seed"], word["key"], repeat)
    offered = [candidate_of(clip) for clip in shown]
    request = build_request(article, offered, word["glossLangs"][0])
    for row, clip in zip(request["candidates"], offered, strict=True):
        for name in ("before", "after"):
            row.pop(name, None)
        if arm["options"].get("context"):
            row["before"], row["after"] = clip.context_before, clip.context_after
        if arm.get("provenance", True):
            row.update({"channel": clip.channel, "speechStyle": list(clip.speech_style),
                        "captionKind": clip.caption_kind, "boundary": clip.boundary_reason})
        else:
            for name in PROVENANCE:
                row.pop(name, None)
    if arm["options"].get("definitionOnly"):
        request.pop("shortGloss", None)
        for sense in request["senses"]:
            sense.pop("glosses", None)
    return article, offered, shown, request


def provider() -> Any:
    """The laptop's `vertex` provider, once writer-faults' guard agrees that it is the pinned project."""
    spec = importlib.util.spec_from_file_location("gcp_guard", HERE.parent / "writer-faults" / "gcp.py")
    guard = importlib.util.module_from_spec(spec)
    sys.modules["gcp_guard"] = guard
    spec.loader.exec_module(guard)
    pin, row = guard.verify(), load_local().find("vertex")
    if row is None or (row.settings or {}).get("project") != pin.project:
        raise SystemExit("the `vertex` provider is not on the pinned project; nothing sent")
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--arm", action="append", required=True)
    parser.add_argument("--model", action="append", choices=list(PRICES))
    parser.add_argument("--split", choices=("work", "test", "few"), default="work")
    parser.add_argument("--repeats", type=int, default=config()["choose"]["repeats"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    settings, known = config()["choose"], arms()
    words = [word for word in read(WORDS)["words"] if word["split"] == args.split]
    clips = clips_of(lines(CANDIDATES))
    todo = []
    for name in args.arm:
        arm, prompt = known[name], prompt_of(known[name])
        mark = digest(prompt, json.dumps(arm, sort_keys=True))[:10]
        for model in args.model or list(PRICES):
            path = RUNS / name / f"{model}.jsonl"
            held = lines(path)
            if any(row["mark"] != mark for row in held):
                raise SystemExit(f"{name} was run with another prompt; give the arm another name")
            has = {(row["word"], row["repeat"]) for row in held}
            todo += [(name, arm, prompt, mark, model, path, word, repeat) for repeat in range(args.repeats)
                     for word in words if (word["key"], repeat) not in has]
    spent = sum(row["usd"] for row in lines(SPEND))
    print(f"{len(todo)} calls to make; ${spent:.2f} of ${settings['max_usd']} spent so far", flush=True)
    if args.dry_run or not todo:
        return 0
    row, lock, state, stop = provider(), threading.Lock(), {"usd": spent, "flying": 0.0}, threading.Event()

    def one(task: tuple) -> None:
        name, arm, prompt, mark, model, path, word, repeat = task
        article, offered, shown, request = request_of(arm, word, clips.get(word["key"], []), repeat)
        text = f"{prompt}\n\n{json.dumps(request, ensure_ascii=False, indent=2)}\n"
        ids = {clip["candidate"]["segment_id"]: clip["id"] for clip in shown}
        numbers = {sense_id(word, sense["number"]): sense["number"] for sense in word["article"]["senses"]}
        for attempt in range(5):
            with lock:
                if stop.is_set() or state["usd"] + state["flying"] + RESERVE[model] > settings["max_usd"]:
                    stop.set()
                    return
                state["flying"] += RESERVE[model]
            usd = 0.0
            try:
                result = call.text(text, row=row, model=model, as_json=True, timeout=call.SHORT_TIMEOUT_SECONDS)
                used = result.answer.spent
                usd = (used.input_tokens * PRICES[model][0] + used.output_tokens * PRICES[model][1]) / 1e6
                append(SPEND, [{"arm": name, "model": model, "word": word["key"], "in": used.input_tokens,
                                "out": used.output_tokens, "usd": round(usd, 6)}])
            except ProviderError as error:
                if error.reason not in TRANSIENT:
                    print(f"  {error.reason}: {error.detail[:200]}", flush=True)
                    stop.set()
                    return
                time.sleep(6 * 2 ** attempt)
                continue
            finally:
                with lock:
                    state["flying"] -= RESERVE[model]
                    state["usd"] += usd
            # What the chain would pass over is counted here, not asked for again.
            wrong, picked, dropped = None, [], 0
            try:
                picked, dropped = parse_reply(result.parsed, article, offered)
            except ValueError as unusable:
                wrong = str(unusable)
            append(path, [{"word": word["key"], "repeat": repeat, "mark": mark, "unusable": wrong, "dropped": dropped,
                           "chosen": [{"meaning": numbers[one.sense_id], "id": ids[one.candidate.segment_id],
                                       "translation": one.translation} for one in picked],
                           "seconds": round(result.answer.seconds, 2), "in": used.input_tokens,
                           "out": used.output_tokens, "usd": round(usd, 6), "reply": result.text}])
            return
        print(f"  {name} {model} {word['key']}: no answer after five tries", flush=True)

    with ThreadPoolExecutor(settings["workers"]) as pool:
        list(pool.map(one, todo))
    print(f"${state['usd']:.2f} spent in all" + ("; stopped early" if stop.is_set() else ""), flush=True)
    return int(stop.is_set())


if __name__ == "__main__":
    raise SystemExit(main())
