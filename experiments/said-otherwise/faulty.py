"""The starters' loop takes worth recording again, as `make_showcase.py --retake` arguments.

    .venv/bin/python experiments/said-otherwise/faulty.py            # the list, for reading
    .venv/bin/python experiments/said-otherwise/faulty.py --retake   # ID:LOOP:TAKE:TEXT, one a line

A take is listed when the owner judged it `retake` or `keep` by ear, when it was kept with its direction
read aloud, or went on for three words or more of its own (`added`), or, in a language the owner cannot judge, when the shipped rule fires on it and a stronger
Whisper hears the same fault (`results/referee-turbo.jsonl`); or when the rule fires and nobody judged it. One the owner judged right is never listed.
Each is found in every loop whose last render used it, by the starters' call log: loops share the take of
a line they both say.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src"), str(ROOT / "scripts" / "starter")]

import measure  # noqa: E402
from acervo.hearing import rule  # noqa: E402
from make_showcase import SCRATCH, take_fields  # noqa: E402

RESULTS = HERE / "results"


def faulty() -> dict[str, dict]:
    ear = measure.judged()
    turbo = {one["key"]: one["turbo"] for one in map(json.loads, (RESULTS / "referee-turbo.jsonl")
                                                     .read_text(encoding="utf-8").splitlines())}
    found = {}
    for line in (RESULTS / "starter-loops-base.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        key, lang = "starter/" + row["key"], measure.primary(row["lang"])
        if ear.get(key) == "right":
            continue
        if ear.get(key) == "wrong":
            why = "by ear"
        elif row["result"].startswith("leaked"):
            why = "direction read"
        elif rule.comparable(row["heard"], row["text"]) and rule.added(row["heard"], row["text"], lang):
            why = "says more"
        elif rule.unheard(row["heard"], row["text"], lang) is None:
            continue
        elif key not in turbo:
            why = "fires, not judged"
        elif rule.unheard(turbo[key], row["text"], lang) is not None:
            why = "both Whispers"
        else:
            continue
        found[row["key"]] = {**row, "why": why, "turbo": turbo.get(key)}
    return found


def uses(rows: dict[str, dict]) -> dict[str, set[tuple[str, str]]]:
    """The (starter, loop) pairs whose last render said each take."""
    made = json.loads((SCRATCH / "showcase-made.json").read_text(encoding="utf-8"))
    last = {held["jobId"]: (starter, idea) for starter, entry in made.items()
            for idea, held in entry.get("loops", {}).items()}
    wanted = defaultdict(list)
    for key, row in rows.items():
        wanted[row["lang"], row["text"], str(row["take"]), row["direction"], row["pair"]].append(key)
    used = defaultdict(set)
    for path in SCRATCH.glob("server/model-calls.log*"):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            fields = take_fields(line)
            if fields and fields.get("rid") in last:
                asked = tuple(fields.get(name, "") for name in ("lang", "text", "take", "emotion", "pair"))
                for key in wanted.get(asked, []):
                    used[key].add(last[fields["rid"]])
    return used


def main() -> int:
    rows = faulty()
    used = uses(rows)
    named = sorted({(starter, idea, rows[key]["take"], rows[key]["text"]) for key, loops in used.items()
                    for starter, idea in loops})
    if "--retake" in sys.argv[1:]:
        for starter, idea, take, text in named:
            print(f"{starter}:{idea}:{take}:{text}")
        return 0
    for key, row in sorted(rows.items(), key=lambda one: (one[1]["why"], one[1]["lang"], one[1]["text"])):
        print(row["why"], row["lang"], row["text"], "|", row["heard"][:60], "|", row["turbo"] or "", "|",
              ", ".join(f"{starter} {idea}" for starter, idea in sorted(used.get(key, []))) or "in no loop now")
    print(f"{len(rows)} takes, {len(named)} lines, {len({one[:2] for one in named})} loops, "
          f"{len({one[0] for one in named})} starters")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
