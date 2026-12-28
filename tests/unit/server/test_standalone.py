"""The server the Mac app starts (`acervo.standalone`), run as the process it is: the port it takes,
the session it hands over, and that it goes when the application does."""

from __future__ import annotations

import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from acervo import standalone
from acervo.domain import SCHEMA_VERSION
from acervo.services.conversion import ConversionFailed

ROOT = Path(__file__).resolve().parents[3]
API = "/api/acervo/v1"


class Application:
    """What the Mac app does: start it, read its one line, hold its standard input."""

    def __init__(self, home: Path, **more: str) -> None:
        self.home = home
        server = home / "server"
        self.process = subprocess.Popen(
            [sys.executable, "-m", "acervo.standalone"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=(home / "stderr.log").open("ab"),
            env={
                "PATH": "/usr/bin:/bin", "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1",
                "ACERVO_DB_PATH": str(server / "acervo.db"),
                "ACERVO_CALL_LOG_PATH": str(server / "model-calls.log"),
                "ACERVO_JOB_LOG_PATH": str(server / "jobs.log"),
                "ACERVO_ACTIVITY_LOG_PATH": str(server / "activity.log"),
                "ACERVO_MEDIA_PATH": str(home / "media"),
                "ACERVO_SNAPSHOTS_PATH": str(home / "snapshots"),
                "ACERVO_DICTIONARIES_PATH": str(home / "dictionaries"),
                "ACERVO_WEB_PATH": str(home / "web"),
                **more,
            })
        self.said = json.loads(self.process.stdout.readline() or b"{}")

    @property
    def url(self) -> str:
        return self.said["ready"]["url"]

    @property
    def port(self) -> int:
        return int(self.url.rsplit(":", 1)[1])

    @property
    def session(self) -> dict[str, str]:
        return self.said["ready"]["session"]

    def get(self, path: str, token: str | None = None):
        request = urllib.request.Request(self.url + API + path)
        request.add_header("Authorization", f"Bearer {token or self.session['token']}")
        with urllib.request.urlopen(request, timeout=5) as answer:
            return json.load(answer)["data"]

    def quit(self) -> int:
        if not self.process.stdin.closed:
            self.process.stdin.close()
        return self.process.wait(timeout=15)

    def log(self) -> str:
        return (self.home / "server" / "activity.log").read_text()


@pytest.fixture()
def opened(tmp_path) -> Iterator:
    running: list[Application] = []

    def start(home: Path = tmp_path, **more: str) -> Application:
        home.mkdir(parents=True, exist_ok=True)
        running.append(Application(home, **more))
        return running[-1]

    yield start
    for one in running:
        if one.process.poll() is None:
            one.process.kill()
            one.process.wait()


@contextmanager
def listening_on(port: int, host: str = "127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as other:
        other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        other.bind((host, port))
        other.listen(1)
        yield other.getsockname()[1]


def free_ports(count: int) -> list[int]:
    held = [socket.socket() for _ in range(count)]
    for one in held:
        one.bind(("127.0.0.1", 0))
    ports = [one.getsockname()[1] for one in held]
    for one in held:
        one.close()
    return ports


# ── starting and signing in ─────────────────────────────────────────────────


def test_the_first_start_makes_the_account_and_every_start_signs_it_in(opened):
    first = opened()
    assert first.get(f"/graph?schemaVersion={SCHEMA_VERSION}&since=0")["changes"]["vocabularies"] == []
    assert first.get("/health")["name"] == "Acervo"
    assert first.get("/health")["features"]["dictionaries"], "there is nowhere to install one"
    owner, port = first.session["userId"], first.port
    assert first.session["baseUrl"] == first.url
    assert first.quit() == 0

    again = opened()
    assert (again.session["userId"], again.port) == (owner, port), "the same words, at the same address"
    assert again.get(f"/graph?schemaVersion={SCHEMA_VERSION}&since=0")["changes"]["vocabularies"] == []


# LexiBeat is in the application and not in this virtualenv, so the names taken from it are stood in for.
STAND_IN = {
    "service.py": """
import json, os
from dataclasses import dataclass
from pathlib import Path
from fastapi import FastAPI
class RenderContext: pass
@dataclass
class ServiceConfig:
    output_root: Path
    recorded_beds: Path
    max_pending: int
    retain_loops: int
def create_service(*, config, backend_factory, writer_factory):
    app = FastAPI()
    @app.get("/api/v1/schema")
    def schema():
        return {**json.loads((config.recorded_beds / "schema.json").read_text()), "music": "recorded",
                "production_bundle": False, "bundle": {"complete": True, "version": "recorded-1"}}
    return app
""",
    "voice.py": "BackendCapabilities = SpeechRequest = SynthesisResult = object\n"
                "delivery_instruction = register_secret = None\n",
    "writer.py": "WriteRequest = object\n",
    "__init__.py": "",
}


def test_with_recorded_music_it_is_its_own_loop_generator(opened, tmp_path):
    package, beds = tmp_path / "carried" / "lexibeat", tmp_path / "beds"
    package.mkdir(parents=True)
    beds.mkdir()
    for name, text in STAND_IN.items():
        (package / name).write_text(text)
    (beds / "schema.json").write_bytes((ROOT / "tests/unit/loops/fixtures/schema.json").read_bytes())
    app = opened(ACERVO_LOOP_BEDS_PATH=str(beds), PYTHONPATH=f"{ROOT / 'src'}:{package.parent}")
    assert app.get("/health")["features"]["loops"]
    offered = app.get("/loops/schema")
    assert (offered["ready"], offered["recorded"], offered["voiceAvailable"]) == (True, True, False)
    assert offered["families"]
    assert app.quit() == 0


def test_without_it_there_is_no_loop_generator(opened, tmp_path):
    app = opened(ACERVO_LOOP_BEDS_PATH=str(tmp_path / "not-there"))
    assert not app.get("/health")["features"]["loops"]


def test_it_goes_when_the_application_does_even_with_a_stream_open(opened):
    app = opened()
    request = urllib.request.Request(app.url + API + "/events",
                                     headers={"Authorization": f"Bearer {app.session['token']}"})
    stream = urllib.request.urlopen(request, timeout=5)
    assert stream.readline().startswith(b"event: ready")
    began = time.monotonic()
    assert app.quit() == 0
    assert time.monotonic() - began < standalone.GRACE_SECONDS + 3
    assert "server stop" in app.log()


def test_only_this_mac_can_reach_it(opened):
    app = opened()
    shown = subprocess.run(["lsof", "-nP", "-a", "-p", str(app.process.pid), "-iTCP", "-sTCP:LISTEN"],
                           capture_output=True, text=True).stdout
    assert f"127.0.0.1:{app.port}" in shown and "*:" not in shown


# ── the port ────────────────────────────────────────────────────────────────


def chosen(directory: Path, ports) -> int:
    found = standalone.bind(directory, ports)
    try:
        return found.getsockname()[1]
    finally:
        found.close()


def test_a_taken_port_is_passed_over_and_the_new_one_is_kept(tmp_path):
    usual, second = free_ports(2)
    assert chosen(tmp_path, [usual, second]) == usual
    with listening_on(usual):
        assert chosen(tmp_path, [usual, second]) == second
    # The usual one is free again, and moving back would empty the web view a second time.
    assert chosen(tmp_path, [usual, second]) == second


def test_a_program_on_every_address_keeps_its_port(tmp_path):
    usual, second = free_ports(2)
    with listening_on(usual, host="0.0.0.0"):
        assert chosen(tmp_path, [usual, second]) == second


def test_with_every_port_of_its_own_taken_it_takes_any(tmp_path):
    with listening_on(0) as one, listening_on(0) as two:
        assert chosen(tmp_path, [one, two]) not in (one, two)


def test_an_unreadable_port_file_is_a_first_start(tmp_path):
    (tmp_path / "port").write_text("not a port")
    port, = free_ports(1)
    assert chosen(tmp_path, [port]) == port


# ── refusing ────────────────────────────────────────────────────────────────


def test_a_second_copy_on_the_same_words_is_refused_and_the_first_goes_on(opened, tmp_path):
    first = opened()
    second = opened()
    assert second.said["refused"]["code"] == "already_open"
    assert second.process.wait(timeout=10) == 1
    assert first.get("/health")["name"] == "Acervo"
    assert "ready" in opened(tmp_path / "other-words").said, "another data directory is another matter"


def test_a_killed_server_leaves_nothing_that_stops_the_next(opened):
    app = opened()
    os.kill(app.process.pid, signal.SIGKILL)
    app.process.wait()
    assert "ready" in opened().said


def test_words_saved_by_a_newer_version_are_refused_and_left_alone(opened, tmp_path):
    assert opened().quit() == 0
    database = tmp_path / "server" / "acervo.db"
    with sqlite3.connect(database) as connection:
        connection.execute("UPDATE alembic_version SET version_num = 'another'")
    connection.close()
    refused = opened()
    assert refused.said["refused"]["code"] == "other_version"
    assert "deploy" not in refused.said["refused"]["message"]
    assert "Download the newest version" in refused.said["refused"]["message"]
    assert refused.process.wait(timeout=10) == 1
    line = next(line for line in refused.log().splitlines() if "standalone start refused" in line)
    assert "WARNING" in line and "code=other_version" in line and "another" in line
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == ("another",)


def test_a_file_that_is_not_a_database_is_said_with_its_reason(opened, tmp_path):
    (tmp_path / "server").mkdir()
    (tmp_path / "server" / "acervo.db").write_bytes(b"not a database at all, whatever its name says" * 40)
    refused = opened()
    assert refused.said["refused"]["code"] == "failed"
    assert "not a database" in refused.said["refused"]["message"]
    assert "standalone start refused" in refused.log()


def test_words_that_could_not_be_brought_up_to_date_are_said_to_be_safe(tmp_path):
    refused = standalone._refusal(ConversionFailed("loops: column 'starred' is missing"), tmp_path)
    assert refused.code == "not_converted"
    assert "have not been changed" in str(refused) and "column 'starred' is missing" in str(refused)
