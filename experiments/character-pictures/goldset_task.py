"""Choosing the full run's pictures in goldset, the owner's labelling server and tablet app.

goldset holds the choices: one page per character, its pictures side by side in an order shuffled
per character (no model named), ★ on the best, "✎ touch up by hand" for a chosen picture that needs
a small edit, or "↻ none good — redraw" with a note. Every tap is kept on the tablet until the server
has it, and any choice can be changed later.

    export GOLDSET=<path to goldset>/bin/goldset      # or put goldset's bin/ on PATH
    .venv/bin/python experiments/character-pictures/goldset_task.py push   # build the task, publish it
    .venv/bin/python experiments/character-pictures/goldset_task.py pull   # the choices -> out/full/choices.json

`build` writes the task folder `out/full/goldset/acervo-character-pictures/` (items, the page from
`goldset_ui/`, and `data/` as symlinks to the pictures; `push` copies what they point at). `push`
builds, then publishes; labels on the server are never touched by it. After `run.py batch --redraw`
draws new takes, `push` again: they appear beside the old ones, marked "new", and the character is
to choose again.

`pull` fetches the label log and converts each character's latest decision into the
`choices.json` shape `run.py batch --redraw` and `run.py report` read:
`{best, touchUp, redraw, redrawFrom?, note, at}`. The full log is copied to
`results/full/goldset-labels.jsonl`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import run

TASK_ID = "acervo-character-pictures"
ROOT = run.OUT / "goldset"
TASK = ROOT / TASK_ID
LABELS = ROOT / "labels"
UI = run.HERE / "goldset_ui"


def _goldset() -> str:
    found = os.environ.get("GOLDSET") or shutil.which("goldset")
    if not found:
        sys.exit("goldset is not found: set GOLDSET to the path of goldset's bin/goldset, "
                 "or put that directory on PATH.")
    return found


def _picture_file(index: int, take: str) -> str:
    return f"data/{index}/{take.replace('/', '-')}.webp"


def detail(character: str, script: dict[str, Any]) -> dict[str, Any]:
    """What the page shows once a character is open: its stroke script, history and outlines."""
    outlines = run._strokes(character)["strokes"]
    return {
        "lines": [{"where": str(line.get("where") or "").strip(), "part": str(line.get("part") or "").strip()}
                  for line in script.get("strokes") or []],
        "history": str(script.get("history") or "").strip(),
        "colours": [run.COLOURS[i % len(run.COLOURS)][1] for i in range(len(outlines))],
        "outlines": outlines,
    }


def items() -> list[tuple[dict[str, Any], str]]:
    """One item per character with pictures, in catalogue order (most popular first), each with
    the text of its detail file.

    The detail (stroke script and outlines) is not in the item: for every character it comes to
    3 MB, and the page keeps the items on the tablet for opening offline. It is a data file per
    character, named by a digest of its text, so a revised script is a new file.
    """
    scripts = run._scripts()
    found = []
    for index, entry in enumerate(run.catalogue()):
        character = entry["character"]
        takes = run.drawn_pictures(character)
        if not takes:
            continue
        script = scripts.get(character) or {}
        text = json.dumps(detail(character, script), ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha256(text.encode()).hexdigest()[:12]
        found.append(({
            "id": character,
            "index": index,
            "group": entry["group"],
            "takes": takes,
            # Takes after this one, by `redrawModel`, are new to an owner who asked for a redraw.
            "newest": max(run.drawn_takes(character) or [0]),
            "redrawModel": run.MODEL.id,
            "definition": entry.get("definition") or "",
            "hint": entry.get("hint") or "",
            "type": entry.get("type") or "",
            "object": str(script.get("object") or "").strip(),
            "pictures": {take: _picture_file(index, take) for take in takes},
            "strokes": f"data/{index}/strokes.png",
            "detail": f"data/{index}/detail-{digest}.json",
        }, text))
    return found


def _link(path: Path, target: Path) -> None:
    target = target.resolve()
    if path.is_symlink() and Path(os.readlink(path)) == target:
        return
    if path.exists() or path.is_symlink():
        path.unlink()
    path.symlink_to(target)


def _write_if_changed(path: Path, text: str) -> None:
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def build(task: Path = TASK) -> list[dict[str, Any]]:
    """Write the task folder. Data files keep their names for good (goldset caches them forever):
    a picture is `<model>-<take>.webp`, and a take is never redrawn under the same number."""
    built = items()
    listed = [item for item, _ in built]
    (task / "ui").mkdir(parents=True, exist_ok=True)
    data = task / "data"
    data.mkdir(exist_ok=True)
    wanted: set[Path] = set()
    for item, text in built:
        character, folder = item["id"], data / str(item["index"])
        folder.mkdir(exist_ok=True)
        for take, relative in item["pictures"].items():
            path = task / relative
            _link(path, run.picture_of(character, take))
            wanted.add(path)
        path = task / item["strokes"]
        _link(path, run.reference(character))
        wanted.add(path)
        path = task / item["detail"]
        _write_if_changed(path, text)
        wanted.add(path)
    # Anything else under data/ is left over from an earlier build: push mirrors the folder.
    for path in sorted(data.rglob("*"), reverse=True):
        if path.is_symlink() or path.is_file():
            if path not in wanted:
                path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    _write_if_changed(task / "task.json", json.dumps({
        "id": TASK_ID,
        "title": "Character pictures",
        "description": "Pick the best picture of each character, mark it for a touch-up, or ask for a redraw.",
        "source_repo": "acervo-llm-dictionary",
        "target": len(listed),
        "state": "active",
        "order": "file",
        "progress_by": "group",
        "created": "2026-12-07",
    }, ensure_ascii=False, indent=1) + "\n")
    _write_if_changed(task / "items.jsonl",
                      "".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n" for item in listed))
    for page in UI.iterdir():
        if page.is_file():
            shutil.copy(page, task / "ui" / page.name)
    pictures = sum(len(item["takes"]) for item in listed)
    size = (task / "items.jsonl").stat().st_size
    print(f"{len(listed)} characters, {pictures} pictures -> {task} (items.jsonl {size // 1024} KB)")
    return listed


def convert(latest: dict[str, dict[str, Any]], takes: dict[str, list[str]]) -> dict[str, dict[str, Any]]:
    """Each character's latest decision, in the shape of `choices.json`. A withdrawn one is left out.

    The page sets the status from the value: `flag` asks for a redraw, `done` is a ★ (with or
    without a touch-up), `skip` keeps a note with no decision yet.
    """
    choices: dict[str, dict[str, Any]] = {}
    for character, event in latest.items():
        status = event.get("status")
        if status == "cleared":
            continue
        if character not in takes:
            sys.exit(f"{character} has a choice in goldset but no pictures here; pull from the right "
                     "task, or draw its pictures again.")
        value = event.get("value") or {}
        best = str(value.get("best") or "")
        if best and best not in takes[character]:
            sys.exit(f"{character}: the chosen picture {best} is not one of its pictures "
                     f"({', '.join(takes[character])}).")
        redraw = status == "flag" and bool(value.get("redraw"))
        entry: dict[str, Any] = {"best": best, "touchUp": bool(best and value.get("touchUp")),
                                 "redraw": redraw, "note": str(value.get("note") or "")}
        if redraw:
            entry["redrawFrom"] = int(value.get("redrawFrom") or 0)
        entry["at"] = event.get("cts") or event.get("ts") or ""
        choices[character] = entry
    return choices


def pull() -> None:
    LABELS.mkdir(parents=True, exist_ok=True)
    subprocess.run([_goldset(), "pull", TASK_ID, "--to", str(LABELS)], check=True)
    latest_path = LABELS / f"{TASK_ID}.latest.json"
    if not latest_path.exists():
        sys.exit("No choices in goldset yet.")
    latest = json.loads(latest_path.read_text(encoding="utf-8"))
    takes = {entry["character"]: pictures for entry in run.catalogue()
             if (pictures := run.drawn_pictures(entry["character"]))}
    choices = convert(latest, takes)
    temporary = run.OUT / "choices.json.tmp"
    temporary.write_text(json.dumps(choices, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(run.OUT / "choices.json")
    run.RESULTS.mkdir(parents=True, exist_ok=True)
    shutil.copy(LABELS / f"{TASK_ID}.jsonl", run.RESULTS / "goldset-labels.jsonl")
    chosen = sum(1 for c in choices.values() if c["best"] and not c["redraw"])
    print(f"{len(choices)} characters with a decision: {chosen} chosen "
          f"({sum(1 for c in choices.values() if c['touchUp'])} to touch up), "
          f"{sum(1 for c in choices.values() if c['redraw'])} to redraw -> {run.OUT / 'choices.json'}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=["build", "push", "pull"],
                        help="build the task folder; build and publish it; fetch the choices")
    args = parser.parse_args(argv)
    if args.command == "pull":
        pull()
        return
    build()
    if args.command == "push":
        subprocess.run([_goldset(), "push", str(TASK)], check=True)


if __name__ == "__main__":
    main()
