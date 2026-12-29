"""Settings ▸ Clips ▸ Growth: what each night brought, and the two numbers every update is given."""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from acervo.clips import corpus as corpus_module
from acervo.repository import corpus_settings
from acervo.services import corpus as service
from test_steps import written

SPEECH_URL = "http://speech-retrieval:8000/api/v1"
NOW = datetime(2026, 12, 28, 20, 0, tzinfo=timezone.utc)


def update(at: str, *languages: tuple, videos: int | None = 572, **over) -> dict:
    """One record as the corpus's `GET /corpus/updates` lists it: (language, new videos, stopped)."""
    return {
        "operation_id": f"op-{at}", "status": "completed", "started_at": at, "completed_at": at,
        "seconds": 1200.0, "downloaded": sum(one[1] for one in languages), "videos": videos,
        "refused": any(one[2] == "refused" for one in languages),
        "languages": [{"source_language": name, "downloaded": new, "videos": None, "stopped": stopped}
                      for name, new, stopped in languages],
        "target_videos": 1500, "acquisition_limit": 200, "error": None, **over,
    }


class Corpus:
    def __init__(self) -> None:
        self.updates: object = []
        self.asked: list[dict] = []
        self.headers: list[dict] = []

    def get(self, url, *, params=None, timeout=None, headers=None, **kwargs):
        assert url == f"{SPEECH_URL}/corpus/updates"
        self.headers.append(headers or {})
        if isinstance(self.updates, BaseException):
            raise self.updates
        return httpx.Response(200, request=httpx.Request("GET", url), json={
            "target_videos": 1500, "acquisition_limit": 200, "updates": self.updates})

    def post(self, url, *, json=None, timeout=None, headers=None, **kwargs):
        self.asked.append(json)
        return httpx.Response(202, request=httpx.Request("POST", url),
                              json={"operation_id": "op-1", "status": "queued"})


@pytest.fixture
def corpus(server, monkeypatch) -> Corpus:
    stub = Corpus()
    monkeypatch.setattr(corpus_module.httpx, "get", stub.get)
    monkeypatch.setattr(corpus_module.httpx, "post", stub.post)
    monkeypatch.setattr(server.settings, "speech_url", SPEECH_URL)
    monkeypatch.setattr(server.settings, "speech_operator_token", "operator-token")
    monkeypatch.setattr(server.settings, "timezone", "Europe/Madrid")
    return stub


# ── the two numbers ─────────────────────────────────────────────────────────


def test_an_update_is_given_only_the_numbers_somebody_chose(server, corpus):
    service.start_update(server.settings)
    assert server.put("/clips/growth", {"nightlyVideos": 120}).json()["data"] == {
        "nightlyVideos": 120, "videosPerLanguage": None}
    service.start_update(server.settings)
    server.put("/clips/growth", {"videosPerLanguage": 900})
    service.start_update(server.settings)
    assert corpus.asked == [
        {"operation": "update"},
        {"operation": "update", "acquisition_limit": 120},
        {"operation": "update", "acquisition_limit": 120, "target_videos": 900},
    ]


def test_until_somebody_chooses_the_corpuss_own_numbers_are_shown(server, corpus):
    shown = server.get("/clips/growth").json()["data"]
    assert (shown["nightlyVideos"], shown["videosPerLanguage"]) == (200, 1500)
    server.put("/clips/growth", {"nightlyVideos": 120})
    shown = server.get("/clips/growth").json()["data"]
    assert (shown["nightlyVideos"], shown["videosPerLanguage"]) == (120, 1500)
    assert corpus.headers[0]["Authorization"] == "Bearer operator-token"


@pytest.mark.parametrize("body", [
    {"nightlyVideos": 0}, {"nightlyVideos": 1001}, {"nightlyVideos": True}, {"nightlyVideos": "200"},
    {"nightlyVideos": 100, "videosPerLanguage": 10001}, {"videosPerLanguage": 1.5},
])
def test_a_number_out_of_range_is_refused_and_nothing_is_kept(server, corpus, body):
    answer = server.put("/clips/growth", body)
    assert answer.status_code == 400
    assert "whole number from 1 to" in answer.json()["error"]["message"]
    assert corpus_settings.settings() == corpus_settings.CorpusSettings()


