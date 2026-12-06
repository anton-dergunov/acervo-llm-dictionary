"""Checks of the apparatus: .venv/bin/python -m pytest experiments/writer-faults"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import calibrate  # noqa: E402
import common  # noqa: E402
import gcp  # noqa: E402
import judge  # noqa: E402


def entries():
    return {e["id"]: e for e in common.jsonl(HERE / "inputs.jsonl")}


def test_overlap_matches_a_quote_inside_its_line():
    line = "أَنَا سَعِيد. لَا تَكُنْ حَزِين."
    assert calibrate.overlaps("لَا تَكُنْ حَزِين", line)
    assert calibrate.overlaps("Это была большая рыжая собака с серьезным лицом", "Это была большая рыжая собака с серьезным лицом.")
    assert not calibrate.overlaps("El perro corrió", "La boda de Clara era muy elegante.")


def test_baseline_loop_prompt_is_lexibeats_own():
    entry = entries()["ko-KR/getting-around-town"]
    own = common.lb_script.prompt(common.loop_need(entry), common.loop_items(entry, False),
                                  source_language=common.Language(**entry["loop"]["source_language"]),
                                  target_language=common.Language(**entry["loop"]["target_language"]))
    assert common.loop_prompt(entry, "baseline").startswith(own)
    assert "## The reader" in common.loop_prompt(entry, "baseline")


def test_story_prompt_ends_with_the_request():
    entry = entries()["es-MX/a-dog-at-the-wedding"]
    prompt = common.story_prompt(entry, "baseline")
    head, request = prompt.split("\n\n## The request\n\n")
    assert head.startswith(common.STORY_PROMPT.read_text(encoding="utf-8"))
    assert "## The reader" in head
    assert [w["lexemeId"] for w in json.loads(request)["words"]] == [w["id"] for w in entry["story"]["words"]]


def test_guard_refuses_a_shell_override(monkeypatch, tmp_path):
    adc = tmp_path / "adc.json"
    adc.write_text("{}")
    pin = {"VERTEX_ACCOUNT": "learner@account.example.com", "VERTEX_PROJECT": "p1",
           "GOOGLE_APPLICATION_CREDENTIALS": str(adc), "CLOUDSDK_ACTIVE_CONFIG_NAME": "c1"}
    monkeypatch.setenv("VERTEX_PROJECT", "p2")
    with pytest.raises(gcp.Refused):
        gcp.pinned(pin)


def test_answers_are_read_or_refused():
    assert judge.parse_answer('{"faults": []}') == []
    got = judge.parse_answer('```json\n{"faults": [{"category": "odd", "severity": 2, "quote": "x"}]}\n```')
    assert got[0]["category"] == "new:odd"
    assert judge.parse_answer("no") is None


def test_families_split_language_from_craft():
    assert {common.family(c) for c in ("calque", "grammar", "word_form", "wrong_sense", "translation")} == {"language"}
    assert {common.family(c) for c in ("story_shape", "ending", "title", "frame", "new:missing_word")} == {"craft"}
    # Every category a judge may use has a family, and the rubric names the same language set.
    rubric = (HERE / "rubric-v3.md").read_text(encoding="utf-8")
    language_line = rubric.split("- **Language**", 1)[1].split("- **Craft**", 1)[0]
    named = {c for c in judge.CATEGORIES if f"`{c}`" in language_line}
    assert named == {c for c in judge.CATEGORIES if common.family(c) == "language"}


def test_is_story_is_read_when_given():
    import judge_claude
    assert judge_claude.is_story('{"faults": [], "is_story": false}') is False
    assert judge_claude.is_story('```json\n{"faults": [], "is_story": true}\n```') is True
    assert judge_claude.is_story('{"faults": []}') is None


def test_v4_drops_the_adjective_hint_and_keeps_the_group_rule():
    entry = entries()["es-MX/a-storm-at-home"]
    prompt = common.loop_prompt(entry, "v4")
    assert "easiest place for an adjective" not in prompt
    assert "Each beat uses exactly the 2 words of its own group" in prompt
