"""The article test: serious mistakes a model, with a prompt, makes in 200 fixed words.

    P=.venv/bin/python; B=experiments/article-benchmark/bench.py
    $P $B run --name new-notes --model gemini-3.5-flash-lite --prompt /path/to/prompt.md --against flash-lite-a
    $P $B write --name flash --model gemini-3.8-flash --provider vertex [--limit 5] [--dry-run]
    $P $B judge --name models --run flash-lite-a --run flash-lite-b --run flash
    $P $B report --name models --against flash-lite-a --against flash-lite-b
    $P $B calibrate --judge-model claude-sonnet-5-6     # the judge on 40 drafts whose mistakes are known
    $P $B words                                         # draws words.json and calibration.json again

`--words FILE` writes another list in the shape of words.json (words that had one kind of mistake, say); a
run and the runs it is compared with must be of one list.

`run` is write, judge and report in one go: it writes the articles, has them judged in one shuffled
judgment together with the `--against` runs, and prints the difference. Every command resumes: only
what is missing is asked for.

**Writing.** The request is compose's own (`compose_parts`: the prompt, the message with the dictionaries'
transcriptions, the check), for a word typed with no note and no topic chosen. One model is asked, never a
chain, so an article is credited to the model that wrote it. `runs/<name>/articles.jsonl` holds the raw
reply, what compose's check said of it, and the draft Acervo would store. An answer the check refuses is
still built into a draft with the checks off, where one can be built, so that it is judged too.

**Judging.** Claude, through `claude -p` on the subscription, one article a request, under `rubric.md`. It
sees the article as `compose-judge/judge.py` renders it, never the model, the prompt or the run. Judges
differ, and one judge differs from itself, so counts compare only within one judgment (`judged/<name>/`).

**Reporting.** A serious mistake is severity 3. Transcriptions and readings (`BY_RULE`) are counted apart,
because compose's rules already look after them. Differences are paired by word, with a 95% bootstrap
interval over the words.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import random
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Iterable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "starter"))

import build  # noqa: E402  (scripts/starter/build.py)
from acervo.errors import ApiError  # noqa: E402
from acervo.models import call  # noqa: E402
from acervo.models.errors import TRANSIENT, ProviderError  # noqa: E402
from acervo.models.local import load_local  # noqa: E402
from acervo.services.capture.compose import compose_parts  # noqa: E402
from acervo.services.capture.draft import draft_from  # noqa: E402
from acervo.services.capture.vet import vet  # noqa: E402
from acervo.services.models import Demoted, Unusable  # noqa: E402

WORDS = HERE / "words.json"
CALIBRATION = HERE / "calibration.json"
RUBRIC = HERE / "rubric.md"
RUNS = HERE / "runs"
JUDGED = HERE / "judged"
OUT = HERE / "out"           # ignored: the free key's call log and allowance, and the dictionaries' text
REFERENCES = OUT / "references.json"
SPEND = HERE / "spend.jsonl"
SECOND_JUDGE = HERE.parent / "second-judge"
FIRST_JUDGE = HERE.parent / "compose-judge" / "runs" / "full" / "faults.jsonl"
PROMPT = ROOT / "prompts" / "acervo_compose.md"

SEED = 20261223
PER_VOCABULARY = 10
# USD per 1M tokens online (in, out; thinking is billed as output), as in writer-faults/judge.py, and the
# most one article is taken to cost while its call is in flight.
PRICES = {"gemini-3.5-flash-lite": (0.30, 2.50), "gemini-3.8-flash": (0.75, 3.75),
          "gemini-3.1-pro-preview": (2.00, 12.00)}
RESERVE = {"gemini-3.5-flash-lite": 0.02, "gemini-3.8-flash": 0.05, "gemini-3.1-pro-preview": 0.20}
MAX_USD = 15.0

JUDGE = "claude-sonnet-5-6"
BY_RULE = {"field.ipa", "field.reading"}   # compose's rules and dictionaries look after these
_lock = threading.Lock()


def _module(name: str, path: Path) -> ModuleType:
    """A script of another experiment, under a name of its own (two of them are called `judge`)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


shown = _module("compose_judge", HERE.parent / "compose-judge" / "judge.py")   # render, header, CATEGORIES


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock, path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def settle(path: Path, wanted: dict[str, Any], what: str) -> None:
    """Write a run's settings once; refuse to go on with it under others."""
    if path.exists():
        held = json.loads(path.read_text(encoding="utf-8"))
        differs = [key for key, value in wanted.items() if held.get(key) != value]
        if differs:
            raise SystemExit(f"{what} was started with another {', '.join(differs)}; use another --name")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**wanted, "started": now()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ── the words ───────────────────────────────────────────────────────────────


