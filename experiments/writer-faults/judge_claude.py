"""The fault judge on Claude, through `claude -p` on the owner's subscription (no API key, no Vertex).

    .venv/bin/python experiments/writer-faults/judge_claude.py --name cal-sonnet --baseline --only-one-per-language
    .venv/bin/python experiments/writer-faults/judge_claude.py --name final-sonnet --run final --split heldout-b

The same judge as `judge.py`: one request per output, blind (the language, the learner, what was
asked, the words with their senses, the text; never the arm or the generator), the rubric as the
system prompt, answers in `judged/<name>/faults.jsonl` under the same keys, so `compare.py`,
`calibrate.py` and `by_language.py` read them unchanged.

Each request is a bare `claude -p`, run from an empty directory: the rubric replaces Claude Code's
system prompt, and no tools, settings, CLAUDE.md, memory, skills or MCP servers are loaded
(`--setting-sources ""`, `--strict-mcp-config`, `--disable-slash-commands`). A request of the
smoke check costs about 900 input tokens beyond its own text, which is how that was checked. The
pattern is agentic-paper-library's `experiments/skill-models/common.py`.

A run is resumable: only outputs the judgment does not hold are asked. `total_cost_usd` is what the
request would cost at list price, logged for the record; the subscription is not billed per request.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import judge  # noqa: E402
from judge import Judgment, parse_answer, targets, user_message  # noqa: E402

MODEL = "claude-sonnet-5-5"


def ask(system: str, prompt: str, model: str, effort: str | None) -> tuple[str, dict]:
    """One request with no tools and nothing of the laptop's configuration. Raises on failure."""
    command = ["claude", "-p", "--model", model, "--tools", "", "--system-prompt", system,
               "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
               "--no-session-persistence", "--output-format", "json"]
    if effort:
        command += ["--effort", effort]
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(command, input=prompt, capture_output=True, text=True, cwd=empty, timeout=900)
    try:
        reply = json.loads(done.stdout)
    except ValueError:
        raise RuntimeError((done.stderr or done.stdout or "no output").strip()[:300]) from None
    if reply.get("is_error") or not reply.get("result"):
        raise RuntimeError(str(reply.get("result") or reply.get("subtype") or "no reply")[:300])
    usage = reply.get("usage", {})
    return reply["result"], {
        "input": sum(usage.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                    "cache_read_input_tokens")),
        "output": usage.get("output_tokens", 0),
        "thinking": (usage.get("output_tokens_details") or {}).get("thinking_tokens", 0),
        "list_usd": reply.get("total_cost_usd")}


def is_story(text: str) -> bool | None:
    """The reply's `is_story` verdict, when it gave one."""
    try:
        data = json.loads(judge.unfence(text))
    except (json.JSONDecodeError, ValueError):
        return None
    value = data.get("is_story") if isinstance(data, dict) else None
    return value if isinstance(value, bool) else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True)
    parser.add_argument("--baseline", action="store_true", help="the reviewed showcase outputs")
    parser.add_argument("--only-one-per-language", action="store_true",
                        help="with --baseline: the first reviewed output of each language (a small calibration)")
    parser.add_argument("--run")
    parser.add_argument("--arm", action="append")
    parser.add_argument("--model", action="append", help="generation model(s) to judge")
    parser.add_argument("--split", action="append")
    parser.add_argument("--only", action="append")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--seed")
    parser.add_argument("--rubric", default="rubric-v3.md")
    parser.add_argument("--judge-model", default=MODEL)
    parser.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    judge.RUBRIC = HERE / args.rubric
    system = judge.RUBRIC.read_text(encoding="utf-8")
    todo = targets(args)
    if args.only_one_per_language:
        # One output a language, a story and a loop in turn (languages in alphabetical order).
        by_language: dict[str, list] = {}
        for task in sorted(todo, key=lambda t: t[0]):
            by_language.setdefault(task[0].split(":", 1)[-1].split("/", 1)[0], []).append(task)
        todo = []
        for index, (_, tasks) in enumerate(sorted(by_language.items())):
            want = "story" if index % 2 == 0 else "loop"
            todo.append(next((t for t in tasks if t[1]["writer"] == want), tasks[0]))
    judgment = Judgment(args.name)
    judgment.settings(args.judge_model, args.effort or "default")
    held = judgment.answers()
    todo = [t for t in todo if t[0] not in held]
    print(f"{args.name}: {len(held)} held, {len(todo)} to ask ({args.judge_model}, effort {args.effort or 'default'})",
          flush=True)
    if args.dry_run or not todo:
        return 0

    def one(task) -> None:
        key, entry, text = task
        for attempt in range(args.attempts):
            started = time.time()
            try:
                answer, usage = ask(system, user_message(entry, text), args.judge_model, args.effort)
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                print(f"  {key}: {str(error)[:200]}", flush=True)
                time.sleep(30 * (attempt + 1))
                continue
            faults = parse_answer(answer)
            if faults is None:
                print(f"  {key}: not the object asked for (attempt {attempt + 1})", flush=True)
                continue
            judgment.store([{"key": key, "faults": faults, "is_story": is_story(answer), "usage": usage,
                             "seconds": round(time.time() - started, 1), "via": "claude-p", "raw": answer}])
            print(f"  {key}: {len(faults)} faults ({usage['input']} in, {usage['output']} out)", flush=True)
            return
        print(f"  {key}: no answer after {args.attempts} attempts", flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(one, todo))
    answers = judgment.answers()
    spent = sum((r.get("usage") or {}).get("list_usd") or 0 for r in answers.values() if r.get("via") == "claude-p")
    print(f"{args.name}: {len(answers)} answers held; list-price equivalent ${spent:.2f} (subscription)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
