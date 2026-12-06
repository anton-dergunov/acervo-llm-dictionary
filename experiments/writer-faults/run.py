"""Ask the writers: one output per (arm, model, input, sample), on the free key.

    .venv/bin/python experiments/writer-faults/run.py --run r0 --arm baseline --split dev \
        --model gemini-3.5-flash-lite --samples 2

Each call is the production call: a story is `call.text(prompt, as_json=True, params=WRITE_PARAMS)`
(`stories/write.StoryWriter.write`), a loop's writer is a plain-text call with no parameters
(`services/models.llm_text`). One model is asked at a time, never a chain, so an answer is credited to
the model that wrote it. Calls go through the starter builder's `Caller`
(`scripts/starter/build.py`): it paces the free key, notices a per-day 429 and remembers a spent model
until Google's midnight; a later run carries on where this one stopped, asking only for what is
missing.

With `--provider vertex` the call goes instead through the laptop's `vertex` provider row
(`providers.local.json`), on the Google Cloud project `.env` pins (`gcp.py`), to models the free key
does not serve (Flash, Pro). It is the same production call, one attempt or a retry on 429/5xx, and
each reply is priced at the online list price (`judge.PRICES`) into `spend.jsonl` as `generate:<run>`.
It stops before a call once this kind of spend reaches `--budget` (USD, default 20).

Output: `runs/<run>/<arm>/<model>/<input id>--s<n>.json`, holding the raw reply and the production
contract's verdict (`usable`: the reply parses and holds its shape; for a story also how many words it
failed to use).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "scripts" / "starter"))

from common import RUNS, check_loop, check_story, jsonl, prompt_for  # noqa: E402

import build  # noqa: E402
from acervo.models import call  # noqa: E402
from acervo.stories.write import WRITE_PARAMS  # noqa: E402

INPUTS = HERE / "inputs.jsonl"
_mode = threading.local()


def send(user: str, *, row, model, system=None, as_json=True, timeout=None):
    """The Caller's send, made into the production call for the writer being asked."""
    if _mode.writer == "story":
        return call.text(user, row=row, model=model, as_json=True, params=WRITE_PARAMS, timeout=timeout)
    return call.text(user, row=row, model=model, timeout=timeout)


def path_for(run: str, arm: str, model: str, input_id: str, sample: int) -> Path:
    return RUNS / run / arm / model / f"{input_id.replace('/', '__')}--s{sample}.json"


def save(run: str, arm: str, entry: dict[str, Any], sample: int, prompt: str, model: str, seconds: float,
         tokens, parsed, text: str) -> None:
    check = check_story(entry, parsed) if entry["writer"] == "story" else check_loop(entry, text)
    out = path_for(run, arm, model, entry["id"], sample)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "input": entry["id"], "split": entry["split"], "writer": entry["writer"], "arm": arm,
        "model": model, "sample": sample,
        "prompt": hashlib.sha256(prompt.encode()).hexdigest()[:16],
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "seconds": seconds,
        "tokens": list(tokens), "check": check, "text": text,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    flag = "ok" if check["usable"] else f"UNUSABLE: {check['error'][:100]}"
    print(f"  {entry['id']} s{sample} ({arm}, {model}): {flag}", flush=True)


def generation_spend() -> float:
    import judge
    return sum(r["usd"] for r in jsonl(judge.SPEND) if r["what"].startswith("generate:")) \
        if judge.SPEND.exists() else 0.0


