"""The starters' lines recorded again: does each now say its text, to base and to large-v3-turbo?

    nice -n 15 .venv/bin/python experiments/said-otherwise/after.py LIST     # resumable, free

LIST is what `faulty.py --retake` printed before `make_showcase.py --retake` ran (`ID:LOOP:TAKE:TEXT`, one
a line). Each line's take is found as that script finds it, in the call log of the loop's last render, and
heard by the shipped Whisper and by the stronger one `referee.py` uses, under the shipped rules. Writes
`results/after.jsonl`, one line a line, and prints those either still calls wrong.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src"), str(ROOT / "scripts" / "starter")]

import make_showcase as make  # noqa: E402
from acervo.hearing import ear, rule  # noqa: E402
from referee import MODEL  # noqa: E402

OUT = HERE / "results" / "after.jsonl"


def wrong(heard: str, text: str, direction: str, lang: str) -> list[str]:
    """The names of the rules that fire."""
    if not rule.comparable(heard, text):
        return []
    found = {"leaked": rule.leaked(heard, text, direction, lang), "added": rule.added(heard, text, lang),
             "unheard": rule.unheard(heard, text, lang) is not None}
    return [name for name, fired in found.items() if fired]


def main() -> int:
    from faster_whisper import WhisperModel
    from huggingface_hub import snapshot_download

    server = make.SCRATCH / "server"
    made = json.loads((make.SCRATCH / "showcase-made.json").read_text(encoding="utf-8"))
    lines: list[str] = []
    for path in sorted(server.glob("model-calls.log*"),
                       key=lambda one: -int(one.suffix[1:]) if one.suffix[1:].isdigit() else 0):
        lines += [line for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
                  if " pronounce-take outcome " in line]
    done = {}
    if OUT.exists():
        done = {(one["line"], one["recorded"]): one for one in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())}
    base = ear.WhisperEar(ear.load_pin())
    turbo = WhisperModel(snapshot_download(MODEL), device="cpu", compute_type="int8", cpu_threads=4)
    rows = []
    for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
        starter, idea, take, text = line.split(":", 3)
        recorded = make.take_recorded(lines, made[starter]["loops"][idea]["jobId"], text, int(take))
        files = make.take_files(server / "takes", recorded) if recorded else []
        if len(files) != 1:
            print(f"{line}: {len(files)} files", flush=True)
            continue
        if (line, recorded["at"]) in done:
            rows.append(done[line, recorded["at"]])
            continue
        audio, lang = files[0].read_bytes(), recorded["lang"].split("-")[0]
        segments, _ = turbo.transcribe(ear.decode(audio), language=lang, beam_size=1, temperature=0.0,
                                       condition_on_previous_text=False, without_timestamps=True, vad_filter=False)
        heard = {"base": base.hear(audio, lang), "turbo": "".join(one.text for one in segments).strip()}
        direction = recorded.get("emotion", "")
        rows.append({"line": line, "recorded": recorded["at"], "lang": recorded["lang"], "text": text,
                     "pair": recorded.get("pair"), "result": recorded.get("result"),
                     "retook": int(recorded.get("retook") or 0), **heard,
                     "base_wrong": wrong(heard["base"], text, direction, lang),
                     "turbo_wrong": wrong(heard["turbo"], text, direction, lang),
                     "file": files[0].name[:16]})
        with OUT.open("a", encoding="utf-8") as out:
            out.write(json.dumps(rows[-1], ensure_ascii=False) + "\n")
    # What is kept is the last take of each line, without those a later round replaced.
    kept = {**{one["line"]: one for one in done.values()}, **{one["line"]: one for one in rows}}
    OUT.write_text("".join(json.dumps(one, ensure_ascii=False) + "\n" for one in kept.values()), encoding="utf-8")
    for one in rows:
        if one["base_wrong"] or one["turbo_wrong"]:
            print(one["line"], "|", one["base"][:50], one["base_wrong"], "|", one["turbo"][:50], one["turbo_wrong"],
                  "|", one["result"], one["retook"])
    print(f"{len(rows)} lines: base calls {sum(bool(one['base_wrong']) for one in rows)} wrong, "
          f"turbo {sum(bool(one['turbo_wrong']) for one in rows)}, both "
          f"{sum(bool(one['base_wrong'] and one['turbo_wrong']) for one in rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
