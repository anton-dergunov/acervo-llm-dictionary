"""Putting a compiled dictionary on this server, and taking it away (`docs/features/dictionaries.md`,
"Installing one").

The files come from the GitHub release that `dictionaries/release.json` names, and nothing is used before its
digest agrees. What lands is the same three files a deploy sends, so the listing, the reader and the checks need
to know nothing about where a dictionary came from.

**Settings takes away only what Settings put there.** Such a dictionary says `fromRelease` in its metadata. One
that came with a deploy does not, and is the owner's to manage from where it was compiled.

A download is done in stretches and continues where it stopped, whatever stopped it: the caller decides how
long one may take (`work/dictionaries.py`).
"""

from __future__ import annotations

import errno
import hashlib
import json
import re
import shutil
import time
import zipfile
from collections.abc import Callable
from pathlib import Path

import httpx

from acervo import activity
from acervo.dictionaries.release import Published
from acervo.errors import ApiError

#: Inside the dictionaries folder, so that a finished file is moved into place and never copied. The listing
#: reads only the folder's own files.
WAITING = ".installing"
EXTENSIONS = ("dict", "idx", "json")
CHUNK = 256 * 1024
#: What has to stay free beside the dictionary itself: the database is usually on the same disk.
SPARE_BYTES = 200_000_000
#: How long a download nobody continued is kept.
KEPT_SECONDS = 24 * 3600
#: Joined to the folder, so an odd one must not reach outside it.
IDENTIFIER = re.compile(r"[a-z0-9-]+")
TIMEOUT = httpx.Timeout(30.0, connect=15.0)

UNREACHABLE = "GitHub, where the dictionaries are published, could not be reached. Check the connection and try again."
DAMAGED = "The dictionary arrived damaged and was not installed. Try again."


def part(directory: Path, wanted: Published) -> Path:
    """The download so far. Named by the digest, so what is left of another release is never continued."""
    return directory / WAITING / f"{wanted.sha256}.part"


def _received(directory: Path, wanted: Published) -> int:
    try:
        return part(directory, wanted).stat().st_size
    except FileNotFoundError:
        return 0


def download(directory: Path, wanted: Published, going_on: Callable[[int], bool]) -> bool:
    """Fetch more of it, until it is all here (True) or `going_on` says to stop (False). `going_on` is told how
    many bytes there are, after each piece."""
    target = part(directory, wanted)
    received = _received(directory, wanted)
    if received >= wanted.bytes:
        return True
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        _make_room(directory, wanted, received)
        # The whole file is asked for as it is: a compressed answer would not have the published digest.
        headers = {"Accept-Encoding": "identity"} | ({"Range": f"bytes={received}-"} if received else {})
        with httpx.stream("GET", wanted.url, headers=headers, timeout=TIMEOUT, follow_redirects=True) as answer:
            if answer.status_code not in (200, 206):
                raise ApiError(502, "dictionary_not_published",
                               f"GitHub answered with status {answer.status_code} instead of the dictionary. "
                               "Try again later.", noted={"url": wanted.url})
            if answer.status_code == 200:
                received = 0  # it sent all of it again
            with target.open("ab" if received else "wb") as held:
                for piece in answer.iter_bytes(CHUNK):
                    held.write(piece)
                    received += len(piece)
                    if received > wanted.bytes:
                        break
                    if not going_on(received) and received < wanted.bytes:
                        return False
    except httpx.HTTPError as failure:
        raise ApiError(502, "dictionary_unreachable", UNREACHABLE,
                       noted={"reason": f"{type(failure).__name__}: {failure}"}) from failure
    except OSError as failure:
        raise _not_written(failure) from failure
    if received != wanted.bytes:
        if received > wanted.bytes:
            target.unlink(missing_ok=True)
            raise ApiError(502, "dictionary_damaged", DAMAGED)
        raise ApiError(502, "dictionary_unreachable", UNREACHABLE)  # cut short: the next try continues
    return True


def install(directory: Path, wanted: Published) -> None:
    """Check what was downloaded, and put it in place of any copy there is."""
    archive = part(directory, wanted)
    unpacked = directory / WAITING / wanted.id
    names = [f"{wanted.id}.{extension}" for extension in EXTENSIONS]
    try:
        with archive.open("rb") as held:
            if hashlib.file_digest(held, "sha256").hexdigest() != wanted.sha256:
                raise ApiError(502, "dictionary_damaged", DAMAGED)
        shutil.rmtree(unpacked, ignore_errors=True)
        unpacked.mkdir(parents=True)
        with zipfile.ZipFile(archive) as packed:
            for name in names:
                with packed.open(name) as source, (unpacked / name).open("wb") as target:
                    shutil.copyfileobj(source, target, CHUNK)
        # A dictionary is there when its `.json` is: gone first and back last, so nobody reads one
        # version's index with another's entries.
        (directory / names[-1]).unlink(missing_ok=True)
        for name in names:
            (unpacked / name).replace(directory / name)
    except ApiError:
        archive.unlink(missing_ok=True)  # damaged: continuing it would never end well
        raise
    except (KeyError, zipfile.BadZipFile) as failure:
        archive.unlink(missing_ok=True)
        raise ApiError(502, "dictionary_damaged", DAMAGED, noted={"reason": str(failure)}) from failure
    except OSError as failure:
        raise _not_written(failure) from failure
    shutil.rmtree(unpacked, ignore_errors=True)
    archive.unlink(missing_ok=True)
    # And what earlier attempts left behind. A recent one may be another dictionary taking its turn.
    for left in (directory / WAITING).glob("*.part"):
        if left.stat().st_mtime < time.time() - KEPT_SECONDS:
            left.unlink(missing_ok=True)


def give_up(directory: Path, wanted: Published) -> None:
    """Forget a download that was cancelled."""
    part(directory, wanted).unlink(missing_ok=True)


def remove(directory: Path, identifier: str) -> None:
    held = _metadata(directory, identifier)
    if held is None:
        raise ApiError(404, "not_found", "That dictionary is not installed.")
    if not held.get("fromRelease"):
        raise ApiError(409, "dictionary_not_from_settings",
                       "That dictionary was not installed from Settings, so it cannot be removed here.")
    try:
        for extension in reversed(EXTENSIONS):
            (directory / f"{identifier}.{extension}").unlink(missing_ok=True)
    except OSError as failure:
        raise ApiError(500, "dictionary_not_removed", "Acervo could not remove that dictionary.",
                       noted={"reason": str(failure)}) from failure
    activity.note("dictionary removed", dictionary=identifier)


def _metadata(directory: Path, identifier: str) -> dict | None:
    if not IDENTIFIER.fullmatch(identifier):
        return None
    try:
        found = json.loads((directory / f"{identifier}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) else None


def _make_room(directory: Path, wanted: Published, received: int) -> None:
    needed = wanted.bytes - received + wanted.installedBytes + SPARE_BYTES
    if shutil.disk_usage(directory).free < needed:
        raise ApiError(507, "disk_full", "There is not enough free disk space for this dictionary. "
                       f"It needs {needed / 1e6:.0f} MB.")


def _not_written(failure: OSError) -> ApiError:
    if failure.errno == errno.ENOSPC:
        return ApiError(507, "disk_full", "The disk is full, so the dictionary was not installed.")
    return ApiError(500, "dictionary_not_written", "Acervo could not write to its dictionaries folder.",
                    noted={"reason": str(failure)})