def draw_calibration() -> list[dict[str, Any]]:
    """40 starter first drafts whose mistakes are known: 30 with a serious mistake the first judge raised
    and a second one confirmed (experiments/second-judge), spread over languages and then kinds, and 10
    in which the first judge listed nothing at all."""
    rng = random.Random(SEED)
    verdicts = {row["id"]: row["verdict"] for row in jsonl(SECOND_JUDGE / "verdicts.jsonl")}
    first = {row["id"]: row for row in jsonl(FIRST_JUDGE)}
    claims = [p for p in jsonl(SECOND_JUDGE / "packets.jsonl")
              if verdicts.get(p["id"]) == "right" and p["category"] not in BY_RULE]
    rng.shuffle(claims)
    chosen: list[dict[str, Any]] = []
    languages: collections.Counter[str] = collections.Counter()
    kinds: collections.Counter[str] = collections.Counter()
    while len(chosen) < 30:
        taken = {c["id"].split("#")[0] for c in chosen}
        claim = min((c for c in claims if c["id"].split("#")[0] not in taken),
                    key=lambda c: (languages[c["language"]], kinds[c["category"]]))
        chosen.append(claim)
        languages[claim["language"]] += 1
        kinds[claim["category"]] += 1
    rows = []
    for claim in chosen:
        ident = claim["id"].split("#")[0]
        known = [f for f in first[ident]["faults"] if f["severity"] >= 3 and f["category"] not in BY_RULE]
        rows.append({"id": ident, "headword": claim["headword"], "known": known,
                     "confirmed": {k: claim[k] for k in ("category", "path", "quote", "claim")}})
    clean = sorted(ident for ident, row in first.items() if not row["faults"])
    by_language: dict[str, list[str]] = collections.defaultdict(list)
    for ident in clean:
        by_language[ident.split("/")[0]].append(ident)
    for vocabulary in rng.sample(sorted(by_language), 10):
        ident = rng.choice(by_language[vocabulary])
        rows.append({"id": ident, "headword": first[ident]["headword"], "known": [], "confirmed": None})
    return rows


