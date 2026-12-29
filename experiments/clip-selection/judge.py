"""Claude says of every clip: which meaning, how good, is the language right, and is the word shown.

    P=.venv/bin/python; D=experiments/clip-selection
    $P $D/judge.py check            # the 80 clips the owner judged for clips-v1: did the grades move?
    $P $D/judge.py candidates       # the first 20 candidates of every Spanish, English and Chinese word
    $P $D/judge.py chosen           # what the runs chose for the other languages
    $P $D/judge.py candidates --dry-run

The prompt is that of `evaluation/clips-v1` in spoken-usage-retrieval, word for word, with two answers
added at the end. Every clip is judged twice, in another order, and a third time where the passes differ
in meaning or grade. Everything goes on after an interruption.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from common import (CANDIDATES, CLIPS_V1, HERE, JUDGE_PROMPT, JUDGEMENTS, REPLIES, RUNS, WORDS, append,
                    config, digest, lines, read, save, shuffled)

GRADES = ("bad", "usable", "good")
LANGUAGE = ("broken", "slips", "correct")
SHOWS = ("barely", "used", "shown")
FLAGS = ("misheard", "hard_to_follow", "needs_context", "cut_badly", "too_long", "too_short", "song_or_noise")
NONE = "none"
CHECK = HERE / "check.json"


def version() -> str:
    judge = config()["judge"]
    return digest(JUDGE_PROMPT.read_text(encoding="utf-8"), judge["model"], judge["effort"])[:8]


# ── what is asked ───────────────────────────────────────────────────────────


def from_word(word: Mapping[str, Any]) -> dict[str, Any]:
    article = word["article"]
    return {"word": article["headword"], "language": word["language"], "meanings": [
        {"number": sense["number"], "definition": sense["definition"], "domain": sense["domain"],
         "glosses": [term for gloss in sense["glosses"] for term in gloss["terms"]],
         "examples": [one["text"] for one in sense["examples"]]} for sense in article["senses"]]}


def from_candidate(row: Mapping[str, Any]) -> dict[str, Any]:
    clip = row["candidate"]
    return {"id": row["id"], "text": clip["sentence"], "said": clip["matched_surface"],
            # The corpus plays a little before and after the words: 0.35 s and 0.65 s at most.
            "seconds": round(max(0.1, clip["clip_end"] - clip["clip_start"] - 1.0), 1),
            "before": clip["context_before"], "after": clip["context_after"]}


def old_clips() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The 80 clips with the owner's labels, asked for exactly as they were asked for then."""
    labels = {row["id"]: row for row in lines(CLIPS_V1 / "labels.jsonl") if row["owner"]}
    heads = {row["word"]: {"word": row["headword"], "language": "es", "meanings": row["meanings"]}
             for row in read(CLIPS_V1 / "words.json")["words"]}
    clips = [{"id": row["id"], "word": row["word"], "ask": {
                 "id": row["id"], "text": row["sentence"], "said": row["match"]["text"],
                 "seconds": round(row["sentence_end"] - row["sentence_start"], 1),
                 "before": (row["context_before"] or {}).get("text", ""),
                 "after": (row["context_after"] or {}).get("text", "")}}
             for row in lines(CLIPS_V1 / "candidates.jsonl") if row["id"] in labels]
    return clips, heads


