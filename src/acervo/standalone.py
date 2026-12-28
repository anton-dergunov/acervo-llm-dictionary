"""The server for one person on one computer, run by the application that shows it
(`docs/architecture/server.md`, "Standalone").

`acervo.admin serve` is a service: it is given a port, is signed in to, and outlives whoever looks at
it. This is the same application started by the Mac app it is shipped in, and differs in what that needs:

- **It chooses its own port** and says which. The web view keeps what it stores per address, so the
  port used last time is tried first; a taken one is never a reason not to open.
- **It signs its one owner in.** The account is made on the first start with a password nobody is
  told, and every start hands the application a session of its own.
- **It lives exactly as long as the application**, which holds the other end of its standard input:
  that closes however the application ends, so a crash leaves no server behind.
- **One at a time per data directory.** Two servers over one database would each run its jobs.
- **It is its own loop generator**, when the application carries the recorded music: LexiBeat's service
  answers at `/lexibeat` in this process, and everything else reaches it by address as it reaches a
  container. A second process would be one more thing to start, watch and stop.

**It says one thing, once.** The answer to being started is one JSON line on standard output:
`{"ready": {"url", "session"}}`, or `{"refused": {"code", "message"}}` with a sentence for the person at
the screen. Nothing else is ever written there. Its logs go to standard error and to
the files beside the database.
"""

from __future__ import annotations

import argparse
import asyncio
import errno
import fcntl
import json
import logging
import os
import secrets
import shutil
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import IO, Any

from acervo import activity
from acervo.db.bootstrap import SchemaOutOfDate
from acervo.services.conversion import ConversionFailed
from acervo.settings import Settings
from acervo.settings import settings as read_settings

HOST = "127.0.0.1"
# In the registered range, where the system hands nothing out by itself, and clear of the ports a
# deployment and the self-hosted Mac app use (27701 to 27703).
PORTS = range(27704, 27724)
PORT_FILE = "port"
LOCK_FILE = "in-use"
# A name for the one account. Never shown and never typed: the application is handed a session.
OWNER = "owner@acervo.example.com"
# How long requests in flight have once the application is gone. The interface holds `/events` open for
# as long as it is there, so without a limit a stop would wait for a stream that never ends.
GRACE_SECONDS = 2
# Longer than a stopping server takes.
LOCK_WAIT_SECONDS = 5

NOT_STARTED = "Acervo could not start. Your words have not been changed. Try opening it again."