def draw_words(calibration: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """`PER_VOCABULARY` words of every starter vocabulary, in an order that crosses the languages, so
    that `--limit` takes a fair few."""
    used = {row["id"] for row in calibration}
    chosen = []
    for vocabulary in sorted(shown.vocabularies()):
        words = sorted((w for w in build.read_json(build.OUT / vocabulary / "words.json")["words"]
                        if f"{vocabulary}/{w['key']}" not in used), key=lambda w: w["key"])
        for word in random.Random(f"{SEED}:{vocabulary}").sample(words, PER_VOCABULARY):
            chosen.append({"id": f"{vocabulary}/{word['key']}", "vocabulary": vocabulary, "key": word["key"],
                           **{k: word[k] for k in ("headword", "lemma", "pos")}})
    random.Random(SEED).shuffle(chosen)
    return chosen


def words(path: Path = WORDS) -> list[dict[str, Any]]:
    """The test's words, or those of another list in the same shape."""
    return json.loads(path.read_text(encoding="utf-8"))


def cmd_words(args: argparse.Namespace) -> int:
    calibration = draw_calibration()
    for path, rows in ((CALIBRATION, calibration), (WORDS, draw_words(calibration))):
        path.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", encoding="utf-8")
        print(f"{path.name}: {len(rows)}")
    return 0


# ── writing ─────────────────────────────────────────────────────────────────


def topics() -> list[dict[str, str]]:
    import yaml
    data = yaml.safe_load(build.VOCABULARIES.read_text(encoding="utf-8"))
    return [{"name": name} for name in data["topics"].values()]


def prompt_folder(prompt: Path) -> Path:
    """A folder holding `prompt` under the name compose reads. `prompt_text` keeps the first text it reads
    under a name for the life of the process, whatever folder it is asked for next: one prompt a process."""
    from acervo.services import prompts
    text = prompt.read_text(encoding="utf-8").strip()
    held = prompts._cache.get("acervo_compose")
    if held is not None and held != text:
        raise SystemExit("another compose prompt was already read in this process")
    folder = Path(tempfile.mkdtemp(prefix="article-benchmark-"))
    (folder / "acervo_compose.md").write_text(text, encoding="utf-8")
    return folder


def request_for(word: dict[str, Any], folder: Path, offered: list[dict[str, str]], body: dict[str, Any] | None = None
                ) -> tuple[str, str, Callable[[Any], Any], dict[str, Any], dict[str, Any]]:
    """What compose sends for the word typed by itself, or with the reference `body` carries, as "Add to my
    words" does: (system, user, check, resolution, vocabulary)."""
    vocabulary = build.record_for(shown.vocabularies()[word["vocabulary"]])
    resolution = {"language": vocabulary["language"], "headword": word["headword"], "lemma": word["lemma"],
                  "pos": word["pos"], "sentences": []}
    system, user, check = compose_parts(folder, build.DICTIONARIES, resolution, body or {}, vocabulary, offered)
    return system, user, check, resolution, vocabulary


def bodies(listed: list[dict[str, Any]], mode: str | None) -> dict[str, dict[str, Any]]:
    """The reference each word's capture carries, under one of the button's two treatments (`references.ts`)."""
    if not mode:
        return {}
    if not REFERENCES.exists():
        raise SystemExit("no out/references.json: run references.ts over the list first")
    texts = json.loads(REFERENCES.read_text(encoding="utf-8"))
    missing = [w["id"] for w in listed if w["id"] not in texts]
    if missing:
        raise SystemExit(f"no reference for {', '.join(missing[:5])}: run references.ts over this list")
    return {w["id"]: {"reference": texts[w["id"]], "referenceMode": mode} for w in listed}


def judged_by_compose(parsed: Any, check: Callable[[Any], Any], resolution: dict[str, Any],
                      vocabulary: dict[str, Any], offered: list[dict[str, str]]
                      ) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Compose's verdict on a reply, and the draft it makes (`None` when none can be built)."""
    if parsed is None:
        return {"outcome": "unusable", "why": "the reply is not JSON"}, None
    answer = None
    try:
        vetted = check(parsed)
        verdict, answer = {"outcome": "passed", "fixed": vetted.fixed, "dropped": vetted.dropped}, vetted.answer
    except Demoted as doubt:
        verdict, answer = {"outcome": "demoted", "why": str(doubt), "by": doubt.by}, doubt.checked.answer
    except Unusable as refusal:
        verdict = {"outcome": "unusable", "why": str(refusal)}
        try:
            answer = vet(vocabulary, resolution, checking=False)(parsed).answer
        except Unusable:
            return verdict, None
    try:
        # No model is named in the draft: nothing the judge could be shown says who wrote it.
        return verdict, draft_from(answer, resolution, {}, vocabulary, offered, "article-benchmark")
    except (ApiError, ValueError, TypeError, AttributeError) as error:
        return {"outcome": "unusable", "why": f"no draft: {error}"}, None


def articles(run: str) -> dict[str, dict[str, Any]]:
    return {row["id"]: row for row in jsonl(RUNS / run / "articles.jsonl")}


def spent() -> float:
    return sum(row["usd"] for row in jsonl(SPEND))


class Purse:
    """The cap over every paid call: a call is let through only while what is spent, what is in flight and
    the most it can cost itself stay under it."""

    def __init__(self, cap: float, so_far: float) -> None:
        self.cap, self.total, self.flying, self.lock = cap, so_far, 0.0, threading.Lock()

    def take(self, amount: float) -> bool:
        with self.lock:
            if self.total + self.flying + amount > self.cap:
                return False
            self.flying += amount
            return True

    def settle(self, amount: float, cost: float) -> None:
        with self.lock:
            self.flying -= amount
            self.total += cost


def cmd_write(args: argparse.Namespace) -> int:
    prompt = Path(args.prompt) if args.prompt else PROMPT
    settings = {"model": args.model, "provider": args.provider, "prompt": digest(prompt.read_text(encoding="utf-8").strip())}
    listed = Path(args.words) if args.words else WORDS
    if args.words:
        settings["words"] = digest(listed.read_text(encoding="utf-8"))
    held = articles(args.name)
    if args.reference:
        settings["reference"] = args.reference
    wanted = words(listed)[: args.limit] if args.limit else words(listed)
    todo = [w for w in wanted if w["id"] not in held]
    print(f"{args.name}: {args.model}, prompt {settings['prompt']}; {len(held)} written, {len(todo)} to write", flush=True)
    if args.provider == "vertex" and args.model not in PRICES:
        raise SystemExit(f"no price for {args.model} in PRICES; nothing sent")
    if args.provider == "vertex":
        costs = [r["usd"] for r in jsonl(SPEND) if r["model"] == args.model]
        each = sum(costs) / len(costs) if costs else RESERVE[args.model]
        print(f"about ${each * len(todo):.2f} at ${each:.4f} an article{'' if costs else ' (a guess, on the high side)'}; "
              f"${spent():.2f} of ${args.max_usd:.0f} spent", flush=True)
    if args.dry_run or not todo:
        return 0
    settle(RUNS / args.name / "manifest.json", settings, args.name)
    if args.prompt:
        (RUNS / args.name / "prompt.md").write_text(prompt.read_text(encoding="utf-8"), encoding="utf-8")
    folder, offered = prompt_folder(prompt), topics()
    carried = bodies(todo, args.reference)
    requests = {w["id"]: request_for(w, folder, offered, carried.get(w["id"])) for w in todo}

    def keep(word: dict[str, Any], parsed: Any, text: str, seconds: float, tokens: Iterable[int]) -> None:
        system, user, check, resolution, vocabulary = requests[word["id"]]
        verdict, draft = judged_by_compose(parsed, check, resolution, vocabulary, offered)
        append(RUNS / args.name / "articles.jsonl", {
            "id": word["id"], "headword": word["headword"], "model": args.model, "at": now(),
            "system": digest(system), "user": digest(user), "seconds": seconds, "tokens": list(tokens),
            "verdict": verdict, "text": text, "draft": draft})
        print(f"  {word['id']} {word['headword']}: {verdict['outcome']}"
              + (f" ({verdict['why'][:110]})" if verdict.get("why") else ""), flush=True)

    (write_paid if args.provider == "vertex" else write_free)(args, todo, requests, keep)
    left = len([w for w in wanted if w["id"] not in articles(args.name)])
    print(f"{args.name}: {left} still missing; run the same command again" if left else f"{args.name}: complete")
    return 1 if left else 0


def write_free(args: argparse.Namespace, todo: list[dict[str, Any]], requests: dict[str, Any], keep: Callable) -> None:
    """The laptop's free Gemini key, through the starter builder's `Caller` (its pace and allowance)."""
    build.MODELS = (args.model,)
    keys = build.keys_for(None, fallback=False)
    OUT.mkdir(exist_ok=True)
    allowance = build.Allowance(OUT / "spent.json", [k.lane(args.model) for k in keys])
    caller = build.Caller(keys=keys, allowance=allowance, log=OUT / "calls.jsonl")

    def one(word: dict[str, Any]) -> None:
        system, user, *_ = requests[word["id"]]
        for _ in range(3):
            try:
                asked = caller.ask(system, user, step=args.name, vocabulary=word["vocabulary"], item=word["headword"])
            except (build.DayOver, build.Broken) as error:
                caller.stopped.set()
                if str(error):
                    print(f"  stopping: {error}", flush=True)
                return
            except build.NoModel:
                return
            except build.Failed as error:
                print(f"  {word['id']}: no answer ({error.reason})", flush=True)
                time.sleep(20)
                continue
            if not asked.text.strip():
                continue   # an empty reply is no answer: the app asks the next model, we ask again
            caller.succeeded()
            keep(word, asked.parsed, asked.text, asked.seconds, asked.tokens)
            return

    with ThreadPoolExecutor(max_workers=build.WORKERS_PER_KEY * min(build.PARALLEL_KEYS, len(keys))) as pool:
        list(pool.map(one, todo))
    if not caller.any_open():
        print("the free key's allowance for today is used; it resets at midnight Pacific time", flush=True)


def vertex_row() -> Any:
    """The laptop's `vertex` provider, once writer-faults' guard agrees it is the pinned project."""
    guard = _module("gcp_guard", HERE.parent / "writer-faults" / "gcp.py")
    pin, row = guard.verify(), load_local().find("vertex")
    if row is None or (row.settings or {}).get("project") != pin.project:
        raise SystemExit("the `vertex` row of providers.local.json is not on the pinned project; nothing sent")
    return row


def write_paid(args: argparse.Namespace, todo: list[dict[str, Any]], requests: dict[str, Any], keep: Callable) -> None:
    row, purse, most = vertex_row(), Purse(args.max_usd, spent()), RESERVE[args.model]
    price = PRICES[args.model]
    stop = threading.Event()

    def one(word: dict[str, Any]) -> None:
        system, user, *_ = requests[word["id"]]
        for attempt in range(4):
            if stop.is_set():
                return
            if not purse.take(most):
                print(f"  stopping: the next call could cross the ${args.max_usd:.2f} cap", flush=True)
                stop.set()
                return
            cost = 0.0
            try:
                result = call.text(user, row=row, model=args.model, system=system, as_json=True, timeout=600)
                used = result.answer.spent
                cost = (used.input_tokens * price[0] + used.output_tokens * price[1]) / 1e6
                append(SPEND, {"at": now(), "run": args.name, "item": word["id"], "model": args.model,
                               "in": used.input_tokens, "out": used.output_tokens, "usd": round(cost, 6)})
            except ProviderError as error:
                print(f"  {word['id']}: {error.reason}: {error.detail[:160]}", flush=True)
                if error.reason not in TRANSIENT:
                    stop.set()
                    return
                time.sleep(15 * 2 ** attempt)
                continue
            finally:
                purse.settle(most, cost)
            if not result.text.strip():
                continue
            keep(word, result.parsed, result.text, round(result.answer.seconds, 2), (used.input_tokens, used.output_tokens))
            return

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(one, todo))
    print(f"${spent():.2f} of ${args.max_usd:.0f} spent", flush=True)


