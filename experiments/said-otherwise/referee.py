"""A stronger ear for the languages the owner cannot judge: large-v3-turbo hears each firing again.

    nice -n 15 .venv/bin/python experiments/said-otherwise/referee.py

For every row of `results/firings.jsonl` outside `goldset_task.LISTENER` (Arabic, Thai, Japanese,
Korean, …), Whisper large-v3-turbo (CTranslate2, int8, the same greedy settings as the shipped base)
transcribes the take, and the same rule at the same loose cell is run on that transcript. When turbo
hears the text as said — the rule no longer fires — base's firing was base mishearing, not the voice:
a false alarm the shipped check would cost. When turbo fires too, the take is suspect, or the language
is hard for Whisper altogether; the report keeps those transcripts side by side.

Writes `results/referee-turbo.jsonl` (resumable): key, rule, lang, text, base's and turbo's transcript,
and whether the rule fires on turbo's.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))

import goldset_task  # noqa: E402
import measure  # noqa: E402
import rules  # noqa: E402

OUT = HERE / "results" / "referee-turbo.jsonl"
MODEL = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"


def fires(row: dict, heard: str) -> bool:
    lang = measure.primary(row["lang"])
    if row["rule"] == "unheard":
        return rules.unheard(heard, row["text"], lang, measure.LOOSE_TAU)
    return bool(rules.changed(heard, row["text"], lang, measure.LOOSE_K, measure.LOOSE_THETA, measure.LOOSE_M))


def main() -> int:
    from faster_whisper import WhisperModel
    from huggingface_hub import snapshot_download

    from acervo.hearing.ear import decode

    firings = [json.loads(line) for line in (HERE / "results" / "firings.jsonl").read_text(encoding="utf-8").splitlines()]
    todo = [row for row in firings if measure.primary(row["lang"]) not in goldset_task.LISTENER
            and row["source"] != "known"]
    done = set()
    if OUT.exists():
        done = {json.loads(line)["key"] for line in OUT.read_text(encoding="utf-8").splitlines() if line}
    todo = [row for row in todo if row["key"] not in done]
    print(f"{len(todo)} firings to referee", flush=True)
    model = WhisperModel(snapshot_download(MODEL), device="cpu", compute_type="int8",
                         cpu_threads=4)
    with OUT.open("a", encoding="utf-8") as out:
        for number, row in enumerate(todo, 1):
            source = goldset_task._source(row)
            segments, _ = model.transcribe(decode(source.read_bytes()), language=measure.primary(row["lang"]),
                                           beam_size=1, temperature=0.0, condition_on_previous_text=False,
                                           without_timestamps=True, vad_filter=False)
            heard = "".join(segment.text for segment in segments).strip()
            out.write(json.dumps({"key": row["key"], "rule": row["rule"], "lang": row["lang"], "text": row["text"],
                                  "base": row["heard"], "turbo": heard, "turbo_fires": fires(row, heard)},
                                 ensure_ascii=False) + "\n")
            out.flush()
            if number % 25 == 0:
                print(f"{number}/{len(todo)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
