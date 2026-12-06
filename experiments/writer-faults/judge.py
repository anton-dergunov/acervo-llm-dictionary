"""The fault judge: Gemini 4 Argon on Vertex, in batch, on the project pinned in `.env` (gcp.py).

    .venv/bin/python experiments/writer-faults/judge.py check
    .venv/bin/python experiments/writer-faults/judge.py lock --budget 60
    .venv/bin/python experiments/writer-faults/judge.py go --name cal-medium --baseline --thinking medium --limit 30
    .venv/bin/python experiments/writer-faults/judge.py go --name dev-r0 --run dev --thinking high
    .venv/bin/python experiments/writer-faults/judge.py spent

One request per output, blind: the judge sees the language, the learner, what was asked, the words
with their senses and the text, never the arm or the model (`rubric.md` is the system instruction).
`go` builds the requests for every output the judgment does not hold yet, estimates them, refuses past
the cap, submits one batch job, waits, and collects. A job that stalls (no request finished for
`--stall-hours`) is collected as far as it got and the rest is asked online. Answers land in
`judged/<name>/faults.jsonl`, keyed by output: `baseline:<input id>` or
`<run>/<arm>/<model>/<input id>--s<n>`.

Spend: every answer's usage is priced and appended to `spend.jsonl` with its project. The lock
(`cap-<project>.json`) holds the budget; headroom is the budget less this project's spend since the
lock, less 1.05 × the estimate of every submitted job not yet collected.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from common import EXP, RUNS, jsonl, lb_script, render, write_jsonl  # noqa: E402

MODEL = "gemini-4-argon"   # the default judge; --judge-model picks another
# USD per 1M tokens: (online in, online out, batch in, batch out); thinking is billed as output, and
# Flex is billed at the batch price. Argon's promotion ended 2026-11-30 and every price doubled
# (task-concept-retrieval's table still shows the promotion's 2/10/1/5); 3.8 Flash's runs to
# 2026-12-31 (task-concept-retrieval's tcr/judge.py, read 2026-11-05).
PRICES = {"gemini-4-argon": (4.00, 20.00, 2.00, 10.00), "gemini-3.8-flash": (0.75, 3.75, 0.375, 1.875),
          # Gemini 3 Pro preview list price (<=200k context), assumed for 3.1; 2.5 Pro is retired on digest.
          "gemini-3.1-pro-preview": (2.00, 12.00, 1.00, 6.00)}
# Flex PayGo: half price, synchronous; offered for 3.x Flash and Pro on the global endpoint, never
# for Argon (task-concept-retrieval docs/argon-experiments.md). Digest's Argon pool stalls in batch
# and refuses online calls with 429, so Flash on Flex is the judge that can actually run there.
FLEX_HEADERS = {"X-Vertex-AI-LLM-Request-Type": "shared", "X-Vertex-AI-LLM-Shared-Request-Type": "flex"}
RUBRIC = HERE / "rubric.md"
JUDGED = HERE / "judged"
SPEND = HERE / "spend.jsonl"
CATEGORIES = ("word_form", "wrong_subject", "missing_argument", "wrong_sense", "calque", "variety", "grammar",
              "story_shape", "ending", "narrator", "title", "frame", "remark_kind", "fact", "contradiction",
              "translation")
_lock = threading.Lock()

ASKED = {
    "story": ("A short illustrated story of {parts} parts, read on a phone, one part per screen. Every "
              "word below must appear, in the sense given, in whatever form the grammar asks. The kind "
              "of story, as the writer was told it: {label}: {brief}"),
    "story-loop": ("An audio lesson. The words are taught in groups; after each group a native speaker "
                   "tells one beat of a single short story that uses that group's words, in their sense. "
                   "A beat is one to three short lines. The guide opens and closes the lesson in the "
                   "learner's language."),
    "radio-lesson": ("An audio lesson. The guide opens it, gives each group of words a title, and closes "
                     "it, in the learner's language. For each word the native speaker says one short "
                     "example sentence (with its translation); after some words the guide adds one "
                     "short remark of a given kind (contrast, register, false_friend, mnemonic, culture, "
                     "joke), listing in `quoted` the target-language words the remark quotes."),
}


# ── what the judge is shown ─────────────────────────────────────────────────


def user_message(entry: dict[str, Any], text: str) -> str:
    v = entry["vocabulary"]
    from acervo.models import locales
    variety = locales.region_name(v["region"]) if v.get("region") else "no particular region"
    lines = [f"Language: {entry['language']['name']} ({entry['language']['code']}); variety: {variety}; "
             f"learner's level: {v.get('level') or 'not given'}."]
    if entry["writer"] == "story":
        s = entry["story"]
        lines.append("What was asked: " + ASKED["story"].format(parts=s["parts"], label=s["label"],
                                                                 brief=" ".join(s["brief"].split())))
        if s.get("guidance"):
            lines.append(f"The learner's own note on what the story should be: {s['guidance']}")
        lines.append("\nThe words (word — gloss — definition of the sense being taught):")
        lines += [f"- {w['headword']} — {w['gloss']} — {w['definition']}" for w in s["words"]]
    else:
        loop = entry["loop"]
        kind = "story-loop" if loop["format"] == "story" else "radio-lesson"
        lines.append(f"The learner's own language: {loop['target_language']['name']}.")
        lines.append("What was asked: " + ASKED[kind])
        lines.append("\nThe words (number. word — gloss — definition of the sense being taught):")
        lines += [f"{i}. {w['source']} — {w['target']} — {w.get('definition', '')}"
                  for i, w in enumerate(loop["items"])]
    lines += ["\nThe text:\n", text]
    return "\n".join(lines)


def output_of(entry: dict[str, Any], record: dict[str, Any]) -> dict[str, Any] | None:
    """The parsed output of one generated record, or None when it was unusable (not judged)."""
    if not record["check"]["usable"]:
        return None
    if entry["writer"] == "story":
        return json.loads(record["text"])
    return lb_script._object(record["text"])


def targets(args: argparse.Namespace) -> list[tuple[str, dict[str, Any], str]]:
    """(key, entry, text) for every output this judgment covers."""
    entries = {e["id"]: e for e in jsonl(EXP / "inputs.jsonl")}
    out = []
    if args.baseline:
        for row in jsonl(EXP / "baseline.jsonl"):
            out.append((f"baseline:{row['id']}", entries[row["id"]], row["text"]))
    if args.run:
        for path in sorted((RUNS / args.run).rglob("*--s*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            if args.arm and record["arm"] not in args.arm:
                continue
            if args.model and record["model"] not in args.model:
                continue
            if args.split and record["split"] not in args.split:
                continue
            entry = entries[record["input"]]
            output = output_of(entry, record)
            if output is None:
                continue
            key = f"{args.run}/{record['arm']}/{record['model']}/{record['input']}--s{record['sample']}"
            out.append((key, entry, render(entry, output)))
    if args.only:
        out = [t for t in out if any(t[0].endswith(one) or one in t[0] for one in args.only)]
    random.Random(args.seed or args.name).shuffle(out)
    return out[: args.limit] if args.limit else out


# ── spend ───────────────────────────────────────────────────────────────────


def usd(usage: dict[str, int], batch: bool, model: str = MODEL) -> float:
    price = PRICES[model]
    inp, out = (price[2], price[3]) if batch else (price[0], price[1])
    return (usage.get("prompt", 0) * inp + (usage.get("output", 0) + usage.get("thoughts", 0)) * out) / 1e6


def log_spend(project: str, what: str, usage: dict[str, int], batch: bool, model: str = MODEL) -> float:
    cost = usd(usage, batch, model)
    with _lock, SPEND.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                 "project": project, "what": what, "model": model, "batch": batch,
                                 "usd": round(cost, 6), **usage}) + "\n")
    return cost


def lock_path(project: str) -> Path:
    return HERE / f"cap-{project}.json"


def headroom(project: str) -> float:
    path = lock_path(project)
    if not path.exists():
        raise SystemExit(f"no {path.name}: run `judge.py lock --budget <usd>` first")
    lock = json.loads(path.read_text())
    spent = sum(r["usd"] for r in jsonl(SPEND) if r.get("project") == project and r["ts"] >= lock["set"])
    pending = 0.0
    for state in JUDGED.glob("*/batch*/state.json"):
        meta = json.loads(state.read_text())
        if meta.get("job") and not meta.get("collected"):
            pending += 1.05 * meta.get("estimate", 0.0)
    return lock["budget"] - spent - pending


# ── answers ─────────────────────────────────────────────────────────────────


def unfence(text: str) -> str:
    """A reply without the ```json fence some models put around it."""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    return text


def parse_answer(text: str) -> list[dict[str, Any]] | None:
    """The faults in a reply, or None when the reply is not the object asked for."""
    text = unfence(text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    faults = data.get("faults") if isinstance(data, dict) else None
    if not isinstance(faults, list):
        return None
    clean = []
    for fault in faults:
        if not isinstance(fault, dict):
            return None
        category = str(fault.get("category") or "")
        if category not in CATEGORIES and not category.startswith("new:"):
            category = f"new:{category}"
        clean.append({"category": category, "severity": fault.get("severity"), "quote": str(fault.get("quote") or ""),
                      "why": str(fault.get("why") or ""), "fix": str(fault.get("fix") or "")})
    return clean


class Judgment:
    def __init__(self, name: str) -> None:
        self.dir = JUDGED / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.name = name

    @property
    def faults_path(self) -> Path:
        return self.dir / "faults.jsonl"

    def answers(self) -> dict[str, dict[str, Any]]:
        return {row["key"]: row for row in jsonl(self.faults_path)}

    def store(self, rows: list[dict[str, Any]]) -> None:
        with _lock:
            held = self.answers()
            held.update({row["key"]: row for row in rows})
            write_jsonl(self.faults_path, list(held.values()))

    def settings(self, model: str, thinking: str) -> None:
        """A judgment keeps one model, rubric and thinking level, or it is two judgments."""
        path = self.dir / "manifest.json"
        want = {"model": model, "thinking": thinking, "rubric": RUBRIC.read_text(encoding="utf-8")}
        if path.exists():
            have = json.loads(path.read_text())
            if have != want:
                raise SystemExit(f"{self.name} was judged with another rubric or settings; use a new --name")
        else:
            path.write_text(json.dumps(want, ensure_ascii=False, indent=1) + "\n")


def estimate(todo: list[tuple[str, dict[str, Any], str]], thinking: str, model: str) -> float:
    import vertex_batch
    system = RUBRIC.read_text(encoding="utf-8")
    probe = todo[:: max(1, len(todo) // 6)][:6]
    counted = [vertex_batch.client().models.count_tokens(model=model, contents=system + "\n\n" + user_message(e, t)
                                                         ).total_tokens for _, e, t in probe]
    per_char = sum(counted) / sum(len(system) + len(user_message(e, t)) for _, e, t in probe)
    prompt = sum((len(system) + len(user_message(e, t))) * per_char for _, e, t in todo)
    measured = [r for r in jsonl(SPEND) if r.get("thinking") == thinking and r["model"] == model]
    out_each = (sum(r["output"] + r["thoughts"] for r in measured) / len(measured) * 1.3) if measured else \
        (6000.0 if thinking == "high" else 2000.0)
    return usd({"prompt": int(prompt), "output": int(out_each * len(todo))}, batch=True, model=model)


def cmd_go(args: argparse.Namespace) -> int:
    import gcp
    import vertex_batch
    pin = gcp.verify()
    judgment = Judgment(args.name)
    judgment.settings(args.judge_model, args.thinking)
    system = RUBRIC.read_text(encoding="utf-8")
    held = judgment.answers()
    todo = [t for t in targets(args) if t[0] not in held]
    print(f"{args.name}: {len(todo)} outputs to judge ({len(held)} judged already)", flush=True)
    if not todo:
        return 0
    cost = estimate(todo, args.thinking, args.judge_model)
    room = headroom(pin.project)
    print(f"estimate ${cost:.2f} in batch; headroom ${room:.2f}", flush=True)
    if cost > room:
        raise SystemExit("that crosses the cap; nothing was sent")
    if args.flex or args.online:
        return online(judgment, todo, args, pin.project)

    number = len(list(judgment.dir.glob("batch*"))) + 1
    run = vertex_batch.Run(judgment.dir / f"batch{number}", f"{args.name}-b{number}", args.judge_model)
    with run.input.open("w", encoding="utf-8") as handle:
        for key, entry, text in todo:
            request = vertex_batch.request_json(system, user_message(entry, text), args.thinking)
            handle.write(json.dumps({"key": key, "request": request}, ensure_ascii=False) + "\n")
    run.submit()
    state = run.state()
    state.update(estimate=round(cost, 4), keys=len(todo))
    run.save_state(state)
    job = run.wait(args.poll, args.stall_hours)
    collect(judgment, run, job, pin.project, args.thinking, args.judge_model)
    left = [t for t in todo if t[0] not in judgment.answers()]
    if left and (job is None or args.online_rest):
        print(f"{len(left)} outputs left after the batch: asking them online", flush=True)
        return online(judgment, left, args, pin.project)
    if left:
        print(f"{len(left)} outputs have no answer; run `go` again (or with --online)", flush=True)
    return 0


def collect(judgment: Judgment, run, job, project: str, thinking: str, model: str) -> None:
    import vertex_batch
    missing_ok = job is None or not vertex_batch.succeeded(job)
    got, bad, cost, rows = 0, 0, 0.0, []
    held = judgment.answers()
    for record in run.download(missing_ok=missing_ok):
        key = record.get("key")
        response = record.get("response") or {}
        if not key or key in held:
            continue
        usage = vertex_batch.usage_of(response) if response else {}
        if usage:
            cost += log_spend(project, f"batch:{judgment.name}", {**usage, "thinking": thinking}, batch=True,
                              model=model)
        text = vertex_batch.response_text(response)
        faults = parse_answer(text)
        if faults is None:
            bad += 1
            continue
        rows.append({"key": key, "faults": faults, "usage": usage, "via": "batch", "raw": text})
        got += 1
    judgment.store(rows)
    state = run.state()
    state["collected"] = True
    run.save_state(state)
    vertex_batch.log(f"{judgment.name}: {got} answers, {bad} unreadable; ${cost:.2f}")


def online(judgment: Judgment, todo: list[tuple[str, dict[str, Any], str]], args: argparse.Namespace,
           project: str) -> int:
    """Synchronous calls: Flex (half price; Flash or Pro only) with --flex, else plain online."""
    from google import genai
    from google.genai import types
    import gcp
    pin = gcp.verify()
    model, flex = args.judge_model, args.flex
    if flex and model == "gemini-4-argon":
        raise SystemExit("Flex is not offered for Argon")
    client = genai.Client(vertexai=True, project=pin.project, credentials=pin.credentials, location="global",
                          http_options=types.HttpOptions(timeout=1_200_000, headers=FLEX_HEADERS if flex else None))
    system = RUBRIC.read_text(encoding="utf-8")
    config = types.GenerateContentConfig(system_instruction=system, temperature=1.0,
                                         response_mime_type="application/json",
                                         thinking_config=types.ThinkingConfig(thinking_level=args.thinking.upper()))
    route = "flex" if flex else "online"

    def one(task: tuple[str, dict[str, Any], str]) -> None:
        key, entry, text = task
        for attempt in range(args.attempts):
            try:
                response = client.models.generate_content(model=model, contents=user_message(entry, text), config=config)
                break
            except Exception as error:  # noqa: BLE001 - 429/5xx: wait and ask again
                if getattr(error, "code", None) not in (429, 500, 503, 504):
                    print(f"  {key}: {str(error)[:200]}", flush=True)
                    return
                time.sleep(min(600, 15 * 2 ** attempt))
        else:
            print(f"  {key}: no answer after {args.attempts} attempts", flush=True)
            return
        meta = response.usage_metadata
        usage = {"prompt": meta.prompt_token_count or 0, "output": meta.candidates_token_count or 0,
                 "thoughts": meta.thoughts_token_count or 0, "cached": meta.cached_content_token_count or 0}
        # Flex is billed at the batch price; logged before the check, since it is billed either way.
        log_spend(project, f"{route}:{judgment.name}", {**usage, "thinking": args.thinking}, batch=flex, model=model)
        if flex and "FLEX" not in str(meta.traffic_type):
            print(f"  {key}: not served by Flex ({meta.traffic_type}); stopping", flush=True)
            raise SystemExit(1)
        faults = parse_answer(response.text or "")
        if faults is not None:
            judgment.store([{"key": key, "faults": faults, "usage": usage, "via": route, "raw": response.text}])

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(one, todo))
    print(f"{judgment.name}: {len(judgment.answers())} answers held", flush=True)
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    import gcp
    import vertex_batch
    pin = gcp.verify()
    tokens = vertex_batch.client().models.count_tokens(model=MODEL, contents="ping").total_tokens
    room = headroom(pin.project) if lock_path(pin.project).exists() else None
    print(f"account : the pinned one (tokeninfo agrees)\nproject : {pin.project} (number {pin.number})\n"
          f"gcloud  : {pin.gcloud_config}\nbucket  : gs://{pin.bucket}\nmodel   : {MODEL} answers count_tokens ({tokens})\n"
          f"headroom: {'no lock yet' if room is None else f'${room:.2f}'}")
    return 0


def cmd_lock(args: argparse.Namespace) -> int:
    import gcp
    pin = gcp.verify()
    path = lock_path(pin.project)
    if path.exists():
        raise SystemExit(f"{path.name} exists: {path.read_text().strip()}")
    path.write_text(json.dumps({"project": pin.project, "budget": args.budget,
                                "set": datetime.now(timezone.utc).isoformat(timespec="seconds")}, indent=1) + "\n")
    print(f"lock -> {path.name}: ${args.budget} on {pin.project}")
    return 0


def cmd_spent(args: argparse.Namespace) -> int:
    rows = jsonl(SPEND)
    by: dict[str, float] = {}
    for r in rows:
        by[r["what"]] = by.get(r["what"], 0.0) + r["usd"]
    for what, cost in sorted(by.items()):
        print(f"{what:40} ${cost:.2f}")
    print(f"{'total':40} ${sum(by.values()):.2f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    sub.add_parser("spent")
    lock = sub.add_parser("lock")
    lock.add_argument("--budget", type=float, required=True)
    go = sub.add_parser("go")
    go.add_argument("--name", required=True)
    go.add_argument("--baseline", action="store_true", help="the reviewed showcase outputs")
    go.add_argument("--run", help="a generation run under runs/")
    go.add_argument("--arm", action="append")
    go.add_argument("--model", action="append")
    go.add_argument("--split", action="append")
    go.add_argument("--only", action="append")
    go.add_argument("--limit", type=int)
    go.add_argument("--seed", help="which outputs --limit keeps (default: the judgment's name)")
    go.add_argument("--thinking", choices=("low", "medium", "high"), default="high")
    go.add_argument("--judge-model", choices=tuple(PRICES), default=MODEL)
    go.add_argument("--flex", action="store_true", help="ask through Flex (half price; not Argon)")
    go.add_argument("--attempts", type=int, default=6, help="tries per request on 429/5xx, waits doubling")
    go.add_argument("--online", action="store_true", help="ask online, not in batch")
    go.add_argument("--online-rest", action="store_true", help="ask online what the batch left")
    go.add_argument("--workers", type=int, default=4)
    go.add_argument("--poll", type=int, default=60)
    go.add_argument("--stall-hours", type=float, default=2.0)
    go.add_argument("--rubric", default="rubric.md", help="the system instruction, a file beside this script")
    args = parser.parse_args(argv)
    if getattr(args, "rubric", None):
        global RUBRIC
        RUBRIC = HERE / args.rubric
    return {"check": cmd_check, "lock": cmd_lock, "go": cmd_go, "spent": cmd_spent}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