# ── judging ─────────────────────────────────────────────────────────────────


def question(ident: str, draft: dict[str, Any]) -> str:
    """What the judge reads about one article: the vocabulary's header and the article, nothing of its origin."""
    vocabulary, key = ident.split("/", 1)
    body = shown.render({"vocabulary": vocabulary, "word": {"key": key}, "draft": draft})
    return f"{shown.header(shown.vocabularies()[vocabulary])}\n\n{body}"


def ask_claude(system: str, prompt: str, model: str, effort: str | None) -> tuple[str, dict[str, Any]]:
    """One bare `claude -p`: no tools, settings, memory, skills or servers, from an empty directory. Taken
    from writer-faults/judge_claude.py, whose module unpacks LexiBeat when imported."""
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
        "in": sum(usage.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
        "out": usage.get("output_tokens", 0), "listUsd": reply.get("total_cost_usd"),
        "models": sorted(reply.get("modelUsage") or {})}


def read_faults(text: str) -> list[dict[str, Any]] | None:
    """The faults in a reply, or `None` when it is not the object asked for."""
    start, end = text.find("{"), text.rfind("}")
    try:
        parsed = json.loads(text[start:end + 1])
    except ValueError:
        return None
    faults = parsed.get("faults") if isinstance(parsed, dict) else None
    if not isinstance(faults, list):
        return None
    clean = []
    for fault in faults:
        if not isinstance(fault, dict) or fault.get("severity") not in (1, 2, 3):
            return None
        kind = str(fault.get("category") or "unnamed")
        clean.append({**fault, "category": kind if kind in shown.CATEGORIES or kind.startswith("new:") else f"new:{kind}"})
    return clean


