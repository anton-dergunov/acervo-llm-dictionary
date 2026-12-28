"""Check a built Acervo Desktop the way a person's Mac will run it, before it is given to anyone.

    .venv/bin/python scripts/check_desktop.py "build/desktop/Acervo Desktop.app"
    .venv/bin/python scripts/check_desktop.py --zip build/desktop/release/Acervo-Desktop-….zip

It opens the application on an empty folder of its own, so nobody's words are touched, and asks the server
inside for what only a complete copy can do: the data and models it carries, a certificate check, a map drawn and
a loop spoken by stand-ins for a provider's models, another port when its own is taken, and leaving nothing behind. One request goes out, to Gemini with a key that is
not one, whose refusal proves that a model can be reached. The list of releases it asks for is this script's. `--zip` first unpacks the release as a double-click in Finder
does, and checks that copy: other tools leave file names alone that Finder's rewrites.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

from acervo.db.bootstrap import head_revision
from acervo.domain import SCHEMA_VERSION
from acervo.domain.ids import new_record_id, now_instant
from acervo.tokens import mint_session

API = "/api/acervo/v1"
SPOKEN = "The quick brown fox jumps over the lazy dog."
# Asked of the interpreter inside, with nothing of this Mac's own to fall back on.
CARRIED = """
import json, sys
from acervo import frequency, hearing
from acervo.services.capture import vet
words = {"es": "mesa", "zh": "桌子", "ja": "机", "ko": "책상"}
from lingua import Language, LanguageDetectorBuilder
detector = LanguageDetectorBuilder.from_languages(Language.ENGLISH, Language.ITALIAN).build()
print(json.dumps({
    "zipf": {language: frequency.zipf(word, language) for language, word in words.items()},
    "language": detector.detect_language_of("un mobile con quattro gambe").name,
    "heard": hearing.shared().hear(open(sys.argv[1], "rb").read(), "en"),
    "outside": [path for path in sys.path if path and not path.startswith(sys.argv[2])],
}))
"""


class Releases(BaseHTTPRequestHandler):
    """Stands in for GitHub's list of releases, with nothing newer in it, and counts who asked."""

    asked = 0

    def do_GET(self) -> None:
        Releases.asked += 1
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"[]")

    def log_message(self, *_: Any) -> None:
        pass


class Embedder(BaseHTTPRequestHandler):
    """Stands in for a provider with an embedding model: numbers that depend on the text and mean nothing."""

    def do_GET(self) -> None:
        self.answer({"data": [{"id": "stand-in-embedding"}]})

    def do_POST(self) -> None:
        texts = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["input"]
        self.answer({"data": [
            {"index": at, "embedding": [byte - 127.5 for byte in hashlib.sha256(text.encode()).digest()]}
            for at, text in enumerate(texts)]})

    def answer(self, said: Any) -> None:
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(said).encode())

    def log_message(self, *_: Any) -> None:
        pass


class Speaker(BaseHTTPRequestHandler):
    """Stands in for a speech server on this Mac: macOS's own voice says each line."""

    def do_GET(self) -> None:
        listed = {"voices": ["Samantha"]} if self.path.endswith("/audio/voices") else {"data": [{"id": "say"}]}
        self.answer(json.dumps(listed).encode())

    def do_POST(self) -> None:
        text = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["input"]
        with tempfile.TemporaryDirectory() as held:
            spoken = Path(held) / "spoken.wav"
            subprocess.run(["say", "-v", "Samantha", "-o", str(spoken), "--data-format=LEI16@22050", text], check=True)
            self.answer(spoken.read_bytes(), "audio/wav")

    def answer(self, said: bytes, kind: str = "application/json") -> None:
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(said)

    def log_message(self, *_: Any) -> None:
        pass


def some_words(count: int) -> tuple[str, dict[str, Any]]:
    """A vocabulary of made-up words, as a device sends one, and its id."""
    at, vocabulary = now_instant(), new_record_id()
    stamp = {"deleted": False, "createdAt": at, "editedAt": at, "editedBy": "desktopcheck001", "revision": 0}
    lexemes = [{"id": new_record_id(), "vocabularyId": vocabulary, "language": "es", "headword": f"palabra{n}",
                "lemma": f"palabra{n}", "reading": None, "ipa": None, "pos": "noun", "gender": None,
                "register": "neutral", "dialect": None, "emoji": None, "topicIds": [], "status": "active",
                "shortGloss": f"word {n}", "primaryGloss": f"word {n}", "emotion": None, "notes": [], **stamp}
               for n in range(count)]
    senses = [{"id": new_record_id(), "lexemeId": one["id"], "definition": f"La palabra {one['headword']}.",
               "definitionLang": "es", "glosses": [{"lang": "en", "terms": [one["shortGloss"]]}], "domain": None,
               "emoji": None, "order": 0, **stamp} for one in lexemes]
    return vocabulary, {"vocabularies": [{
        "id": vocabulary, "language": "es", "definitionLang": "es", "glossLangs": ["en"], "notesLang": "en",
        "displayName": "Spanish", "flag": None, "order": 0, **stamp}], "lexemes": lexemes, "senses": senses}