def vertex(args: argparse.Namespace, todo, prompts) -> int:
    """The production call through the laptop's `vertex` row, on the project `.env` pins."""
    import gcp
    import judge
    from acervo.models.errors import TRANSIENT, ProviderError
    from acervo.models.local import load_local
    pin = gcp.verify()
    row = load_local().find("vertex")
    if row is None:
        raise SystemExit("providers.local.json has no `vertex` row")
    project = (row.settings or {}).get("project")
    if project != pin.project:
        raise SystemExit(f"the vertex row's project ({project}) is not the pinned one ({pin.project}); nothing sent")
    unpriced = sorted({m for m in args.model if m not in judge.PRICES})
    if unpriced:
        raise SystemExit(f"no price for {', '.join(unpriced)} in judge.PRICES; nothing sent")
    stop = threading.Event()

    def one(task: tuple[str, str, dict[str, Any], int]) -> None:
        arm, model, entry, sample = task
        if stop.is_set():
            return
        if generation_spend() >= args.budget:
            print(f"generation spend reached ${args.budget:.2f}; stopping", flush=True)
            stop.set()
            return
        prompt = prompts[(arm, entry["id"])]
        _mode.writer = entry["writer"]
        result = None
        for attempt in range(4):
            try:
                result = send(prompt, row=row, model=model, timeout=600)
                break
            except ProviderError as error:
                if error.reason not in TRANSIENT:
                    print(f"  {entry['id']} s{sample} ({arm}, {model}): refused ({error.reason}): "
                          f"{error.detail[:200]}", flush=True)
                    return
                time.sleep(20 * 2 ** attempt)
        if result is None:
            print(f"  {entry['id']} s{sample} ({arm}, {model}): no answer after 4 attempts", flush=True)
            return
        spent = result.answer.spent
        judge.log_spend(pin.project, f"generate:{args.run}",
                        {"prompt": spent.input_tokens, "output": spent.output_tokens}, batch=False, model=model)
        save(args.run, arm, entry, sample, prompt, model, round(result.answer.seconds, 2),
             (spent.input_tokens, spent.output_tokens), result.parsed, result.text)

    print(f"generation spend so far ${generation_spend():.2f} of ${args.budget:.2f}", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(one, todo))
    print(f"generation spend now ${generation_spend():.2f}", flush=True)
    left = sum(not path_for(args.run, a, m, e["id"], s).exists() for a, m, e, s in todo)
    print(f"{left} outputs still missing" if left else "all outputs written")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", required=True)
    parser.add_argument("--arm", action="append", required=True)
    parser.add_argument("--split", action="append", required=True)
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--samples", type=int, default=2)
    parser.add_argument("--writer", choices=("story", "loop"))
    parser.add_argument("--only", action="append", help="input ids")
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--dry-run", action="store_true", help="build the prompts and count the calls")
    parser.add_argument("--provider", choices=("free-key", "vertex"), default="free-key")
    parser.add_argument("--budget", type=float, default=20.0, help="with vertex: USD of generation spend, all runs")
    parser.add_argument("--workers", type=int, default=4, help="with vertex: calls at once")
    args = parser.parse_args(argv)

    entries = [e for e in jsonl(INPUTS) if e["split"] in args.split
               and (not args.writer or e["writer"] == args.writer) and (not args.only or e["id"] in args.only)]
    todo = [(arm, model, entry, sample) for model in args.model for sample in range(args.samples)
            for arm in args.arm for entry in entries
            if not path_for(args.run, arm, model, entry["id"], sample).exists()]
    prompts = {(arm, e["id"]): prompt_for(e, arm) for arm in args.arm for e in entries}
    print(f"{len(entries)} inputs, {len(todo)} calls to make", flush=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    if args.dry_run or not todo:
        return 0
    if args.provider == "vertex":
        return vertex(args, todo, prompts)

    for model in args.model:
        build.MODELS = (model,)
        keys = build.keys_for(None, fallback=False)
        allowance = build.Allowance(RUNS / "spent.json", [k.lane(model) for k in keys])
        caller = build.Caller(keys=keys, allowance=allowance, log=RUNS / "calls.jsonl",
                              max_calls=args.max_calls, send=send)
        if not caller.any_open():
            print(f"{model} is spent for today on every key; run again after Google's midnight reset")
            continue
        mine = [t for t in todo if t[1] == model]

        def one(task: tuple[str, str, dict[str, Any], int]) -> None:
            arm, _, entry, sample = task
            if caller.stopped.is_set():
                return
            prompt = prompts[(arm, entry["id"])]
            _mode.writer = entry["writer"]
            try:
                asked = caller.ask("", prompt, step=f"{args.run}:{arm}", vocabulary=entry["starter"],
                                   item=f"{entry['id']}--s{sample}")
            except (build.DayOver, build.Broken):
                caller.stopped.set()
                return
            except (build.NoModel, build.Failed) as error:
                print(f"  {entry['id']} s{sample} ({arm}): no answer ({getattr(error, 'reason', '')})", flush=True)
                return
            caller.succeeded()
            save(args.run, arm, entry, sample, prompt, asked.model, asked.seconds, asked.tokens,
                 asked.parsed, asked.text)

        workers = build.WORKERS_PER_KEY * min(build.PARALLEL_KEYS, len(keys))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(one, mine))
        print(f"{model}: {caller.calls} calls", flush=True)
    left = sum(not path_for(args.run, a, m, e["id"], s).exists() for a, m, e, s in todo)
    print(f"{left} outputs still missing" if left else "all outputs written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