class Refused(RuntimeError):
    """It cannot start. The message is what the person at the screen is told."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def data_lock(directory: Path, wait: float = LOCK_WAIT_SECONDS) -> IO[str]:
    """Hold this data directory for as long as the file stays open. The system lets go of it when the
    process ends, however it ends, so there is no stale lock to clear up. A held one is waited for,
    because closing Acervo and opening it again at once meets the server that is just stopping."""
    directory.mkdir(parents=True, exist_ok=True)
    held = (directory / LOCK_FILE).open("a+")
    until = time.monotonic() + wait
    while True:
        try:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return held
        except BlockingIOError:
            if time.monotonic() < until:
                time.sleep(0.1)
                continue
            held.close()
            raise Refused("already_open", "Acervo is already open on this Mac, with the same words.") from None


def answers(port: int) -> bool:
    """Whether something on this Mac already serves this port. Asked, because binding does not say: a
    program listening on every address does not stop another from taking the port on this one, which
    would then be answered here instead of there."""
    try:
        with socket.create_connection((HOST, port), timeout=0.5):
            return True
    except OSError:
        return False


def bind(directory: Path, ports: Iterable[int] = PORTS) -> socket.socket:
    """A listening socket: on the port used last time, else on the first free one of `ports`, else on
    any the system has. Bound here and handed to the server as it is, so nothing can take the port
    between choosing it and using it."""
    remembered = directory / PORT_FILE
    try:
        last = [int(remembered.read_text(encoding="utf-8"))]
    except (OSError, ValueError):
        last = []
    for port in [*(port for port in last if 1024 <= port <= 65535), *ports, 0]:
        if port and answers(port):
            continue
        found = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # Without it, a port this server itself just left is refused for a minute after a restart.
        found.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            found.bind((HOST, port))
            found.listen(128)
        except OSError:
            found.close()
            continue
        chosen = found.getsockname()[1]
        if [chosen] != last:
            remembered.write_text(str(chosen), encoding="utf-8")
        return found
    raise Refused("no_port", "This Mac has no free network port for Acervo to use. Restart the Mac and try again.")


def owner_session(secret: str, url: str) -> dict[str, str]:
    """A fresh session for the one account, made first if this is the first start."""
    from acervo.api import auth
    from acervo.repository import accounts

    held = accounts.all_ids()
    if not held:
        accounts.create(OWNER, secrets.token_urlsafe(32))
        held = accounts.all_ids()
    user = accounts.by_id(held[0])
    assert user is not None
    return {"baseUrl": url, "email": user["email"], "token": auth.mint(secret, user), "userId": user["id"]}


class Generator:
    """LexiBeat's service, made when it is first asked for anything: importing it takes about a second,
    which nobody opening Acervo should wait for."""

    def __init__(self, acervo: str, beds: Path, output: Path) -> None:
        self._about = (acervo, beds, output)
        self._making = threading.Lock()
        self._app: Any = None

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        app = self._app or await asyncio.to_thread(self._make)
        await app(scope, receive, send)

    def _make(self) -> Any:
        with self._making:
            if self._app is None:
                from acervo.loops import generator

                acervo, beds, output = self._about
                # What an earlier run left: its operations are gone, so nobody can ask for these.
                shutil.rmtree(output, ignore_errors=True)
                self._app = generator.create(acervo, generator.ServiceConfig(
                    output_root=output, recorded_beds=beds, max_pending=4, retain_loops=4))
            return self._app


def carry_generator(app: Any, settings: Settings, url: str) -> None:
    """Answer as the loop generator too, where there is recorded music for it."""
    from starlette.routing import Mount

    from acervo.api.app import API_ROOT

    beds = settings.loop_beds_path
    if beds is None or not beds.is_dir():
        return
    # Before the interface's routes, which answer every path that is left.
    app.router.routes.insert(0, Mount("/lexibeat", app=Generator(
        url + API_ROOT, beds, settings.database_path.parent / "renders")))
    settings.lexibeat_url = f"{url}/lexibeat/api/v1"


def when_closed(held: IO[bytes], then: Callable[[], None]) -> threading.Thread:
    """Call `then` once the other end of `held` is gone. Nothing is ever said on it."""

    def wait() -> None:
        while held.read(1024):
            pass
        then()

    waiting = threading.Thread(target=wait, name="acervo-application", daemon=True)
    waiting.start()
    return waiting


def run(settings: Settings, application: IO[bytes], say: Callable[[dict[str, Any]], None]) -> int:
    import uvicorn

    from acervo.api.app import create_app, open_activity_log

    directory = settings.database_path.parent
    try:
        lock = data_lock(directory)
    except Refused as refusal:
        say({"refused": {"code": refusal.code, "message": str(refusal)}})
        return 1
    # Before anything can fail, so that a start that fails is in the log with its reason.
    open_activity_log(settings)
    try:
        # Where Settings ▸ Dictionaries puts one. The image makes the folder for a self-hosted server.
        settings.dictionaries_path.mkdir(parents=True, exist_ok=True)
        listening = bind(directory)
        url = f"http://{HOST}:{listening.getsockname()[1]}"
        # Its own pages are the only ones with any business here, and a browser is on the same Mac.
        settings.cors_origins = url
        app = create_app(settings)
        carry_generator(app, settings, url)
        session = owner_session(app.state.jwt_secret, url)
    except Exception as failure:  # noqa: BLE001 — whatever it is, the person at the screen is told
        refusal = _refusal(failure, directory)
        activity.note("standalone start refused", failed=True, code=refusal.code,
                      message=str(refusal), reason=f"{type(failure).__name__}: {failure}")
        say({"refused": {"code": refusal.code, "message": str(refusal)}})
        return 1

    # No access log: nobody reads one here, and the application keeps this output in a file.
    config = uvicorn.Config(app, log_level="info", access_log=False, timeout_graceful_shutdown=GRACE_SECONDS)

    class Server(uvicorn.Server):
        async def startup(self, sockets: list[socket.socket] | None = None) -> None:
            await super().startup(sockets=sockets)
            if self.started:
                say({"ready": {"url": url, "session": session}})

    server = Server(config)
    when_closed(application, lambda: setattr(server, "should_exit", True))
    server.run(sockets=[listening])
    lock.close()
    if server.started:
        return 0
    activity.note("standalone start refused", failed=True, code="failed", message=NOT_STARTED)
    say({"refused": {"code": "failed", "message": NOT_STARTED}})
    return 1


def _refusal(failure: Exception, directory: Path) -> Refused:
    if isinstance(failure, Refused):
        return failure
    if isinstance(failure, SchemaOutOfDate):
        return Refused("other_version", "Your words were saved by a newer version of Acervo, and this one "
                       "cannot read them. They have not been changed. Download the newest version to open them.")
    if isinstance(failure, ConversionFailed):
        return Refused("not_converted", "Your words were saved by an earlier version of Acervo, and could not be "
                       "brought up to this one. They have not been changed, and the earlier version still opens "
                       f"them. The reason was: {failure}")
    if isinstance(failure, OSError) and failure.errno == errno.ENOSPC:
        return Refused("disk_full", "This Mac's disk is full, so Acervo cannot open. Free some space and try again.")
    return Refused("failed", f"Acervo could not open your words, which are in {directory}. "
                   f"They have not been changed. The reason was: {failure}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m acervo.standalone", description=__doc__.splitlines()[0])
    parser.parse_args(argv)
    # The line out keeps the real standard output to itself: anything a library prints goes to standard
    # error, where it cannot be taken for an answer.
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)

    def say(message: dict[str, Any]) -> None:
        out.write(json.dumps(message, ensure_ascii=False) + "\n")
        out.flush()

    code = run(read_settings(), sys.stdin.buffer, say)
    logging.shutdown()
    # Not a return: a model call in flight holds a thread the interpreter would wait minutes for, with
    # nobody left to read the answer. The database is written in transactions, so nothing is cut short.
    os._exit(code)


if __name__ == "__main__":
    main()