def judge_all(name: str, tasks: list[tuple[str, str]], model: str, effort: str | None, workers: int) -> int:
    """Ask for every (key, question) the judgment does not hold, in a shuffled order; how many are left."""
    system = RUBRIC.read_text(encoding="utf-8")
    settle(JUDGED / name / "manifest.json", {"judge": model, "effort": effort or "default", "rubric": digest(system)}, name)
    path = JUDGED / name / "faults.jsonl"
    held = {row["key"] for row in jsonl(path)}
    todo = [task for task in tasks if task[0] not in held]
    random.Random(name).shuffle(todo)
    print(f"{name}: {len(held)} judged, {len(todo)} to ask ({model}, effort {effort or 'default'})", flush=True)
    failures, stop = [0], threading.Event()

    def one(task: tuple[str, str]) -> None:
        key, text = task
        for attempt in range(3):
            if stop.is_set():
                return
            started = time.time()
            try:
                reply, usage = ask_claude(system, text, model, effort)
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                print(f"  {key}: {str(error)[:200]}", flush=True)
                with _lock:
                    failures[0] += 1
                    if failures[0] >= 10:   # the subscription's limit, most likely: carry on in a later run
                        stop.set()
                time.sleep(20 * (attempt + 1))
                continue
            faults = read_faults(reply)
            if faults is None:
                print(f"  {key}: not the object asked for", flush=True)
                continue
            with _lock:
                failures[0] = 0
            append(path, {"key": key, "faults": faults, "asked": digest(text), "usage": usage,
                          "seconds": round(time.time() - started, 1)})
            return

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for done, _ in enumerate(pool.map(one, todo), 1):
            if done % 50 == 0:
                print(f"  {done} of {len(todo)}", flush=True)
    rows = jsonl(path)
    left = len({key for key, _ in tasks} - {row["key"] for row in rows})
    cost = sum(row["usage"].get("listUsd") or 0 for row in rows)
    print(f"{name}: {len(rows)} judged, {left} left; ${cost:.2f} at list price (subscription, not billed)", flush=True)
    return left


def cmd_judge(args: argparse.Namespace) -> int:
    tasks = [(f"{run}:{ident}", question(ident, row["draft"]))
             for run in args.run for ident, row in articles(run).items() if row["draft"]]
    if not tasks:
        raise SystemExit("nothing to judge: no such run, or none of its articles made a draft")
    return 1 if judge_all(args.name, tasks, args.judge_model, args.effort, args.workers) else 0


# ── the judge's own check ───────────────────────────────────────────────────