# ── the nights ──────────────────────────────────────────────────────────────


def test_a_day_is_the_servers_and_adds_up_its_updates(server, corpus):
    corpus.updates = [
        update("2026-12-28T17:04:00+00:00", ("ar", 11, "limit"), ("de", 3, "refused"), videos=572),
        # Half past midnight in Madrid, so it belongs to the 28th.
        update("2026-12-27T23:30:00+00:00", ("ar", 4, "limit"), ("es", 96, "limit"), videos=558),
        update("2026-12-25T02:03:00+00:00", ("es", 1, None), videos=None),
    ]
    view = service.growth_view(server.settings, NOW)
    assert view["today"] == "2026-12-28"
    assert [(day["day"], day["added"], day["total"]) for day in view["days"]] == [
        ("2026-12-25", 1, None), ("2026-12-26", None, None), ("2026-12-27", None, None),
        ("2026-12-28", 114, 572),
    ]
    busy = view["days"][-1]
    assert busy["byLanguage"] == {"ar": 15, "de": 3, "es": 96}
    assert busy["refused"] is True
    assert view["last"] == {"at": "2026-12-28T17:04:00+00:00", "added": 14, "refused": True, "failed": False}


def test_a_refusal_or_a_failure_is_not_hidden_by_a_later_success(server, corpus):
    corpus.updates = [
        update("2026-12-28T17:00:00+00:00", ("es", 5, "exhausted")),
        update("2026-12-28T12:00:00+00:00", status="interrupted", videos=None,
               error="The service stopped before this operation ended."),
        update("2026-12-28T02:00:00+00:00", ("es", 0, "failed"), ("de", 0, "refused")),
    ]
    (day,) = service.growth_view(server.settings, NOW)["days"]
    assert (day["refused"], day["failed"], day["exhausted"]) == (True, ["es"], ["es"])
    assert day["error"].startswith("The service stopped")


def test_a_corpus_with_no_updates_yet_has_one_empty_day(server, corpus):
    view = service.growth_view(server.settings, NOW)
    assert view["last"] is None
    assert [(day["day"], day["added"]) for day in view["days"]] == [("2026-12-28", None)]


@pytest.mark.parametrize("trouble, status, code", [
    (httpx.ReadTimeout("timed out"), 504, "corpus_slow"),
    (httpx.ConnectError("refused"), 502, "corpus_unreachable"),
])
def test_a_slow_corpus_and_a_missing_one_are_told_apart_and_logged(server, corpus, caplog, trouble, status, code):
    corpus.updates = trouble
    with caplog.at_level(logging.INFO, logger="acervo.activity"):
        answer = server.get("/clips/growth")
    assert (answer.status_code, answer.json()["error"]["code"]) == (status, code)
    assert any(code in record.getMessage() for record in caplog.records)


# ── the step that brings an older database here ─────────────────────────────


def test_the_step_adds_an_empty_table_and_leaves_every_row_alone(server):
    from acervo.api.app import create_app

    path = Path(server.settings.database_path)
    path.unlink()
    written(path)

    def rows(table: str) -> list:
        # Every step runs, so what a later one changes on purpose is left out.
        columns = "id, owner, search_enabled, edited_at" if table == "clip_settings" else "*"
        connection = sqlite3.connect(path)
        try:
            return connection.execute(f"SELECT {columns} FROM {table}").fetchall()
        finally:
            connection.close()

    before = {name: rows(name) for name in ("lexemes", "examples", "clip_settings", "sync_state")}
    assert before["lexemes"] and before["clip_settings"]
    create_app(server.settings)
    assert {name: rows(name) for name in before} == before
    assert rows("corpus_settings") == []
    assert corpus_settings.save(nightly_videos=50).nightly_videos == 50
