"""A dictionary installed from Settings: downloaded, checked, put in place, and taken away again.

The release is a real zip served by a stand-in for GitHub that answers `Range` as it does.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import zipfile
from collections import namedtuple
from contextlib import contextmanager

import httpx
import pytest

from acervo import activity, logfiles
from acervo.dictionaries import release
from acervo.dictionaries.container import SourceEntry, build_artifact
from acervo.repository import jobs
from acervo.services.dictionaries import install
from acervo.services.dictionaries.lookup import articles_for
from acervo.work import dictionaries as work
from acervo.work.runner import Runner

ID = "kaikki-es-en"


def compiled(directory, gloss="cat", built="2026-12-27T00:00:00Z", **metadata):
    payload = json.dumps([{"headword": "gato", "senses": [{"definition": gloss}]}]).encode()
    build_artifact([SourceEntry(key="gato", payload=payload, aliases=())], destination=directory,
                   dictionary_id=ID, tier="fields",
                   metadata={"id": ID, "name": "Spanish", "sourceLang": "es", "targetLang": "en",
                             "licence": "CC BY-SA 4.0", "attribution": "Wiktionary", "builtAt": built, **metadata})
    return directory


def zipped(directory, names=("dict", "idx", "json")) -> bytes:
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(directory / f"{ID}.{name}", f"{ID}.{name}")
        archive.writestr("LICENCE.txt", "whose it is")
    return held.getvalue()


class GitHub:
    """What the release answers: `body`, from wherever it is asked, and what it was asked for."""

    def __init__(self) -> None:
        self.body = b""
        self.asked: list[str | None] = []
        self.status: int | None = None
        self.breaks_after: int | None = None
        self.ignores_range = False
        self.piece = 64

    @contextmanager
    def stream(self, method, url, *, headers, timeout, follow_redirects):
        assert method == "GET" and follow_redirects
        self.asked.append(headers.get("Range"))
        start = 0 if self.ignores_range else int((headers.get("Range") or "bytes=0-")[6:-1])

        def pieces():
            sent = 0
            for at in range(start, len(self.body), self.piece):
                if self.breaks_after is not None and sent >= self.breaks_after:
                    raise httpx.ReadError("connection reset")
                yield self.body[at:at + self.piece]
                sent += self.piece

        status = self.status or (206 if start else 200)
        yield httpx.Response(status, stream=_Pieces(pieces()), request=httpx.Request(method, url))


class _Pieces(httpx.SyncByteStream):
    def __init__(self, pieces):
        self.pieces = pieces

    def __iter__(self):
        return self.pieces


@pytest.fixture
def github(monkeypatch, tmp_path):
    held = GitHub()
    monkeypatch.setattr(install.httpx, "stream", held.stream)
    monkeypatch.setattr(install, "CHUNK", 64)
    path = tmp_path / "release.json"
    monkeypatch.setattr(release, "RELEASE_PATH", path)

    def publish(body: bytes, digest: str | None = None):
        held.body = body
        path.write_text(json.dumps({"repository": "https://github.com/someone/acervo", "tag": "dictionaries-2026.12.1",
                                    "dictionaries": [{
                                        "id": ID, "file": f"acervo-dictionary-{ID}.zip", "bytes": len(body),
                                        "sha256": digest or hashlib.sha256(body).hexdigest(), "installedBytes": 1000,
                                        "entryCount": 1, "builtAt": "2026-12-27T00:00:00Z"}]}))

    held.publish = publish
    held.publish(zipped(compiled(tmp_path / "made", fromRelease=True)))
    return held


def press(server, identifier=ID):
    return server.post("/jobs", {"kind": "dictionary.install", "subject": {"kind": "dictionary", "id": identifier}})


def outcome(server):
    Runner(server.settings).run_until_idle()
    return jobs.recent(server.owner, 1)[0]


def left_behind(server) -> list[str]:
    return [path.name for path in (server.dictionaries / install.WAITING).glob("*")]


def test_it_is_downloaded_listed_and_read_by_the_checks(server, github):
    assert press(server).status_code == 202
    job = outcome(server)
    assert job["state"] == "done", job
    (listed,) = server.get("/dictionaries").json()["data"]["dictionaries"]
    assert listed["id"] == ID and listed["fromRelease"] is True
    (found,) = articles_for(server.dictionaries, "es-MX", ["gato"])
    assert found.articles[0]["senses"] == [{"definition": "cat"}]
    assert left_behind(server) == []


def test_a_second_press_joins_the_first(server, github):
    assert press(server).json()["data"]["id"] == press(server).json()["data"]["id"]


@pytest.mark.parametrize("identifier", ["moedict-zh", "../secrets", ""])
def test_only_a_published_one_can_be_asked_for(server, github, identifier):
    assert press(server, identifier).status_code == 404


def test_a_long_download_stands_aside_and_goes_on_from_where_it_was(server, github, monkeypatch):
    monkeypatch.setattr(work, "TURN_SECONDS", 0.0)
    monkeypatch.setattr(work, "ASIDE_SECONDS", 0.0)
    press(server)
    assert outcome(server)["state"] == "done"
    assert len(github.asked) == -(-len(github.body) // 64)
    assert github.asked[:3] == [None, "bytes=64-", "bytes=128-"]


def test_a_broken_connection_says_so_and_try_again_continues(server, github):
    github.breaks_after = 128
    press(server)
    job = outcome(server)
    assert (job["state"], job["error"], job["message"]) == ("failed", "dictionary_unreachable", install.UNREACHABLE)
    assert server.get("/dictionaries").json()["data"]["dictionaries"] == []

    github.breaks_after = None
    press(server)
    assert outcome(server)["state"] == "done"
    assert github.asked == [None, "bytes=128-"]


def test_an_answer_that_ignores_the_range_starts_over(server, github):
    github.breaks_after = 128
    press(server)
    outcome(server)
    github.breaks_after, github.ignores_range, github.status = None, True, 200
    press(server)
    assert outcome(server)["state"] == "done"


@pytest.mark.parametrize("spoil", ["digest", "too long", "a file missing", "not a zip"])
def test_a_damaged_file_is_never_installed_or_kept(server, github, tmp_path, spoil):
    if spoil == "digest":
        github.publish(github.body, digest="0" * 64)
    elif spoil == "too long":
        github.body += b"more" * 100
    elif spoil == "a file missing":
        github.publish(zipped(tmp_path / "made", names=("dict", "json")))
    else:
        github.publish(b"<html>Sign in</html>" * 20)
    press(server)
    job = outcome(server)
    assert (job["state"], job["error"]) == ("failed", "dictionary_damaged")
    assert server.get("/dictionaries").json()["data"]["dictionaries"] == []
    assert not [name for name in left_behind(server) if name.endswith(".part")]


def test_a_release_that_is_not_there_says_what_github_answered(server, github):
    github.status = 404
    press(server)
    job = outcome(server)
    assert job["error"] == "dictionary_not_published" and "status 404" in job["message"]


def test_a_full_disk_is_said_before_anything_is_fetched(server, github, monkeypatch):
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(install.shutil, "disk_usage", lambda _: usage(10, 9, 1))
    press(server)
    job = outcome(server)
    assert job["error"] == "disk_full" and "MB" in job["message"]
    assert github.asked == []


def test_cancelling_leaves_nothing(server, github, monkeypatch):
    monkeypatch.setattr(work, "REPORT_SECONDS", 0.0)
    job = press(server).json()["data"]["id"]
    whole = github.stream

    @contextmanager
    def cancelled_meanwhile(*arguments, **named):
        with whole(*arguments, **named) as answer:
            jobs.request_cancel(server.owner, job)
            yield answer

    monkeypatch.setattr(install.httpx, "stream", cancelled_meanwhile)
    assert outcome(server)["state"] == "cancelled"
    assert left_behind(server) == []


def test_another_dictionarys_download_is_left_alone_and_an_old_one_is_not(server, github):
    import os

    waiting = server.dictionaries / install.WAITING
    waiting.mkdir(parents=True)
    for name in ("recent.part", "old.part"):
        (waiting / name).write_bytes(b"some")
    os.utime(waiting / "old.part", (0, 0))
    press(server)
    assert outcome(server)["state"] == "done"
    assert left_behind(server) == ["recent.part"]


def test_an_update_takes_the_place_of_the_old_one(server, github, tmp_path):
    compiled(server.dictionaries, gloss="an older cat", built="2026-01-01T00:00:00Z", fromRelease=True)
    assert articles_for(server.dictionaries, "es", ["gato"])[0].articles[0]["senses"][0]["definition"] == "an older cat"
    press(server)
    assert outcome(server)["state"] == "done"
    assert articles_for(server.dictionaries, "es", ["gato"])[0].articles[0]["senses"][0]["definition"] == "cat"


def test_removing_takes_one_that_settings_installed(server, github):
    press(server)
    outcome(server)
    answer = server.delete(f"/dictionaries/{ID}")
    assert answer.status_code == 200 and answer.json()["data"]["dictionaries"] == []
    assert not list(server.dictionaries.glob(f"{ID}.*"))


def test_one_that_came_with_a_deploy_is_not_settings_to_remove(server, github):
    compiled(server.dictionaries)
    answer = server.delete(f"/dictionaries/{ID}")
    assert (answer.status_code, answer.json()["error"]["code"]) == (409, "dictionary_not_from_settings")
    assert (server.dictionaries / f"{ID}.dict").is_file()


@pytest.mark.parametrize("identifier", ["nothing", "..%2Fserver"])
def test_removing_what_is_not_there(server, github, identifier):
    assert server.delete(f"/dictionaries/{identifier}").status_code == 404


def test_a_failure_is_what_admin_log_failed_shows(server, github, tmp_path):
    path = tmp_path / "logs" / "activity.log"
    logfiles.open_rotating(activity.LOGGER, path, 1_000_000, 1)
    try:
        github.breaks_after = 0
        press(server)
        outcome(server)
        failed = [text for _, _, _, text in activity.select(activity.entries({"act": path}), failed=True)]
        assert any(text.startswith(f"dictionary not installed dictionary={ID} code=dictionary_unreachable")
                   and "could not be reached" in text and "connection reset" in text for text in failed), failed
    finally:
        for handler in list(logging.getLogger(activity.LOGGER).handlers):
            if getattr(handler, "acervo_log_file", False):
                handler.close()
                logging.getLogger(activity.LOGGER).removeHandler(handler)
