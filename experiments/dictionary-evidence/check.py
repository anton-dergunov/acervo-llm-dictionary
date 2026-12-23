"""What compose's transcription check still catches once the model has seen the dictionary. No model is called.

    .venv/bin/python experiments/dictionary-evidence/check.py

Runs the shipped comparison over the saved answers of arm 1 (no dictionary shown) and arm 3 (what compose does
now), on the real sets (natural traps, gain, neutral), and joins it to `score.py`'s verdicts.
"""

from __future__ import annotations

import collections
from types import SimpleNamespace

import score
from evidence import RESULTS, jsonl
from read import identity

from acervo.services.capture.dictionary_check import ipa_verdict, transcription_to_judge


def main() -> None:
    verdicts, _ = score.blind()
    counts: dict[int, collections.Counter] = {1: collections.Counter(), 3: collections.Counter()}
    for answer in jsonl(RESULTS / "answers.jsonl"):
        if answer["arm"] not in counts or answer["set"] not in ("trap", "gain", "neutral"):
            continue
        if answer["outcome"] == "unparsed" or not answer["ipa"]:
            continue
        at = (answer["vocabulary"], answer["key"])
        item = score.ITEMS[answer["set"]][at]
        kind = score.classify(answer["set"], item, answer["ipa"])
        read = verdicts.get(identity("read", *at, answer["ipa"]))
        if kind in ("right", "stress unmarked") or (kind != "copied" and read == "accepted"):
            label = "right"
        else:
            label = "wrong" if kind == "copied" or read == "refused" else "unsure"
        found = [SimpleNamespace(key=entry["key"], articles=[{"ipas": entry["ipas"]}]) for entry in item["entries"]]
        judged = transcription_to_judge(item["headword"], answer["ipa"], found)
        flagged = judged is not None and ipa_verdict(*judged).kind == "mismatch"
        counts[answer["arm"]][label, flagged] += 1
    for arm, count in counts.items():
        print(f"arm {arm}: " + "; ".join(
            f"{label} {count[label, True] + count[label, False]}, flagged {count[label, True]}"
            for label in ("wrong", "right", "unsure")))


if __name__ == "__main__":
    main()
