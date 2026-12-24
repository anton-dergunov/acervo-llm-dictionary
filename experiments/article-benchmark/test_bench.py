"""Checks of the apparatus: .venv/bin/python -m pytest experiments/article-benchmark"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402

from acervo.services import prompts  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_prompts():
    prompts._cache.clear()
    yield
    prompts._cache.clear()


def fault(category: str, severity: int = 3) -> dict:
    return {"severity": severity, "category": category, "path": "notes[0]", "quote": "", "why": ""}


def test_the_words_are_the_ones_their_seed_draws():
    calibration = bench.draw_calibration()
    assert calibration == json.loads(bench.CALIBRATION.read_text(encoding="utf-8"))
    assert bench.draw_words(calibration) == bench.words()


def test_two_hundred_words_ten_a_vocabulary_none_of_them_in_the_judges_check():
    words = bench.words()
    calibration = json.loads(bench.CALIBRATION.read_text(encoding="utf-8"))
    assert set(collections.Counter(w["vocabulary"] for w in words).values()) == {10}
    assert len({w["id"] for w in words}) == 200
    assert not {w["id"] for w in words} & {r["id"] for r in calibration}
    assert sum(bool(r["known"]) for r in calibration) == 30
    assert len({r["id"].split("/")[0] for r in calibration if r["known"]}) == 20


def test_a_request_is_a_typed_words_without_the_starters_hint(tmp_path):
    folder = bench.prompt_folder(bench.PROMPT)
    for word in bench.words()[:20]:
        system, user, *_ = bench.request_for(word, folder, bench.topics())
        assert system.startswith(bench.PROMPT.read_text(encoding="utf-8").strip())
        assert f"Headword: {word['headword']}" in user
        assert "asks specifically" not in user and "already files these" not in user


def test_another_prompt_reaches_the_request_and_a_second_one_is_refused(tmp_path):
    other = tmp_path / "other.md"
    other.write_text("Write the article in one line.", encoding="utf-8")
    folder = bench.prompt_folder(other)
    system, *_ = bench.request_for(bench.words()[0], folder, bench.topics())
    assert system.startswith("Write the article in one line.")
    with pytest.raises(SystemExit):
        bench.prompt_folder(bench.PROMPT)


def reply(**changes) -> dict:
    return {"headword": "la carta", "lemma": "carta", "pos": "noun", "ipa": "/ˈkaɾta/", "gender": "feminine",
            "shortGloss": "letter", "primaryGloss": "letter", "notes": [], "topics": [],
            "senses": [{"definition": "A written message sent to someone.", "domain": "mail",
                        "glosses": [{"lang": "en", "terms": ["letter"]}], "examples": []}], **changes}


def drafted(parsed):
    word = next(w for w in bench.words() if w["headword"] == "la carta")
    _, _, check, resolution, vocabulary = bench.request_for(word, bench.prompt_folder(bench.PROMPT), bench.topics())
    return bench.judged_by_compose(parsed, check, resolution, vocabulary, bench.topics())


def test_a_refused_answer_is_still_judged_when_a_draft_can_be_built():
    assert drafted(reply())[0]["outcome"] == "passed"
    verdict, draft = drafted(reply(notes=["Это слово значит письмо, а не карту."]))
    assert verdict["outcome"] == "unusable" and draft["notes"]
    assert drafted(None)[1] is None and drafted({"senses": []})[1] is None


def test_the_judge_is_not_told_who_wrote_the_article():
    _, draft = drafted(reply())
    asked = bench.question("es-MX/la-carta-noun-6a131090", draft).lower()
    assert "la carta" in asked
    for name in ("gemini", "flash", "article-benchmark", "vertex"):
        assert name not in asked


def test_the_purse_counts_what_is_in_flight():
    purse = bench.Purse(1.0, 0.5)
    assert purse.take(0.3) and not purse.take(0.3)
    purse.settle(0.3, 0.01)
    assert purse.take(0.3)


def test_transcriptions_and_readings_are_counted_apart():
    faults = [fault("note.false"), fault("field.ipa"), fault("field.reading"), fault("note.filler", 2)]
    assert [bench.count(faults, m) for m in ("serious", "all", "rule")] == [1, 2, 2]


def test_a_difference_is_paired_by_word_against_the_mean_of_the_runs():
    none, one = [], [fault("note.false")]
    a, b = {"x": one, "y": one}, {"x": none, "y": one}
    assert bench.difference([a, b], {"x": none, "y": none}, "serious")[0] == pytest.approx(-0.75)
    mean, low, high = bench.bootstrap([(1, 0)] * 50)
    assert (mean, low, high) == (-1, -1, -1)


def test_runs_asked_different_messages_are_not_compared():
    with pytest.raises(SystemExit):
        bench.same_requests({"a": {"x": {"user": "1"}}, "b": {"x": {"user": "2"}}})


def test_a_reply_that_is_not_the_object_is_asked_again():
    assert bench.read_faults("nothing wrong") is None
    assert bench.read_faults('{"faults": [{"category": "note.false"}]}') is None
    assert bench.read_faults('```json\n{"faults": []}\n```') == []
    assert bench.read_faults(json.dumps({"faults": [fault("odd")]}))[0]["category"] == "new:odd"


def test_another_word_list_can_be_written(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bench, "RUNS", tmp_path / "runs")
    some = tmp_path / "some.json"
    some.write_text(json.dumps(bench.words()[:3], ensure_ascii=False), encoding="utf-8")
    assert bench.main(["write", "--name", "x", "--model", "m", "--words", str(some), "--dry-run"]) == 0
    assert "3 to write" in capsys.readouterr().out
    assert not (tmp_path / "runs").exists()


def test_a_reference_reaches_the_request_under_its_treatment(tmp_path, monkeypatch):
    listed = bench.words(bench.HERE / "lists" / "dictionary-reference.json")
    monkeypatch.setattr(bench, "REFERENCES", tmp_path / "references.json")
    with pytest.raises(SystemExit):
        bench.bodies(listed, "expand")
    bench.REFERENCES.write_text(json.dumps({w["id"]: f"## A dictionary\n{w['lemma']}" for w in listed}), encoding="utf-8")
    folder, word = bench.prompt_folder(bench.PROMPT), listed[0]
    asked = {mode: bench.request_for(word, folder, [], bench.bodies(listed, mode).get(word["id"]))[1]
             for mode in (None, "faithful", "expand")}
    assert "Reference entry" not in asked[None]
    assert "STAY CLOSE" in asked["faithful"] and "FILL IN THE GAPS" in asked["expand"]
    assert all(f"## A dictionary\n{word['lemma']}" in asked[mode] for mode in ("faithful", "expand"))
    with pytest.raises(SystemExit):
        bench.bodies([{"id": "es-ES/none"}], "expand")


def test_the_blind_reading_is_unblinded_by_the_order_shown():
    import read_references as reading
    word = reading.WORDS[0]
    assert sorted(reading.order(word)) == sorted(reading.VERSIONS) and len({tuple(reading.order(w)) for w in reading.WORDS}) > 1
    best = reading.score({word: {"best": "B", "worst": "no difference"}})
    assert best == {"best": {reading.order(word)[1]: 1}, "worst": {"no difference": 1}}
