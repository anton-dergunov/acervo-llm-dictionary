"""Where a Japanese word's pitch falls (`docs/features/articles.md`, "Readings")."""

from __future__ import annotations

import importlib.util
import io
import json
import urllib.error
from pathlib import Path

import pytest

from acervo.services.accents import accent_in

ROOT = Path(__file__).resolve().parents[3]
PIN = ROOT / "deploy" / "acervo" / "accents" / "pin.json"
DATASET = "kanjium@test"
LINES = [
    ("箸", "はし", "1"), ("橋", "はし", "2"), ("端", "はし", "0"), ("卵", "たまご", "2,0"), ("レモン", "", "1,0"),
    ("二つ", "ふたつ", "(副)0,(名)3"), ("林檎", "りんご", "0"), ("苹果", "りんご", "0"),
    ("勉強", "べんきょう", "0"), ("料理", "りょうり", "1"), ("要らん", "いらん", "0"),
]


def fetcher():
    spec = importlib.util.spec_from_file_location("accents_fetch", PIN.parent / "fetch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def held(server, tmp_path, monkeypatch):
    directory = tmp_path / "accents"
    directory.mkdir()
    (directory / "dataset.json").write_text(json.dumps({"dataset": DATASET}))
    assert fetcher().write_table(directory / "accents.sqlite", "\n".join("\t".join(line) for line in LINES)) == len(LINES)
    monkeypatch.setattr(server.settings, "accents_path", directory)
    return server


def ask(server, *words: tuple) -> list[int | None]:
    answer = server.post("/accents", {"words": [
        dict(zip(("headword", "reading", "pos"), word, strict=False)) for word in words]})
    assert answer.status_code == 200, answer.text
    assert answer.json()["data"]["dataset"] == DATASET
    return answer.json()["data"]["accents"]


def activity_lines(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name == "acervo.activity"]


def test_a_word_is_found_by_its_reading_and_the_first_of_several_accents_is_given(held):
    assert ask(held, ("箸", "はし"), ("橋", "はし"), ("端", "はし"), ("卵", "たまご"), ("レモン",), ("箸", "ハシ")) \
        == [1, 2, 0, 2, 1, 1]


def test_accents_listed_by_part_of_speech_give_the_words_own_or_none(held):
    assert ask(held, ("二つ", "ふたつ", "adv"), ("二つ", "ふたつ", "noun"), ("二つ", "ふたつ", "verb"), ("二つ", "ふたつ")) \
        == [0, 3, None, None]
    assert accent_in("(形動)0,(副;名)1,2", "noun") == 1
    assert accent_in("(副)1,0,(形動)0", "adj") == 0


def test_a_hiragana_word_takes_the_accent_of_what_is_said_that_way_when_all_agree(held):
    assert ask(held, ("りんご",), ("はし",)) == [0, None]


def test_a_katakana_word_does_not_take_a_native_words_accent(held):
    assert ask(held, ("イラン",), ("リンゴ",)) == [None, None]


def test_a_noun_with_suru_is_said_with_the_nouns_accent(held):
    assert ask(held, ("勉強する", "べんきょうする", "verb"), ("料理する", "りょうりする", "verb")) == [0, 1]


def test_a_word_it_does_not_know_is_ordinary_and_writes_no_line(held, caplog):
    with caplog.at_level("INFO", logger="acervo.activity"):
        assert ask(held, ("女の人", "おんなのひと"), ("箸", "ちょ"), ("Tシャツ",)) == [None, None, None]
    assert not any("accent" in line for line in activity_lines(caplog))


def test_a_server_built_without_the_accents_says_so_and_writes_it_down(server, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(server.settings, "accents_path", tmp_path / "nowhere")
    with caplog.at_level("WARNING", logger="acervo.activity"):
        answer = server.post("/accents", {"words": [{"headword": "箸"}]})
    assert answer.status_code == 503
    assert answer.json()["error"]["code"] == "accents_unavailable"
    assert any("code=accents_unavailable" in line for line in activity_lines(caplog))


def test_a_file_that_is_not_the_table_is_said_too(held):
    (Path(held.settings.accents_path) / "accents.sqlite").write_bytes(b"not a database" * 100)
    answer = held.post("/accents", {"words": [{"headword": "りんご"}]})
    assert (answer.status_code, answer.json()["error"]["code"]) == (503, "accents_unavailable")


@pytest.mark.parametrize("body, code", [
    ({}, "words_required"), ({"words": []}, "words_required"), ({"words": ["箸"]}, "words_required"),
    ({"words": [{"headword": "箸"}] * 201}, "too_many_words")])
def test_it_refuses_what_is_not_a_bounded_list_of_words(held, body, code):
    answer = held.post("/accents", body)
    assert (answer.status_code, answer.json()["error"]["code"]) == (400, code)


def test_it_needs_a_session(held):
    assert held.client.post("/api/acervo/v1/accents", json={"words": [{"headword": "箸"}]}).status_code == 401


@pytest.mark.parametrize("code, asked", [(503, 3), (429, 3), (404, 1)])
def test_the_fetcher_asks_a_busy_host_again(monkeypatch, code, asked):
    module, calls = fetcher(), []

    def urlopen(url, timeout):
        calls.append(url)
        if len(calls) < 3:
            raise urllib.error.HTTPError(url, code, "no", None, None)
        return io.BytesIO(b"here")

    monkeypatch.setattr(module.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    if code == 404:
        with pytest.raises(urllib.error.HTTPError):
            module.read("https://example.com/file")
    else:
        assert module.read("https://example.com/file") == b"here"
    assert len(calls) == asked


def test_the_fetcher_checks_a_directory_against_the_pin(tmp_path):
    module, pin = fetcher(), json.loads(PIN.read_text())
    assert "no pitch accents" in module.check(tmp_path, pin)
    (tmp_path / "accents.sqlite").touch()
    (tmp_path / "dataset.json").write_text(json.dumps({"dataset": "kanjium@old"}))
    assert "the pin names" in module.check(tmp_path, pin)
    (tmp_path / "dataset.json").write_text(json.dumps({"dataset": module.dataset_name(pin)}))
    assert module.check(tmp_path, pin) is None


def test_the_fetcher_runs_where_the_image_puts_it(tmp_path):
    """`/app/accents-pin/fetch.py`, with no checkout around it (`test_strokes.py` says why)."""
    module: dict = {"__file__": "/app/accents-pin/fetch.py", "__name__": "accents_fetch_in_image"}
    exec(compile((PIN.parent / "fetch.py").read_text(encoding="utf-8"), "/app/accents-pin/fetch.py", "exec"), module)
    assert module["main"]([str(tmp_path / "accents"), "--pin", str(PIN), "--check"]) == 1


def test_the_interface_expects_the_dataset_the_pin_names():
    pin = json.loads(PIN.read_text())
    store = (ROOT / "web" / "src" / "accentStore.ts").read_text(encoding="utf-8")
    assert f'export const ACCENT_DATASET = "{pin["package"]}@{pin["version"]}";' in store