class Opened:
    """The application, open on `data`, with its server answering."""

    releases = ""

    def __init__(self, app: Path, data: Path) -> None:
        self.app, self.data = app, data
        port_file = data / "server" / "port"
        began = time.monotonic()
        # As Finder starts it: nothing of this shell's environment.
        self.process = subprocess.Popen(
            [str(app / "Contents" / "MacOS" / "Acervo Desktop"), "-DataFolder", str(data),
             "-ReleasesURL", self.releases],
            env={"HOME": os.environ["HOME"], "TMPDIR": tempfile.gettempdir(), "PATH": "/usr/bin:/bin"},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        while time.monotonic() - began < 120:
            try:
                self.port = int(port_file.read_text())
                # The port it says may be the last opening's, held by somebody else by now.
                self.server = child(self.process.pid)
                if listens(self.server, self.port):
                    self.health = self.ask("/health", signed=False)
                    break
            except (OSError, ValueError, StopIteration):
                pass
            time.sleep(0.05)
        else:
            raise AssertionError(f"no answer in two minutes; see {data / 'server-output.log'}")
        self.seconds = time.monotonic() - began

    def token(self) -> str:
        with sqlite3.connect(self.data / "server" / "acervo.db") as database:
            database.row_factory = sqlite3.Row
            owner = dict(database.execute("SELECT * FROM users").fetchone())
        return mint_session((self.data / "server" / "jwt-secret").read_text().strip(), owner)

    def ask(self, path: str, body: Any = None, signed: bool = True) -> Any:
        # Long enough for the first map, which compiles its layout, on a Mac still busy with the build.
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{API}{path}", data=None if body is None else json.dumps(body).encode())
        if signed:
            request.add_header("Authorization", f"Bearer {self.token()}")
        try:
            with urllib.request.urlopen(request, timeout=180) as answer:
                return json.load(answer)["data"]
        except urllib.error.HTTPError as refused:
            return json.load(refused)

    def end(self, how: signal.Signals) -> float:
        """End the application and say how long its server outlived it."""
        self.process.send_signal(how)
        self.process.wait(timeout=15)
        began = time.monotonic()
        while time.monotonic() - began < 10:
            try:
                os.kill(self.server, 0)
            except ProcessLookupError:
                return time.monotonic() - began
            time.sleep(0.05)
        raise AssertionError(f"process {self.server} outlived the application")


def child(parent: int) -> int:
    found = subprocess.run(["pgrep", "-P", str(parent), "-f", "acervo.standalone"], capture_output=True, text=True)
    return int(next(iter(found.stdout.split())))


def listens(pid: int, port: int) -> bool:
    return bool(subprocess.run(["lsof", "-nP", "-a", "-p", str(pid), f"-iTCP:{port}", "-sTCP:LISTEN", "-t"],
                               capture_output=True, text=True).stdout)


def unpacked(release: Path, into: Path) -> Path:
    """The application in `release`, unpacked by the program Finder opens a zip with, beside a copy of it."""
    into.mkdir()
    subprocess.run(["cp", "-c", str(release), str(into)], check=True)
    # An instance of its own (`-n`), so that waiting for it to finish (`-W`) waits for this zip alone.
    subprocess.run(["open", "-n", "-W", "-g", "-a", "Archive Utility", str(into / release.name)], check=True, timeout=600)
    app = into / "Acervo Desktop.app"
    assert app.is_dir(), f"Archive Utility left {sorted(path.name for path in into.iterdir())}"
    return app


def signature(app: Path) -> None:
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True, capture_output=True)