def new_clips(what: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    words = {row["key"]: row for row in read(WORDS)["words"]}
    rows = lines(CANDIDATES)
    if what == "candidates":
        first = config()["candidates"]["judged"]
        rows = [row for row in rows if words[row["word"]]["split"] != "few" and row["place"] <= first]
    else:
        chosen = {clip["id"] for path in RUNS.glob("*/*.jsonl") for run in lines(path) for clip in run["chosen"]}
        rows = [row for row in rows if row["id"] in chosen]
    return ([{"id": row["id"], "word": row["word"], "ask": from_candidate(row)} for row in rows],
            {key: from_word(word) for key, word in words.items()})


# ── what is answered ────────────────────────────────────────────────────────


def usable(answer: Mapping[str, Any], meanings: int) -> bool:
    meaning = answer.get("meaning")
    return ((meaning == NONE or (type(meaning) is int and 1 <= meaning <= meanings))
            and answer.get("grade") in GRADES and isinstance(answer.get("sure"), bool)
            and isinstance(answer.get("flags"), list) and set(answer["flags"]) <= set(FLAGS)
            and answer.get("language") in LANGUAGE and answer.get("word") in SHOWS)


def differ(answers: Sequence[Mapping[str, Any]]) -> bool:
    return len({(one["meaning"], one["grade"]) for one in answers}) > 1


def middle(answers: Sequence[Mapping[str, Any]], name: str, scale: Sequence[str]) -> str:
    """The middle answer; of two that differ, the lower one."""
    return sorted((one[name] for one in answers), key=scale.index)[(len(answers) - 1) // 2]


def verdict(answers: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The majority for the meaning, and the middle answer for the rest. As clips-v1 counts, a clip that
    shows none of the meanings is bad."""
    meanings = Counter(one["meaning"] for one in answers).most_common()
    meaning = meanings[0][0] if meanings[0][1] * 2 > len(answers) else NONE
    grade = sorted((one["grade"] for one in answers), key=GRADES.index)[len(answers) // 2]
    return {"meaning": meaning, "grade": grade, "counts_as": "bad" if meaning == NONE else grade,
            "language": middle(answers, "language", LANGUAGE), "word": middle(answers, "word", SHOWS),
            "flags": [flag for flag in FLAGS if sum(flag in one["flags"] for one in answers) * 2 >= len(answers)]}


def answers() -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = {}
    mine = version()
    for row in sorted(lines(JUDGEMENTS), key=lambda row: row["pass"]):
        if row["prompt"] == mine:
            found.setdefault(row["id"], []).append(row)
    return found


def verdicts() -> dict[str, dict[str, Any]]:
    return {name: verdict(rows) for name, rows in answers().items() if len(rows) > 1}


# ── asking ──────────────────────────────────────────────────────────────────


def ask_claude(system: str, text: str, model: str, effort: str) -> dict[str, Any]:
    """One bare call of Claude Code on the subscription: no tools, settings, memory or project files."""
    command = ["claude", "-p", "--model", model, "--effort", effort, "--system-prompt", system, "--tools", "",
               "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands",
               "--no-session-persistence", "--output-format", "json"]
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(command, input=text, capture_output=True, text=True, cwd=empty, timeout=900)
    try:
        reply = json.loads(done.stdout)
    except ValueError:
        raise RuntimeError((done.stderr or done.stdout or "no output").strip()[:300]) from None
    if reply.get("is_error") or not reply.get("result"):
        raise RuntimeError(str(reply.get("result") or "no reply")[:300])
    return reply


def objects(text: str) -> list[dict[str, Any]]:
    found = []
    for line in text.splitlines():
        line = line.strip().strip("`")
        if line.startswith("{"):
            try:
                found.append(json.loads(line))
            except ValueError:
                continue
    return found


def judge(clips: Sequence[Mapping[str, Any]], heads: Mapping[str, Any], dry: bool) -> int:
    settings, system, mine = config()["judge"], JUDGE_PROMPT.read_text(encoding="utf-8"), version()
    failures, stop, count_lock = [0], threading.Event(), threading.Lock()

    def missing(number: int) -> list[Mapping[str, Any]]:
        known = answers()
        has = {name for name, rows in known.items() if any(row["pass"] == number for row in rows)}
        if number < 2:
            return [clip for clip in clips if clip["id"] not in has]
        split = {name for name, rows in known.items() if len(rows) == 2 and differ(rows)}
        return [clip for clip in clips if clip["id"] in split]

    def batches(number: int) -> list[tuple[int, list[Mapping[str, Any]]]]:
        wanted, made, size = missing(number), [], settings["clips_per_call"]
        for word in sorted({clip["word"] for clip in wanted}):
            mixed = shuffled([clip for clip in wanted if clip["word"] == word], config()["seed"], word, number)
            calls = -(-len(mixed) // size)
            made += [(number, mixed[place::calls]) for place in range(calls)]
        return made

    def one(task: tuple[int, list[Mapping[str, Any]]]) -> None:
        number, batch = task
        head = heads[batch[0]["word"]]
        if stop.is_set():
            return
        started = time.time()
        try:
            reply = ask_claude(system, json.dumps({**head, "clips": [clip["ask"] for clip in batch]},
                                                  ensure_ascii=False, indent=1), settings["model"], settings["effort"])
        except (RuntimeError, subprocess.TimeoutExpired) as error:
            print("a call failed:", str(error)[:200], flush=True)
            with count_lock:
                failures[0] += 1
                if failures[0] >= 8:            # the subscription's limit, most likely
                    stop.set()
            return
        found = {row.get("id"): row for row in objects(reply["result"])}
        rows = [{"id": clip["id"], "prompt": mine, "pass": number,
                 **{name: found[clip["id"]][name] for name in ("meaning", "sure", "grade", "flags", "language", "word")}}
                for clip in batch if clip["id"] in found and usable(found[clip["id"]], len(head["meanings"]))]
        append(REPLIES, [{"prompt": mine, "pass": number, "listUsd": reply.get("total_cost_usd"),
                          "seconds": round(time.time() - started, 1), "result": reply["result"]}])
        append(JUDGEMENTS, rows)

    first = batches(0) + batches(1)
    print(f"{mine}: {len(clips)} clips, {len(first)} calls to make before the third pass", flush=True)
    if dry:
        return 0
    with ThreadPoolExecutor(settings["workers"]) as pool:
        list(pool.map(one, first))
        if not missing(0) and not missing(1):
            list(pool.map(one, batches(2)))
    left = [len(missing(number)) for number in range(3)]
    spent = sum(row["listUsd"] or 0 for row in lines(REPLIES) if row["prompt"] == mine)
    print(f"still to ask by pass: {left}; ${spent:.2f} at list price so far (subscription, not billed)", flush=True)
    return int(any(left))


# ── did the added questions move the grades? ────────────────────────────────


def kappa(pairs: Sequence[tuple[bool, bool]]) -> float:
    agreed = sum(a == b for a, b in pairs) / len(pairs)
    one, two = sum(a for a, _ in pairs) / len(pairs), sum(b for _, b in pairs) / len(pairs)
    chance = one * two + (1 - one) * (1 - two)
    return (agreed - chance) / (1 - chance) if chance < 1 else 1.0


def report_check() -> None:
    mine = verdicts()
    labels = {row["id"]: row for row in lines(CLIPS_V1 / "labels.jsonl") if row["owner"]}
    at_random = [row for row in labels.values() if row["owner"]["draw"].startswith("random")]

    def agree(rows: Sequence[Any], one: Any, other: Any) -> dict[str, Any]:
        pairs = {"good or usable": [(one(r) != "bad", other(r) != "bad") for r in rows],
                 "good": [(one(r) == "good", other(r) == "good") for r in rows]}
        return {name: {"same": round(sum(a == b for a, b in found) / len(found), 3), "kappa": round(kappa(found), 3)}
                for name, found in pairs.items()}

    owner = lambda row: row["owner"]["counts_as"]          # noqa: E731
    old = lambda row: row["judge"]["counts_as"]            # noqa: E731
    new = lambda row: mine[row["id"]]["counts_as"]         # noqa: E731
    result = {"prompt": version(), "clips": len(labels), "random": len(at_random),
              "owner and old judge, random": agree(at_random, owner, old),
              "owner and new judge, random": agree(at_random, owner, new),
              "old and new judge, all": agree(list(labels.values()), old, new),
              "language": dict(Counter(mine[name]["language"] for name in labels)),
              "word": dict(Counter(mine[name]["word"] for name in labels))}
    save(CHECK, result)
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("check", "candidates", "chosen"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    asked = old_clips() if args.what == "check" else new_clips(args.what)
    left = judge(*asked, args.dry_run)
    if args.what == "check" and not left and not args.dry_run:
        report_check()
    raise SystemExit(left)