def first_draft(ident: str) -> dict[str, Any]:
    composed = shown.composed(*ident.split("/", 1))
    return composed.get("draftBefore") or composed["draft"]


def part(path: str) -> str:
    """The part of an article a fault's path is about: `senses[1].examples[0].text` → `senses`."""
    return path.split(".")[0].split("[")[0]


def cmd_calibrate(args: argparse.Namespace) -> int:
    rows = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    name = args.name or f"calibration-{args.judge_model}{'-' + args.effort if args.effort else ''}"
    if judge_all(name, [(r["id"], question(r["id"], first_draft(r["id"]))) for r in rows],
                 args.judge_model, args.effort, args.workers):
        return 1
    answers = {row["key"]: row["faults"] for row in jsonl(JUDGED / name / "faults.jsonl")}
    # Printed to be read: whether a finding is the known mistake is decided by a reader, not by a rule.
    for row in rows:
        found = answers[row["id"]]
        print(f"\n## {row['id']} {row['headword']}")
        for fault in row["known"]:
            print(f"  known  {fault['category']} {fault['path']} «{fault['quote']}» {fault['why']}")
        for fault in found:
            print(f"  found{fault['severity']} {fault['category']} {fault.get('path')} «{fault.get('quote')}» {fault.get('why')}")
    known = [row for row in rows if row["known"]]
    near = sum(any(part(f.get("path") or "") == part(row["confirmed"]["path"]) for f in answers[row["id"]]) for row in known)
    severe = sum(f["severity"] >= 3 and f["category"] not in BY_RULE for r in rows for f in answers[r["id"]])
    print(f"\n{name}: something found in the same part of the article for {near} of {len(known)} known mistakes; "
          f"{severe} severity-3 findings in all, "
          f"{sum(f['severity'] >= 3 and f['category'] not in BY_RULE for r in rows if not r['known'] for f in answers[r['id']])} "
          f"of them in the {len(rows) - len(known)} drafts with nothing known")
    return 0


# ── reporting ───────────────────────────────────────────────────────────────


def bootstrap(pairs: list[tuple[float, float]], n: int = 4000, seed: int = 0) -> tuple[float, float, float]:
    """Mean of (b - a) over the words, with a 95% interval by resampling words (writer-faults/compare.py)."""
    if not pairs:
        return (float("nan"),) * 3
    diffs = [b - a for a, b in pairs]
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(n))
    return sum(diffs) / len(diffs), means[int(0.025 * n)], means[int(0.975 * n)]


def count(faults: list[dict[str, Any]], measure: str) -> int:
    """`serious`: severity 3 but for transcriptions and readings; `all`: severity 2 too; `rule`: serious
    transcription and reading mistakes."""
    if measure == "rule":
        return sum(f["severity"] >= 3 and f["category"] in BY_RULE for f in faults)
    least = 3 if measure == "serious" else 2
    return sum(f["severity"] >= least and f["category"] not in BY_RULE for f in faults)


def per_word(runs: list[dict[str, list]], measure: str) -> dict[str, float]:
    """Each word's faults, averaged over the runs that hold it."""
    seen: dict[str, list[int]] = collections.defaultdict(list)
    for run in runs:
        for ident, faults in run.items():
            seen[ident].append(count(faults, measure))
    return {ident: sum(values) / len(values) for ident, values in seen.items()}


def difference(base: list[dict[str, list]], other: dict[str, list], measure: str) -> tuple[float, float, float]:
    a, b = per_word(base, measure), per_word([other], measure)
    return bootstrap([(a[k], b[k]) for k in sorted(b) if k in a])


def same_requests(runs: dict[str, dict[str, dict[str, Any]]]) -> None:
    """Refuse to compare runs that were not asked the same thing (a dictionary installed in between)."""
    asked: dict[str, set[str]] = collections.defaultdict(set)
    for rows in runs.values():
        for ident, row in rows.items():
            asked[ident].add(row["user"])
    differ = [ident for ident, digests in asked.items() if len(digests) > 1]
    if differ:
        raise SystemExit(f"these runs were sent different messages for {len(differ)} words ({differ[0]}, …): not comparable")