def carried(app: Path, scratch: Path) -> str:
    spoken = scratch / "spoken.wav"
    subprocess.run(["say", "-v", "Samantha", "-o", str(spoken), "--data-format=LEI16@22050", SPOKEN], check=True)
    inside = app / "Contents" / "Resources" / "server"
    answer = subprocess.run(
        [str(inside / "python/bin/python3.12"), "-c", CARRIED, str(spoken), str(inside)],
        env={"PYTHONPATH": str(inside / "app/src"), "PYTHONNOUSERSITE": "1", "PYTHONSAFEPATH": "1",
             "PYTHONDONTWRITEBYTECODE": "1",
             "HF_HOME": str(inside / "app/huggingface"), "HF_HUB_OFFLINE": "1", "TMPDIR": str(scratch)},
        capture_output=True, text=True, cwd=scratch)
    assert answer.returncode == 0, answer.stderr[-1500:]
    said = json.loads(answer.stdout)
    assert all(3 < figure < 7 for figure in said["zipf"].values()), said["zipf"]
    assert said["language"] == "ITALIAN", said["language"]
    assert "brown fox" in said["heard"].lower(), said["heard"]
    assert said["outside"] == [], said["outside"]
    return f"heard “{said['heard']}”"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("app", nargs="?", type=Path)
    parser.add_argument("--zip", type=Path)
    given = parser.parse_args()
    if bool(given.app) == bool(given.zip):
        parser.error("name the application, or --zip and the release")

    failures = 0

    def check(name: str, run: Callable[[], Any]) -> None:
        nonlocal failures
        try:
            print(f"  ok    {name}" + (f": {said}" if (said := run()) else ""), flush=True)
        except Exception as failure:  # noqa: BLE001 — each check is reported, and the rest still run
            failures += 1
            print(f"  FAIL  {name}: {type(failure).__name__}: {failure}", flush=True)

    # Finder may write a `.DS_Store` into the folder while it is being emptied.
    with tempfile.TemporaryDirectory(prefix="acervo-desktop-check-", ignore_cleanup_errors=True) as held:
        scratch = Path(held).resolve()
        app = given.app and given.app.resolve()
        if given.zip:
            app = unpacked(given.zip, scratch / "unpacked")
        data = scratch / "data"
        list_of_releases = HTTPServer(("127.0.0.1", 0), Releases)
        Thread(target=list_of_releases.serve_forever, daemon=True).start()
        Opened.releases = f"http://127.0.0.1:{list_of_releases.server_port}/"
        check("the signature is valid", lambda: signature(app))
        check("the libraries, word lists and models it carries work", lambda: carried(app, scratch))

        first = Opened(app, data)
        print(f"        first opening answered in {first.seconds:.1f} s on port {first.port}")

        def bare() -> None:
            there = [name for name, has in first.health["features"].items() if has]
            assert there == ["loops", "dictionaries"], first.health["features"]

        def schema() -> str:
            # A later version finds its way forward from this revision, so it has to be the one the steps know.
            with sqlite3.connect(data / "server" / "acervo.db") as database:
                stamped = database.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            assert stamped == head_revision(), f"{stamped}, and the steps end at {head_revision()}"
            return stamped

        def asks() -> None:
            until = time.monotonic() + 10
            while not Releases.asked and time.monotonic() < until:
                time.sleep(0.1)
            assert Releases.asked, "nobody asked for the list of releases"

        def strokes() -> None:
            for language in ("zh", "ja"):
                answer = first.ask(f"/strokes?language={language}&characters=%E6%B0%B8")
                assert answer.get("characters") and not answer["missing"], answer

        def accents() -> None:
            answer = first.ask("/accents", {"words": [{"headword": "箸", "reading": "はし"}]})
            assert answer.get("accents"), answer

        def provider() -> str:
            answer = first.ask("/providers", {"family": "gemini-api", "key": "not-a-real-key",
                                              "models": {"text": ["gemini-flash-lite-latest"]}})
            said = answer.get("error", {})
            assert said.get("code") == "key_refused", answer
            return said["message"]

        def map_drawn() -> str:
            embedder = HTTPServer(("127.0.0.1", 0), Embedder)
            Thread(target=embedder.serve_forever, daemon=True).start()
            added = first.ask("/providers", {
                "family": "openai-compatible", "settings": {"baseUrl": f"http://127.0.0.1:{embedder.server_port}/v1"},
                "models": {"embed": ["stand-in-embedding"]}})
            assert "error" not in added, added
            assert first.ask("/health", signed=False)["features"]["map"], "a model for the map did not turn it on"
            vocabulary, changes = some_words(200)
            sent = first.ask("/graph", {"schemaVersion": SCHEMA_VERSION, "deviceId": "desktopcheck001", "changes": changes})
            assert "error" not in sent, sent
            began = time.monotonic()
            drawn = first.ask(f"/map/{vocabulary}")
            assert drawn.get("senses") == 200 and drawn["regions"] and drawn["contours"], str(drawn)[:500]
            compiled = data / "server" / "compiled"
            assert any(compiled.rglob("*.nbi")), "the layout's compiled code was not kept in the data folder"
            return f"{time.monotonic() - began:.1f} s the first time"

        def sample() -> str:
            offered = first.ask("/loops/schema")
            assert offered["ready"] and offered["recorded"] and len(offered["families"]) == 14, offered
            assert not offered["voiceAvailable"], "it says there is a voice before one is added"
            began = time.monotonic()
            made = first.ask("/loops/samples/radiant", {})
            assert (data / "server" / "samples" / made["sample"]).stat().st_size > 100_000, made
            return f"{time.monotonic() - began:.1f} s the first time"

        def loop() -> str:
            speaker = ThreadingHTTPServer(("127.0.0.1", 0), Speaker)
            Thread(target=speaker.serve_forever, daemon=True).start()
            added = first.ask("/providers", {
                "family": "speech-server", "settings": {"baseUrl": f"http://127.0.0.1:{speaker.server_port}/v1"},
                "models": {"audio": ["say"]}})
            assert "error" not in added, added
            assert first.ask("/loops/schema")["voiceAvailable"], "a voice was added and is not seen"
            _, changes = some_words(3)
            sent = first.ask("/graph", {"schemaVersion": SCHEMA_VERSION, "deviceId": "desktopcheck001", "changes": changes})
            assert "error" not in sent, sent
            began = time.monotonic()
            asked = first.ask("/loops", {"deviceId": "desktopcheck001", "family": "gentle-game",
                                         "lexemeIds": [one["id"] for one in changes["lexemes"]]})
            assert "error" not in asked, asked
            while time.monotonic() - began < 120:
                held = first.ask(f"/graph?schemaVersion={SCHEMA_VERSION}&since=0")["changes"]["loops"]
                made = next(one for one in held if one["id"] == asked["loop"]["id"])
                if made["audioRef"]:
                    break
                time.sleep(0.5)
            else:
                raise AssertionError(f"no loop in two minutes: {(data / 'server' / 'jobs.log').read_text()[-1500:]}")
            assert (data / "media" / made["audioRef"]).stat().st_size > 100_000 and made["durationSeconds"] > 30, made
            assert made["styleId"] == "gentle-game", made
            return f"{made['durationSeconds']:.0f} s of it in {time.monotonic() - began:.0f} s"

        def outside() -> None:
            opened = subprocess.run(["lsof", "-p", str(first.server), "-Fn"], capture_output=True, text=True).stdout
            allowed = (str(app), str(data), "/System/", "/usr/", "/dev/", "/private/var/", "/Library/Preferences/",
                       "/loky-")  # a semaphore the map's layout asks for, which has a name and is no file
            strange = sorted({line[1:] for line in opened.splitlines() if line.startswith("n/")
                              and line != "n/" and not line[1:].startswith(allowed)})
            assert not strange, strange

        check("what it does not carry is said to be absent", bare)
        check("a later version will know its database", schema)
        check("it asks whether there is a newer version", asks)
        check("characters have their strokes", strokes)
        check("Japanese words have their pitch", accents)
        check("a provider is reached, and refuses a wrong key", provider)
        check("a provider's model draws the map", map_drawn)
        check("a music style can be heard", sample)
        check("a loop is made over it", loop)
        check("the server has nothing open but its own files and macOS's", outside)
        check("closing it closes the server", lambda: f"{first.end(signal.SIGTERM):.1f} s")

        with socket.socket() as other:
            other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            other.bind(("127.0.0.1", first.port))
            other.listen(1)
            moved = Opened(app, data)

            def elsewhere() -> str:
                assert moved.port != first.port
                assert moved.ask("/providers") is not None
                return f"port {moved.port}"

            check("with its port taken it opens on another", elsewhere)
        check("killing it closes the server too", lambda: f"{moved.end(signal.SIGKILL):.1f} s")
        times = []
        for _ in range(3):
            again = Opened(app, data)
            times.append(again.seconds)
            again.end(signal.SIGTERM)
        print(f"        later openings answered in {', '.join(f'{each:.1f}' for each in times)} s")
        check("running it has not changed it", lambda: signature(app))
    print("Acervo Desktop is ready to give away" if not failures else f"{failures} checks failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
