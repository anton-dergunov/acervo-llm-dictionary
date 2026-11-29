"""Ask one model, one arm's requests, and write each answer as it lands; a second run carries on.

    STARTER_GEMINI_KEYS=… .venv/bin/python experiments/dictionary-evidence/run.py --model gemini-3.1-flash-lite --max-calls 600
    .venv/bin/python experiments/dictionary-evidence/run.py --model gemini-3.8-flash --cap-usd 15
    … --arm 3 --set trap --dry-run      # print one complete request per arm, ask nothing

Free models go through the builder's `Caller` with the one model pinned, so a spent lane stops the run
rather than falling to the other. Vertex models are asked one at a time a thread and stop at `--cap-usd`,
and when the projection after ten calls is over it.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from evidence import ARMS, RESULTS, SETS, jsonl, parts
import build

from acervo.models import call
from acervo.models.errors import ProviderError
from acervo.models.local import load_local
from acervo.services.models import Demoted, Unusable

FREE = ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite")
PAID = ("gemini-3.8-flash", "gemini-3.1-pro-preview")
#: What each model is asked, and arm 1's share: the corrupted sets are the same words as `trap` and `neutral`.
PLAN = {m: {"trap": 37, "corrupted": 37, "corrupted-neutral": 76, "fragment": 40, "gain": 95, "neutral": 200} for m in FREE}
PLAN["gemini-3.8-flash"] = {**PLAN[FREE[0]], "fragment": 20, "neutral": 100}
PLAN["gemini-3.1-pro-preview"] = {"trap": 37, "corrupted": 37, "gain": 95}
ONCE = {"trap", "gain", "neutral", "fragment"}       # arm 1 has no corrupted version of a word
ANSWERS = RESULTS / "answers.jsonl"


def requests(model: str, arms: list[int], only: str | None) -> list[dict]:
    vocabularies, topic_names = build.load_vocabularies()
    by_id = {v["id"]: v for v in vocabularies}
    topics = [{"name": name} for name in topic_names.values()]
    out = []
    for arm in arms:
        for name, size in PLAN[model].items():
            if (only and name != only) or (arm == 1 and name not in ONCE):
                continue
            for item in jsonl(SETS / f"{name}.jsonl")[:size]:
                entries = item.get("entries") or []
                system, user, check = parts(arm, (item["vocabulary"], item["key"]), by_id[item["vocabulary"]], topics, entries)
                if arm in (2, 3, 4):
                    assert ("a community dictionary" in system) == (arm > 2) and "Transcriptions a dictionary" not in system
                    assert ("ipaUnaided" in system) == (arm == 4)
                out.append({"arm": arm, "set": name, "vocabulary": item["vocabulary"], "key": item["key"], "system": system,
                            "user": user, "check": check, "headword": item["headword"]})
    return out


def done(model: str) -> set:
    return {(a["arm"], a["set"], a["vocabulary"], a["key"]) for a in jsonl(ANSWERS) if a["model"] == model}


LOCK = threading.Lock()


def store(model: str, r: dict, reply, seconds: float, cost: float | None, tokens, route: str = "aistudio", into=None) -> dict:
    parsed, text = reply.parsed, reply.text
    row = {"model": model, "arm": r["arm"], "set": r["set"], "vocabulary": r["vocabulary"], "key": r["key"],
           "seconds": round(seconds, 2), "costUsd": cost, "in": tokens[0], "out": tokens[1], "route": route}
    if not isinstance(parsed, dict):
        row["outcome"] = "unparsed"
    else:
        for field in ("ipa", "ipaUnaided", "gender", "reading", "pos"):
            row[field] = parsed.get(field) if isinstance(parsed.get(field), str) else None
        row["senses"] = len([s for s in parsed.get("senses") or [] if isinstance(s, dict)])
        row["notes"] = len(parsed.get("notes") or [])
        try:
            r["check"](parsed)
            row["outcome"] = "passed"
        except Demoted as doubt:
            row["outcome"], row["why"] = "demoted", str(doubt)[:160]
        except Unusable as refusal:
            row["outcome"], row["why"] = "unusable", str(refusal)[:160]
    with LOCK:
        ANSWERS.parent.mkdir(parents=True, exist_ok=True)
        with (into or ANSWERS).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        raw = RESULTS / "raw" / f"{model}.jsonl"
        raw.parent.mkdir(parents=True, exist_ok=True)
        with raw.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({k: row[k] for k in ("arm", "set", "vocabulary", "key")} | {"text": text}, ensure_ascii=False) + "\n")
    return row


def run_free(model: str, todo: list[dict], max_calls: int | None) -> None:
    build.MODELS = (model,)
    keys = build.keys_for(None, fallback=False)
    allowance = build.Allowance(RESULTS / "spent.json", [k.lane(model) for k in keys])
    caller = build.Caller(keys=keys, allowance=allowance, log=RESULTS / "calls.jsonl", max_calls=max_calls)
    if not caller.any_open():
        raise SystemExit(f"every key's {model} is spent for today")

    def one(r: dict) -> None:
        if caller.stopped.is_set():
            return
        try:
            asked = caller.ask(r["system"], r["user"], step="evidence", vocabulary=r["vocabulary"], item=r["headword"])
        except (build.DayOver, build.Broken):
            caller.stopped.set()
            return
        except (build.NoModel, build.Failed):
            return                      # asked again by the next run
        assert asked.model == model
        caller.succeeded()
        store(model, r, asked, asked.seconds, asked.cost, asked.tokens)

    with ThreadPoolExecutor(max_workers=build.WORKERS_PER_KEY * min(build.PARALLEL_KEYS, len(keys))) as pool:
        list(pool.map(one, todo))
    print(f"{model}: {caller.calls} calls made, {caller.failures} failures in a row at the end")


def run_paid(model: str, todo: list[dict], cap: float, workers: int, max_calls: int | None, into=ANSWERS) -> None:
    row = load_local().find("vertex")
    # A free model's AI Studio answers carry a list price nobody paid; only Vertex answers count to its cap.
    paid = lambda: [a for f in {ANSWERS, into} for a in jsonl(f) if a["model"] == model
                    and (model in PAID or a.get("route") == "vertex")]
    spent = sum(a["costUsd"] or 0 for a in paid())
    state = {"spent": spent, "calls": 0, "started": False}
    stop = threading.Event()

    def one(r: dict) -> None:
        if stop.is_set():
            return
        with LOCK:
            if state["spent"] >= cap or (max_calls is not None and state["calls"] >= max_calls):
                stop.set()
                return
            state["calls"] += 1
        result = None
        for attempt in range(8):
            if stop.is_set():
                return
            started = time.monotonic()
            try:
                result = call.text(r["user"], row=row, model=model, system=r["system"], as_json=True, timeout=build.TIMEOUT)
                break
            except ProviderError as error:
                if error.reason != "rate_limited":
                    print(f"  {r['vocabulary']} {r['headword']}: {error.reason}", flush=True)
                    return
                # A throttle is waited out; the request is the same, and nothing is billed for a refusal.
                stop.wait(min(60.0, 10.0 * (attempt + 1)))
        if result is None:
            print(f"  {r['vocabulary']} {r['headword']}: still throttled, left for a later run", flush=True)
            return
        spent_on = result.answer.spent
        cost = result.answer.cost_usd
        with LOCK:
            state["spent"] += cost or 0
        store(model, r, result, time.monotonic() - started, cost, (spent_on.input_tokens, spent_on.output_tokens), "vertex", into)
        with LOCK:
            n = state["calls"]
            mean = state["spent"] / max(len(paid()), 1)
            if n == 10 and spent + mean * len(todo) > cap:
                print(f"projected ${spent + mean * len(todo):.2f} is over the cap ${cap:.2f}: stopping", flush=True)
                stop.set()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, todo))
    print(f"{model}: {state['calls']} calls, ${state['spent']:.2f} so far")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=FREE + PAID)
    parser.add_argument("--arm", type=int, choices=(1, 2, 3, 4), action="append")
    parser.add_argument("--set")
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--cap-usd", type=float, default=0.0)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--vertex", action="store_true", help="ask a Flash-Lite through Vertex instead of the free keys")
    parser.add_argument("--route-check", action="store_true",
                        help="re-ask what AI Studio already answered, into results/route-check.jsonl, to compare the two routes")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    arms = args.arm or [1, 2, 3, 4]
    todo = [r for r in requests(args.model, arms, args.set) if args.dry_run or
            (r["arm"], r["set"], r["vocabulary"], r["key"]) not in done(args.model)]
    print(f"{args.model}: {len(todo)} requests to ask" +
          "".join(f"; arm {a}: {sum(r['arm'] == a for r in todo)}" for a in arms))
    if args.dry_run:
        for arm in arms:
            r = next(r for r in todo if r["arm"] == arm and r["set"] == ("trap" if args.set is None else args.set))
            print(f"\n════ arm {arm}: {r['vocabulary']} {r['headword']} ({r['set']}) ════\n{r['user']}")
        return
    if args.route_check:
        into = RESULTS / "route-check.jsonl"
        had = {(a["arm"], a["set"], a["vocabulary"], a["key"]) for a in jsonl(into)}
        again = [r for r in requests(args.model, arms, args.set) if (r["arm"], r["set"], r["vocabulary"], r["key"]) not in had]
        run_paid(args.model, again, args.cap_usd, args.workers, args.max_calls, into)
    elif args.model in FREE and not args.vertex:
        run_free(args.model, todo, args.max_calls)
    else:
        run_paid(args.model, todo, args.cap_usd, args.workers, args.max_calls)


if __name__ == "__main__":
    main()