def cmd_report(args: argparse.Namespace) -> int:
    judgment = JUDGED / args.name
    faults: dict[str, dict[str, list]] = collections.defaultdict(dict)
    for row in jsonl(judgment / "faults.jsonl"):
        run, ident = row["key"].split(":", 1)
        faults[run][ident] = row["faults"]
    if not faults:
        raise SystemExit(f"{args.name} holds no verdicts")
    against = args.against or [sorted(faults)[0]]
    unknown = set(against) - set(faults)
    if unknown:
        raise SystemExit(f"not in this judgment: {', '.join(sorted(unknown))}")
    runs = {run: articles(run) for run in sorted(faults)}
    if not getattr(args, "different_requests", False):
        same_requests(runs)
    settings = {run: json.loads((RUNS / run / "manifest.json").read_text(encoding="utf-8")) for run in runs}
    judge = json.loads((judgment / "manifest.json").read_text(encoding="utf-8"))
    lines = [f"# {args.name}", "", f"Judge: {judge['judge']}, effort {judge['effort']}, rubric {judge['rubric']}. "
             f"Against: {', '.join(against)}{' (their mean, word by word)' if len(against) > 1 else ''}.", ""]
    out: dict[str, Any] = {"judge": judge, "against": against, "runs": {}}

    lines += ["## What was written", "", "| run | model | prompt | articles | passed | demoted | refused | judged | seconds, median |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for run, rows in runs.items():
        outcomes = collections.Counter(row["verdict"]["outcome"] for row in rows.values())
        seconds = sorted(row["seconds"] for row in rows.values())[len(rows) // 2]
        lines.append(f"| {run} | {settings[run]['model']} | {settings[run]['prompt'][:8]} | {len(rows)} | {outcomes['passed']} | "
                     f"{outcomes['demoted']} | {outcomes['unusable']} | {len(faults[run])} | {seconds:.0f} |")
        out["runs"][run] = {**settings[run], "articles": len(rows), "outcomes": dict(outcomes), "judged": len(faults[run])}

    passed = {run: {i: f for i, f in faults[run].items() if runs[run][i]["verdict"]["outcome"] == "passed"} for run in runs}
    for key, title, chosen in (("raw", "All answers", faults), ("passed", "Only the answers compose's check lets through", passed)):
        lines += ["", f"## {title}", "",
                  "Serious: severity 3 but for transcriptions and readings. With milder: severity 2 as well. "
                  "Δ is per article, paired by word, with its 95% interval.", "",
                  "| run | n | serious per article | articles with one | Δ serious | with milder | Δ with milder | transcription, reading |",
                  "| --- | ---: | ---: | ---: | --- | ---: | --- | ---: |"]
        for run in runs:
            mine, n = chosen[run], max(1, len(chosen[run]))
            total = {m: sum(count(f, m) for f in mine.values()) for m in ("serious", "all", "rule")}
            having = sum(count(f, "serious") > 0 for f in mine.values())
            delta = {} if run in against else {m: difference([chosen[a] for a in against], mine, m) for m in ("serious", "all")}
            said = {m: f"{d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}]" for m, d in delta.items()}
            lines.append(f"| {run} | {len(mine)} | {total['serious'] / n:.3f} | {having / n:.1%} | {said.get('serious', '–')} | "
                         f"{total['all'] / n:.2f} | {said.get('all', '–')} | {total['rule'] / n:.3f} |")
            out["runs"][run][key] = {"n": len(mine), **total, "articlesWithSerious": having,
                                     "delta": {m: [round(x, 4) for x in d] for m, d in delta.items()}}
        if len(against) > 1:
            noise = {m: difference([chosen[against[0]]], chosen[against[1]], m) for m in ("serious", "all")}
            lines += ["", f"The two runs compared with, {against[1]} − {against[0]} (chance, if nothing else differs): serious {noise['serious'][0]:+.3f} "
                      f"[{noise['serious'][1]:+.3f}, {noise['serious'][2]:+.3f}], with milder {noise['all'][0]:+.3f} "
                      f"[{noise['all'][1]:+.3f}, {noise['all'][2]:+.3f}]."]
            out.setdefault("noise", {})[key] = {m: [round(x, 4) for x in d] for m, d in noise.items()}

    kinds = {run: collections.Counter() for run in runs}
    mild = {run: collections.Counter() for run in runs}
    for run in runs:
        for found in faults[run].values():
            for fault in found:
                (kinds if fault["severity"] >= 3 else mild)[run][fault["category"]] += 1
    head = ["| kind | " + " | ".join(runs) + " |", "| --- |" + " ---: |" * len(runs)]
    order = sorted({k for run in runs for k in (*kinds[run], *mild[run])},
                   key=lambda k: (-sum(kinds[r][k] for r in runs), -sum(mild[r][k] for r in runs), k))
    lines += ["", "## By kind, all answers", "", "Severity 3, and severity 2 in brackets.", "", *head]
    lines += [f"| {k} | " + " | ".join(f"{kinds[r][k]} ({mild[r][k]})" for r in runs) + " |" for k in order]
    out["kinds"] = {run: {"serious": dict(kinds[run]), "milder": dict(mild[run])} for run in runs}

    lines += ["", "## Size of an article", "", "Means over the drafts judged.", "",
              "| run | meanings | examples | notes | articles with 6 or more meanings |", "| --- | ---: | ---: | ---: | ---: |"]
    for run in runs:
        drafts = [runs[run][ident]["draft"] for ident in faults[run]]
        sizes = {"meanings": [len(d["senses"]) for d in drafts],
                 "examples": [sum(len(s.get("examples") or []) for s in d["senses"]) for d in drafts],
                 "notes": [len(d.get("notes") or []) for d in drafts]}
        means = {k: round(sum(v) / max(1, len(v)), 2) for k, v in sizes.items()}
        long = sum(n >= 6 for n in sizes["meanings"])
        lines.append(f"| {run} | {means['meanings']} | {means['examples']} | {means['notes']} | {long} |")
        out["runs"][run]["size"] = {**means, "sixOrMore": long}

    # A list that says what kind of word each is (`lists/dictionary-reference.json`) is read by kind too.
    named = {w["id"]: w["kind"] for path in (HERE / "lists").glob("*.json") for w in words(path) if w.get("kind")}
    if all(ident in named for run in runs for ident in faults[run]):
        lines += ["", "## By kind of word, all answers", "", "Serious mistakes, with milder ones in brackets, and the mean number of "
                  "meanings.", "", "| words | " + " | ".join(runs) + " |", head[1]]
        for kind in sorted(set(named.values())):
            cells = []
            for run in runs:
                mine = {i: f for i, f in faults[run].items() if named[i] == kind}
                meanings = sum(len(runs[run][i]["draft"]["senses"]) for i in mine) / max(1, len(mine))
                cells.append(f"{sum(count(f, 'serious') for f in mine.values())} "
                             f"({sum(count(f, 'all') for f in mine.values())}); {meanings:.1f}")
            lines.append(f"| {kind} ({sum(named[i] == kind for i in faults[next(iter(runs))])}) | " + " | ".join(cells) + " |")

    lines += ["", "## By language, all answers", "", "Serious mistakes in ten articles, and with milder ones in brackets. "
              "Ten words are an anecdote: read a language only where every run agrees.", "",
              "| language | " + " | ".join(runs) + " |", head[1]]
    for language in sorted({i.split("/")[0] for run in runs for i in faults[run]}):
        cells = []
        for run in runs:
            mine = [f for i, f in faults[run].items() if i.startswith(f"{language}/")]
            cells.append(f"{sum(count(f, 'serious') for f in mine)} ({sum(count(f, 'all') for f in mine)})")
        lines.append(f"| {language} | " + " | ".join(cells) + " |")
    text = "\n".join(lines) + "\n"
    (judgment / "report.md").write_text(text, encoding="utf-8")
    (judgment / "report.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(text)
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Write, judge together with the `--against` runs, report."""
    if cmd_write(args) or args.dry_run:
        return 0 if args.dry_run else 1
    against = args.against or []
    judgment = argparse.Namespace(**{**vars(args), "run": [*against, args.name]})
    return cmd_judge(judgment) or cmd_report(argparse.Namespace(name=args.name, against=against or [args.name]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("words").set_defaults(go=cmd_words)
    for name, go in (("calibrate", cmd_calibrate), ("write", cmd_write), ("judge", cmd_judge),
                     ("report", cmd_report), ("run", cmd_run)):
        one = commands.add_parser(name)
        one.set_defaults(go=go)
        one.add_argument("--name", required=name != "calibrate", help="of the run, or of the judgment")
        if name in ("write", "run"):
            one.add_argument("--model", required=True)
            one.add_argument("--prompt", help="a compose prompt to use instead of prompts/acervo_compose.md")
            one.add_argument("--provider", choices=("free-key", "vertex"), default="free-key")
            one.add_argument("--max-usd", type=float, default=MAX_USD, help="with vertex: the cap over all runs together")
            one.add_argument("--words", help="another word list than words.json, in the same shape")
            one.add_argument("--reference", choices=("faithful", "expand"),
                             help="send the dictionaries' entry, as \"Add to my words\" does, under this treatment")
            one.add_argument("--limit", type=int, help="only the first words of the list")
            one.add_argument("--dry-run", action="store_true")
        if name == "judge":
            one.add_argument("--run", action="append", required=True)
        if name == "report":
            one.add_argument("--different-requests", action="store_true",
                             help="compare runs sent different messages, when the message is what is being tested")
        if name in ("report", "run"):
            one.add_argument("--against", action="append", help="the run, or runs, to compare with")
        if name in ("calibrate", "judge", "run"):
            one.add_argument("--judge-model", default=JUDGE)
            one.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"))
        if name != "report":
            one.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    return args.go(args)


if __name__ == "__main__":
    sys.exit(main())
