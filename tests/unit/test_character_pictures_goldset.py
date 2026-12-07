"""The character-pictures goldset task: the folder it builds, and choices converted back.

The experiment's scripts import each other as top-level modules, so its directory goes on the path.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiments" / "character-pictures"))

import goldset_task  # noqa: E402
import run  # noqa: E402

TAKES = {"人": ["nano-banana-2/3", "nano-banana-2.1/1", "nano-banana-2.1/2"], "大": ["nano-banana-2.1/1"]}


def _event(status: str, value: dict | None, cts: str = "2026-12-08T10:00:00.000Z") -> dict:
    return {"item": "人", "status": status, "value": value, "cts": cts}


def test_each_decision_becomes_its_choices_entry():
    latest = {
        "人": _event("done", {"best": "nano-banana-2.1/2", "touchUp": True, "redraw": False, "note": "sun too small"}),
        "大": _event("flag", {"best": "", "redraw": True, "redrawFrom": 6, "note": "arms not wide"}),
    }
    choices = goldset_task.convert(latest, TAKES)
    assert choices["人"] == {"best": "nano-banana-2.1/2", "touchUp": True, "redraw": False,
                             "note": "sun too small", "at": "2026-12-08T10:00:00.000Z"}
    assert choices["大"] == {"best": "", "touchUp": False, "redraw": True, "redrawFrom": 6,
                             "note": "arms not wide", "at": "2026-12-08T10:00:00.000Z"}


def test_a_redraw_may_keep_its_star_and_a_note_alone_is_kept():
    choices = goldset_task.convert({
        "人": _event("flag", {"best": "nano-banana-2/3", "redraw": True, "redrawFrom": 2, "note": ""}),
        "大": _event("skip", {"best": "", "redraw": False, "note": "look again"}),
    }, TAKES)
    assert choices["人"]["best"] == "nano-banana-2/3" and choices["人"]["redraw"] is True
    assert choices["大"] == {"best": "", "touchUp": False, "redraw": False, "note": "look again",
                             "at": "2026-12-08T10:00:00.000Z"}


def test_a_withdrawn_choice_is_left_out_and_touch_up_needs_a_star():
    choices = goldset_task.convert({
        "人": _event("cleared", None),
        "大": _event("skip", {"best": "", "touchUp": True, "note": "x"}),
    }, TAKES)
    assert "人" not in choices
    assert choices["大"]["touchUp"] is False


def test_a_star_on_a_picture_that_does_not_exist_is_refused():
    with pytest.raises(SystemExit, match=r"人: the chosen picture nano-banana-2.1/9 is not one of its pictures"):
        goldset_task.convert({"人": _event("done", {"best": "nano-banana-2.1/9"})}, TAKES)


def test_a_choice_for_a_character_without_pictures_is_refused():
    with pytest.raises(SystemExit, match="山 has a choice in goldset but no pictures here"):
        goldset_task.convert({"山": _event("done", {"best": "nano-banana-2.1/1"})}, TAKES)


@pytest.fixture
def drawn(tmp_path, monkeypatch):
    out = tmp_path / "out"
    for take in (1, 2):
        picture = run.picture_path("人", "nano-banana-2.1", "edit", take).relative_to(run.OUT)
        (out / picture).parent.mkdir(parents=True, exist_ok=True)
        (out / picture).write_bytes(b"webp %d" % take)
    reference = tmp_path / "人.png"
    reference.write_bytes(b"png")
    monkeypatch.setattr(run, "OUT", out)
    monkeypatch.setattr(run, "catalogue", lambda: (
        {"character": "大", "group": "g1", "definition": "big", "hint": "a man", "type": "pictographic"},
        {"character": "人", "group": "g1", "definition": "person", "hint": "a man", "type": "pictographic"},
    ))
    monkeypatch.setattr(run, "_scripts", lambda: {"人": {
        "object": "a person walking", "history": "A person seen from the side.",
        "strokes": [{"where": "the left sweep", "part": "the body"}, {"where": "the right sweep", "part": "the legs"}]}})
    monkeypatch.setattr(run, "_strokes", lambda character: {"strokes": ["M 1 1 L 2 2", "M 3 3 L 4 4"]})
    monkeypatch.setattr(run, "reference", lambda character: reference)
    return tmp_path


def test_build_writes_one_item_per_drawn_character_with_its_files(drawn):
    task = drawn / "task"
    stale = task / "data" / "7" / "old.webp"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"left over")
    goldset_task.build(task)

    lines = (task / "items.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1                              # 大 has no pictures
    item = json.loads(lines[0])
    assert item["id"] == "人" and item["index"] == 1 and item["newest"] == 2
    assert item["takes"] == ["nano-banana-2.1/1", "nano-banana-2.1/2"]
    assert item["pictures"]["nano-banana-2.1/2"] == "data/1/nano-banana-2.1-2.webp"
    assert (task / item["pictures"]["nano-banana-2.1/2"]).read_bytes() == b"webp 2"
    assert (task / item["strokes"]).read_bytes() == b"png"
    detail = json.loads((task / item["detail"]).read_text(encoding="utf-8"))
    assert detail["lines"][1] == {"where": "the right sweep", "part": "the legs"}
    assert detail["outlines"] == ["M 1 1 L 2 2", "M 3 3 L 4 4"]
    assert "lines" not in item and "outlines" not in item   # kept small: the tablet stores the items
    assert not stale.exists() and not stale.parent.exists()
    meta = json.loads((task / "task.json").read_text(encoding="utf-8"))
    assert meta["id"] == "acervo-character-pictures" and meta["target"] == 1
    assert (task / "ui" / "index.html").is_file()


def test_a_revised_script_is_a_new_detail_file(drawn, monkeypatch):
    task = drawn / "task"
    first = goldset_task.build(task)[0]["detail"]
    monkeypatch.setattr(run, "_scripts", lambda: {"人": {"object": "a person", "history": "revised", "strokes": []}})
    second = goldset_task.build(task)[0]["detail"]
    assert first != second
    assert not (task / first).exists() and (task / second).exists()
