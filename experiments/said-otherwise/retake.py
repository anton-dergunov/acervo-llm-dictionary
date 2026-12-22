"""How often does asking again put a wrong take right, and how many times is it worth asking?

    nice -n 15 .venv/bin/python experiments/said-otherwise/retake.py          # paid, resumable
    .venv/bin/python experiments/said-otherwise/retake.py --report            # the table only, free

Every starter loop take known to be wrong — judged `retake` or `keep` by ear (`results/labels.json`), or
kept with its direction read aloud (`leaked-kept`, `leaked-twice` in the call log) — is asked for again,
as the take route asks (`prompts/acervo_pronounce_take.md`), and heard with the shipped Whisper and the
shipped rules (`acervo.hearing.check`), in three arms:

- `same`, `TRIES` times: the model and voice that read it wrong, with the same direction;
- `other`, `OTHER` times: the other directed model in the same voice (both have Achernar), with the same
  direction, since a line one model cannot say with a given direction may be one the other can;
- `neutral`, once, where the first of `other` failed or all of `same` did: the first model with only the
  accent sent, which is what the route sends a line with no feeling.

The takes of a line are independent, so any order of asking is counted from them. Writes
`results/retakes.jsonl`, one line a take; the audio goes under `out/retakes/`, ignored. The voices are
`providers.local.json`'s; each model is asked one line at a time, waiting out its per-minute allowance.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from acervo import hearing  # noqa: E402
from acervo.hearing import rule  # noqa: E402
from acervo.models.errors import ChainExhausted  # noqa: E402
from acervo.models.local import load_local  # noqa: E402
from acervo.pronunciation import encode, speak as speaking  # noqa: E402

RESULTS = HERE / "results"
OUT = RESULTS / "retakes.jsonl"
AUDIO = HERE / "out" / "retakes"
TRIES = 3
OTHER = 2
MODELS = ("vertex:gemini-3.1-flash-tts-preview", "vertex:gemini-2.5-flash-tts")
WAITS = (8,) * 30


def known_wrong() -> list[dict]:
    labels = json.loads((RESULTS / "labels.json").read_text(encoding="utf-8"))
    rows = []
    for line in (RESULTS / "starter-loops-base.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        verdict = labels.get("starter/" + row["key"], {}).get("verdict")
        if verdict in ("retake", "keep"):
            rows.append({**row, "why": "by ear"})
        elif row["result"].startswith("leaked"):
            rows.append({**row, "why": "direction read"})
    return rows


def prompt(name: str) -> str:
    return (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def say(row: dict, direction: str, catalogue) -> bytes:
    provider, _, model = row["pair"].partition(":")
    template = prompt("acervo_pronounce_take") if direction else prompt("acervo_pronounce_accent")
    style = speaking.direction(template, direction, row["lang"])
    for wait in (*WAITS, None):
        try:
            spoken = speaking.speak(row["text"], row["lang"], chosen=[(provider, model)], catalogue=catalogue,
                                    style=style, voice=lambda *_: row["voice"], caller="pronounce-take")
            return encode.master(spoken.result.data, spoken.result.mime)[0]
        except ChainExhausted:
            if wait is None:
                raise
            time.sleep(wait)
    raise AssertionError("unreachable")


def done() -> list[dict]:
    return [json.loads(line) for line in OUT.read_text(encoding="utf-8").splitlines()] if OUT.exists() else []


def report() -> None:
    takes: dict[str, dict[tuple[str, int], bool]] = defaultdict(dict)
    about = {}
    heard = defaultdict(list)
    for one in done():
        about[one["key"]] = one
        # Judged afresh from the transcript, so the table is always the shipped rules'.
        lang = one["lang"].split("-")[0]
        takes[one["key"]][one["arm"], one["try"]] = (
            not rule.leaked(one["heard"], one["text"], one["direction"], lang)
            and not rule.added(one["heard"], one["text"], lang) and rule.unheard(one["heard"], one["text"], lang) is None)
        heard[one["key"], one["arm"]].append(one["heard"][:45])
    needed = [("same", t) for t in range(TRIES)] + [("other", t) for t in range(OTHER)]
    whole = [key for key in takes if all(one in takes[key] for one in needed)]
    print(f"{len(whole)} lines with every take, of {len(takes)}\n")
    for asked in MODELS:
        mine = [key for key in whole if about[key]["first"] == asked]
        for arm, times in (("same", TRIES), ("other", OTHER)):
            print(f"first read wrong by {asked}, {arm}: "
                  f"{sum(takes[k][arm, t] for k in mine for t in range(times))} of {len(mine) * times} takes right")
    alone = [right for key in takes for (arm, _), right in takes[key].items() if arm == "neutral"]
    print(f"neutral, where same failed every time: {sum(alone)} of {len(alone)} takes right\n")
    plans = {"same": needed[:1], "same ×2": needed[:2], "same ×3": needed[:3], "other": needed[3:4],
             "same, other": [needed[0], needed[3]], "other ×2": needed[3:5],
             "other, neutral": [needed[3], ("neutral", 0)], "same, same, other": [*needed[:2], needed[3]], "same, other ×2": [needed[0], *needed[3:5]]}
    print("| retakes | all | *angry* | the rest |\n| --- | --- | --- | --- |")
    for name, plan in plans.items():
        cells = []
        for chosen in (whole, [k for k in whole if about[k]["text"] == "angry"],
                       [k for k in whole if about[k]["text"] != "angry"]):
            right = sum(any(takes[k].get(one, False) for one in plan) for k in chosen)
            cells.append(f"{right} of {len(chosen)} ({right / max(1, len(chosen)):.0%})")
        print(f"| {name} | " + " | ".join(cells) + " |")
    print()
    for key in whole:
        if not any(takes[key][one] for one in needed[:3]):
            print("same never right:", about[key]["lang"], about[key]["text"], heard[key, "same"],
                  "other:", heard[key, "other"], "neutral:", heard[key, "neutral"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--report", action="store_true")
    if parser.parse_args().report:
        report()
        return 0
    rows = known_wrong()
    have = {(one["key"], one["arm"], one["try"]): one["right"] for one in done()}
    catalogue = load_local()
    AUDIO.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    print(f"{len(rows)} lines known wrong", flush=True)

    def one(row: dict, arm: str, number: int) -> bool:
        key = (row["key"], arm, number)
        if key in have:
            return have[key]
        pair = row["pair"] if arm != "other" else next(model for model in MODELS if model != row["pair"])
        audio = say({**row, "pair": pair}, "" if arm == "neutral" else row["direction"], catalogue)
        (AUDIO / f"{row['key']}-{arm}-{number}.flac").write_bytes(audio)
        found = hearing.check(hearing.shared(), audio, row["lang"], row["text"], row["direction"])
        right = not found.leaked and not found.added and found.unheard is None
        with lock:
            have[key] = right
            with OUT.open("a", encoding="utf-8") as out:
                out.write(json.dumps({"key": row["key"], "arm": arm, "try": number, "why": row["why"],
                                      "lang": row["lang"], "text": row["text"], "direction": row["direction"],
                                      "first": row["pair"], "pair": pair, "heard": found.heard,
                                      "leaked": list(found.leaked), "added": list(found.added),
                                      "unheard": found.unheard, "right": right},
                                     ensure_ascii=False) + "\n")
        return right

    def ask(model: str) -> None:
        """Everything this model is asked for: its own lines again, and the other's."""
        for number, row in enumerate(rows, 1):
            if row["pair"] == model:
                if not any([one(row, "same", t) for t in range(TRIES)]):
                    one(row, "neutral", 0)
                elif have.get((row["key"], "other", 0)) is False:
                    one(row, "neutral", 0)
            else:
                for t in range(OTHER):
                    one(row, "other", t)
            print(f"{model} {number}/{len(rows)}", flush=True)

    with ThreadPoolExecutor(len(MODELS)) as pool:
        list(pool.map(ask, MODELS))
    report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
