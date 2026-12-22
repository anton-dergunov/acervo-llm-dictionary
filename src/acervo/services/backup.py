"""The nightly git backup: the owner's vocabulary as JSON and their pictures, pushed to their own
repository (`docs/features/export.md`, "Backup to git").

It is the copy that leaves the machine. The snapshots sit on the same disks as the database; this goes
to a repository the owner chose, with a token they pasted in Settings ▸ Data. Git suits it because
the tree is a different representation from the database (it survives a schema bug that corrupts
SQLite) and because one file per word makes `git log -- <file>` that word's whole edit history.

The tree is regenerated whole on every run and committed on top of the remote's head, so a run never
merges anything and a lost working copy costs one shallow fetch. Nothing is committed when nothing
changed. Pictures are named by a digest of their bytes, so git stores each one once.

The token never reaches a command line, a URL, the working copy's configuration or a log: git asks
for it through an inline credential helper that reads it from the child's environment.

Left out on purpose: recordings, loop and story audio, and anything that is not one owner's
vocabulary. The format is the wire projection (`domain/projection.py`), read back by a person or a
one-off script, never by the application.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from acervo import activity
from acervo.domain import SCHEMA_VERSION
from acervo.errors import ApiError
from acervo.repository import graph
from acervo.settings import Settings

FORMAT = 1
BRANCH = "main"
SECRETS_FILE = "backup.secrets.json"
WORK_DIRECTORY = "git-backup"
PICTURES = "pictures"

# Records that belong to a word, and the field that leads to it.
WORD_PARTS = ("senses", "attestations", "examples", "imagePrompts", "pronunciations", "studyStates")
# Records that belong to a loop or a story, and the field that names it.
LOOP_PARTS = ("loopItems", "loopCues")
STORY_PARTS = ("storyParts", "storyWords")
# Everything else is one file per collection.
TOP_LEVEL = ("vocabularies", "topics", "beds", "plays")

# Network operations stop when a transfer stalls, not after a fixed time: a first push of the
# owner's pictures is most of a gigabyte. Local operations are bounded.
STALLED_BYTES_PER_SECOND = "1000"
STALLED_SECONDS = "120"
LOCAL_SECONDS = 600
LS_REMOTE_SECONDS = 30

README = """# Acervo backup

Written by Acervo every night when something changed. Edits made here are overwritten by the next
backup.

- `acervo-backup.json`: the format of this tree and the schema version of the records.
- `<language>/<lemma>.<id>.json`: one word, with its senses, examples, attestations, picture
  prompts, pronunciations and study state. `git log --follow -- <file>` is its edit history.
- `loops/<id>.json`, `stories/<id>.json`: a loop or a story with its parts.
- `vocabularies.json`, `topics.json`, `beds.json`, `plays.json`.
- `pictures/`: every picture a word or story names, by the name the records give it.

Records are as the Acervo server sends them to a device. Deleted records are left out; the history
holds them. Recordings are not included.
"""

_lock = threading.Lock()


class GitFailed(RuntimeError):
    """A git command failed. The message is one sentence for the owner, with no secret in it."""


@dataclass(frozen=True)
class Config:
    remote: str
    token: str


# ── configuration ──────────────────────────────────────────────────────────


def secrets_path(settings: Settings) -> Path:
    return Path(settings.database_path).parent / SECRETS_FILE


def work_root(settings: Settings) -> Path:
    return Path(settings.database_path).parent / WORK_DIRECTORY


def working_copy(settings: Settings, owner: str) -> Path:
    return work_root(settings) / owner


def _last_run_path(settings: Settings, owner: str) -> Path:
    # Beside the working copy rather than in it, so it is never committed.
    return work_root(settings) / f"{owner}.last-run.json"


def _read_document(target: Path) -> dict[str, Any]:
    try:
        document = json.loads(target.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return document if isinstance(document, dict) else {}


def _write_document(target: Path, document: Mapping[str, Any]) -> None:
    """Mode 600, written beside and renamed over, as `provider_secrets.py` writes its file."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.writing")
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(handle, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        json.dump(document, stream, ensure_ascii=False, indent=1, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, target)


def configured(settings: Settings, owner: str) -> Config | None:
    entry = _read_document(secrets_path(settings)).get(owner)
    if not isinstance(entry, dict) or not entry.get("remote") or not entry.get("token"):
        return None
    return Config(str(entry["remote"]), str(entry["token"]))


def store(settings: Settings, owner: str, remote: str, token: str) -> None:
    """Keep this owner's remote and token. Checked by `configure`; written as given here."""
    with _lock:
        document = _read_document(secrets_path(settings))
        document[owner] = {"remote": remote, "token": token}
        _write_document(secrets_path(settings), document)


def masked(token: str) -> str:
    """The first and last four characters, and only for a token long enough to keep the rest hidden."""
    return f"{token[:4]}…{token[-4:]}" if len(token) >= 16 else "…"


def validated_remote(text: Any) -> str:
    """An HTTPS address with no user or password in it. Raises `ApiError` with the reason."""
    remote = str(text or "").strip()
    parts = urlsplit(remote)
    if not remote or any(character.isspace() for character in remote):
        raise ApiError(400, "invalid_input", "Give the repository's HTTPS address.")
    if parts.scheme != "https" or not parts.hostname or parts.path in ("", "/"):
        raise ApiError(400, "invalid_input",
                       "Give the repository's HTTPS address, such as "
                       "https://github.com/you/acervo-backup.git.")
    if parts.username or parts.password:
        raise ApiError(400, "invalid_input",
                       "Leave the user and token out of the address; the token has its own field.")
    return remote


def configure(settings: Settings, owner: str, remote: Any, token: Any) -> None:
    """Check the address and token against the repository, then keep them.

    An empty token keeps the one already kept. The check is one `git ls-remote`, so a wrong token or
    address is refused while the owner is still looking.
    """
    address = validated_remote(remote)
    given = str(token or "").strip()
    if not given:
        held = configured(settings, owner)
        if held is None:
            raise ApiError(400, "invalid_input", "Paste a token that may write to the repository.")
        given = held.token
    try:
        check_access(address, given)
    except GitFailed as failure:
        raise ApiError(422, "backup_refused", str(failure)) from failure
    store(settings, owner, address, given)
    activity.note("backup configured", owner=owner, remote=address)


def forget(settings: Settings, owner: str) -> None:
    """Forget the remote and the token, and remove the working copy. The repository is untouched."""
    with _lock:
        document = _read_document(secrets_path(settings))
        document.pop(owner, None)
        _write_document(secrets_path(settings), document)
    shutil.rmtree(working_copy(settings, owner), ignore_errors=True)
    _last_run_path(settings, owner).unlink(missing_ok=True)
    activity.note("backup removed", owner=owner)


def last_run(settings: Settings, owner: str) -> dict[str, Any] | None:
    found = _read_document(_last_run_path(settings, owner))
    return found or None


def view(settings: Settings, owner: str) -> dict[str, Any]:
    held = configured(settings, owner)
    return {
        "remote": held.remote if held else None,
        "token": masked(held.token) if held else None,
        "lastRun": last_run(settings, owner),
    }


# ── git ────────────────────────────────────────────────────────────────────

# git calls this with `get`, `store` or `erase`; it answers every one the same, and only `get` reads
# the answer. The token comes from the child's environment, never from a command line.
_CREDENTIALS = '!f() { echo username=acervo; echo "password=$ACERVO_BACKUP_TOKEN"; }; f'


def _environment(token: str, home: Path) -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        # The server's user may have no home; git reads no configuration but what is given here.
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_HTTP_LOW_SPEED_LIMIT": STALLED_BYTES_PER_SECOND,
        "GIT_HTTP_LOW_SPEED_TIME": STALLED_SECONDS,
        "LC_ALL": "C",
        "ACERVO_BACKUP_TOKEN": token,
    }


def _sentence(stderr: str, token: str, remote: str) -> str:
    """git's complaint as one sentence the owner can act on."""
    text = stderr.replace(token, "…") if token else stderr
    lowered = text.lower()
    host = urlsplit(remote).hostname or remote
    if any(sign in lowered for sign in ("authentication failed", "could not read username",
                                        "could not read password", "403", "401",
                                        "invalid username or password", "permission to")):
        return (f"{host} refused the token. Check that it has not expired and may read and write "
                "the repository's contents.")
    if "not found" in lowered and "remote ref" not in lowered:
        return f"There is no repository at {remote}, or the token cannot see it."
    if any(sign in lowered for sign in ("could not resolve host", "failed to connect",
                                        "connection timed out", "operation timed out",
                                        "network is unreachable", "too slow")):
        return f"{host} could not be reached: {_last_line(text)}"
    if "rejected" in lowered or "failed to push" in lowered:
        return f"The repository refused the push: {_last_line(text)}"
    return f"git failed: {_last_line(text)}"


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    useful = [line for line in lines if not line.startswith("hint:")]
    return (useful or lines or ["no message"])[-1][:300]


def _git(where: Path, token: str, remote: str, *arguments: str, network: bool = False) -> str:
    command = [
        "git", "-c", "credential.helper=", "-c", f"credential.helper={_CREDENTIALS}",
        "-c", "user.name=Acervo", "-c", "user.email=acervo@backup.example.com",
        "-c", "core.quotepath=off", "-c", f"init.defaultBranch={BRANCH}",
        "-c", "gc.auto=0", *arguments,
    ]
    try:
        finished = subprocess.run(  # noqa: S603 - a fixed program; arguments are never a shell
            command, cwd=where, env=_environment(token, where), capture_output=True, text=True,
            timeout=None if network else LOCAL_SECONDS, check=False,
        )
    except FileNotFoundError as missing:
        raise GitFailed("git is not installed where the server runs.") from missing
    except subprocess.TimeoutExpired as slow:
        raise GitFailed(f"git {arguments[0]} took longer than {LOCAL_SECONDS} seconds.") from slow
    if finished.returncode != 0:
        raise GitFailed(_sentence(finished.stderr or finished.stdout, token, remote))
    return finished.stdout


def check_access(remote: str, token: str) -> None:
    """Ask the repository for its branches with this token. Raises `GitFailed` with the reason."""
    with tempfile.TemporaryDirectory(prefix="acervo-backup-") as scratch:
        try:
            subprocess.run(  # noqa: S603
                ["git", "-c", "credential.helper=", "-c", f"credential.helper={_CREDENTIALS}",
                 "ls-remote", "--heads", remote],
                cwd=scratch, env=_environment(token, Path(scratch)), capture_output=True, text=True,
                timeout=LS_REMOTE_SECONDS, check=True,
            )
        except FileNotFoundError as missing:
            raise GitFailed("git is not installed where the server runs.") from missing
        except subprocess.TimeoutExpired as slow:
            raise GitFailed(f"{urlsplit(remote).hostname or remote} did not answer within "
                            f"{LS_REMOTE_SECONDS} seconds.") from slow
        except subprocess.CalledProcessError as refused:
            raise GitFailed(_sentence(refused.stderr or "", token, remote)) from refused


# ── the tree ───────────────────────────────────────────────────────────────


def _document(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _by_id(records: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return sorted(records, key=lambda record: str(record.get("id", "")))


_UNSAFE = re.compile(r"[\x00-\x1f\x7f/\\:*?\"<>|]+")


def _file_stem(text: str, fallback: str) -> str:
    cleaned = _UNSAFE.sub("-", text).strip().lstrip(".").strip()
    return cleaned[:60].strip() or fallback


def _language_directory(text: str) -> str:
    cleaned = _file_stem(text, "unknown")
    return cleaned if cleaned not in (PICTURES, "loops", "stories") else f"{cleaned}-words"


@dataclass(frozen=True)
class Tree:
    files: dict[str, bytes]  # path in the tree → bytes, pictures aside
    pictures: set[str]  # file names under pictures/, each a media reference's base name
    sources: dict[str, Path]  # picture name → where it is in the media directory
    words: int


def tree(settings: Settings, owner: str) -> Tree:
    """What the repository should hold for this owner, read from the graph now."""
    changes = graph.pull(owner, 0)["changes"]
    live = {key: [record for record in records if not record.get("deleted")]
            for key, records in changes.items()}

    lexemes = {record["id"]: record for record in live.get("lexemes", [])}
    sense_to_word = {record["id"]: record.get("lexemeId") for record in live.get("senses", [])}
    words: dict[str, dict[str, list]] = {identifier: {} for identifier in lexemes}
    loose: dict[str, list] = {}
    for key in WORD_PARTS:
        for record in live.get(key, []):
            word = record.get("lexemeId") or sense_to_word.get(record.get("senseId") or "")
            if word in words:
                words[word].setdefault(key, []).append(record)
            else:
                loose.setdefault(key, []).append(record)

    files: dict[str, bytes] = {
        "README.md": README.encode("utf-8"),
        "acervo-backup.json": _document({"format": FORMAT, "schemaVersion": SCHEMA_VERSION}),
    }
    for identifier, word in lexemes.items():
        directory = _language_directory(str(word.get("language") or ""))
        stem = _file_stem(str(word.get("lemma") or word.get("headword") or ""), "word")
        parts = {key: _by_id(records) for key, records in sorted(words[identifier].items())}
        files[f"{directory}/{stem}.{identifier}.json"] = _document({"lexeme": word, **parts})

    for directory, single, parts, link in (("loops", "loop", LOOP_PARTS, "loopId"),
                                           ("stories", "story", STORY_PARTS, "storyId")):
        held = {record["id"]: {single: record} for record in live.get(directory, [])}
        for key in parts:
            for record in live.get(key, []):
                owner_of = held.get(record.get(link) or "")
                if owner_of is None:
                    loose.setdefault(key, []).append(record)
                else:
                    owner_of.setdefault(key, []).append(record)
        for identifier, document in held.items():
            for key in parts:
                if key in document:
                    document[key] = _by_id(document[key])
            files[f"{directory}/{identifier}.json"] = _document(document)

    for key in TOP_LEVEL:
        files[f"{key}.json"] = _document(_by_id(live.get(key, [])))
    for key, records in sorted(loose.items()):
        # A record whose word, loop or story is not in the vocabulary: kept, never dropped.
        files[f"unattached-{key}.json"] = _document(_by_id(records))

    media = Path(settings.media_path)
    sources: dict[str, Path] = {}
    for records in live.values():
        for record in records:
            reference = record.get("imageRef")
            if isinstance(reference, str) and reference.strip():
                sources[Path(reference).name] = media / reference
    return Tree(files, set(sources), sources, len(lexemes))


def _write(root: Path, wanted: Tree) -> int:
    """Make the working copy hold exactly `wanted`, touching only what differs. Says how many named
    pictures were missing from the media directory."""
    pictures = root / PICTURES
    for path in sorted(root.rglob("*"), reverse=True):
        relative = path.relative_to(root)
        if relative.parts[0] == ".git":
            continue
        if path.is_dir():
            if not any(path.iterdir()):
                path.rmdir()
            continue
        key = relative.as_posix()
        if relative.parts[0] == PICTURES and len(relative.parts) == 2:
            if relative.parts[1] not in wanted.pictures:
                path.unlink()
        elif key not in wanted.files:
            path.unlink()
    for key, content in wanted.files.items():
        target = root / key
        if target.is_file() and target.read_bytes() == content:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    missing = 0
    for name in sorted(wanted.pictures):
        target = pictures / name
        if target.is_file():
            continue
        source = wanted.sources[name]
        if not source.is_file():
            missing += 1
            continue
        pictures.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    # Directories a removed file left empty.
    for path in sorted(root.rglob("*"), reverse=True):
        if path.is_dir() and path.relative_to(root).parts[0] != ".git" and not any(path.iterdir()):
            path.rmdir()
    return missing


def _summary(name_status: str) -> str:
    """"Backup: 2 words added, 3 changed; 4 pictures added", from `git diff --name-status`."""
    counts: Counter[tuple[str, str]] = Counter()
    for line in name_status.splitlines():
        if not line.strip():
            continue
        status, _, path = line.partition("\t")
        verb = {"A": "added", "D": "removed"}.get(status[:1], "changed")
        top = path.split("/", 1)[0]
        if top == PICTURES:
            noun = "picture"
        elif "/" in path and top not in ("loops", "stories"):
            noun = "word"
        elif top == "loops":
            noun = "loop"
        elif top == "stories":
            noun = "story"
        else:
            noun = "other file"
        counts[(noun, verb)] += 1
    groups = []
    for noun in ("word", "picture", "loop", "story", "other file"):
        said = [f"{counts[(noun, verb)]} {verb}" for verb in ("added", "changed", "removed")
                if counts[(noun, verb)]]
        if said:
            total = sum(counts[(noun, verb)] for verb in ("added", "changed", "removed"))
            plural = noun if total == 1 else ("stories" if noun == "story" else f"{noun}s")
            groups.append(f"{plural}: {', '.join(said)}")
    return "Backup: " + ("; ".join(groups) or "no changes")


# ── a run ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Outcome:
    outcome: str  # committed | unchanged
    commit: str
    words: int
    pictures: int
    missing: int
    message: str


def _record(settings: Settings, owner: str, document: Mapping[str, Any]) -> None:
    _write_document(_last_run_path(settings, owner), document)


def run(settings: Settings, owner: str, *, now: datetime | None = None) -> Outcome | None:
    """Back this owner up now. None when no repository is set.

    Raises `ApiError` (`backup_failed`) with the sentence the activity log and the job carry.
    """
    held = configured(settings, owner)
    if held is None:
        return None
    moment = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    root = working_copy(settings, owner)
    started = time.monotonic()
    try:
        outcome = _run(settings, owner, held, root)
    except (GitFailed, OSError) as failure:
        sentence = str(failure) if isinstance(failure, GitFailed) else \
            f"The backup could not be written in {root}: {failure}"
        previous = last_run(settings, owner) or {}
        _record(settings, owner, {**{key: previous.get(key) for key in ("commit", "words", "pictures")},
                                  "at": moment, "outcome": "failed", "error": sentence,
                                  "lastSuccessAt": previous.get("lastSuccessAt")})
        activity.note("backup failed", failed=True, owner=owner, error=sentence)
        raise ApiError(502, "backup_failed", sentence) from failure
    _record(settings, owner, {"at": moment, "outcome": outcome.outcome, "commit": outcome.commit,
                              "words": outcome.words, "pictures": outcome.pictures,
                              "missing": outcome.missing, "message": outcome.message,
                              "lastSuccessAt": moment})
    seconds = round(time.monotonic() - started, 1)
    if outcome.outcome == "committed":
        activity.note("backup committed", owner=owner, commit=outcome.commit, words=outcome.words,
                      pictures=outcome.pictures, missing=outcome.missing, seconds=seconds,
                      message=outcome.message)
    else:
        activity.note("backup unchanged", owner=owner, commit=outcome.commit, words=outcome.words,
                      pictures=outcome.pictures, seconds=seconds)
    return outcome


def _run(settings: Settings, owner: str, held: Config, root: Path) -> Outcome:
    def git(*arguments: str, network: bool = False) -> str:
        return _git(root, held.token, held.remote, *arguments, network=network)

    root.mkdir(parents=True, exist_ok=True)
    if not (root / ".git").is_dir():
        git("init", "--quiet")
    git("config", "remote.origin.url", held.remote)
    try:
        git("fetch", "--quiet", "--depth=1", "origin", BRANCH, network=True)
        on_remote = True
    except GitFailed as failure:
        if "couldn't find remote ref" not in str(failure).lower():
            raise
        on_remote = False  # an empty repository: this run makes its first commit
    if on_remote:
        git("reset", "--quiet", "--mixed", "FETCH_HEAD")
    else:
        # A commit made here whose push failed is not on the remote, so it is not a base.
        subprocess.run(["git", "update-ref", "-d", "HEAD"], cwd=root,  # noqa: S603, S607
                       env=_environment(held.token, root), capture_output=True, check=False)

    wanted = tree(settings, owner)
    missing = _write(root, wanted)
    git("add", "--all")
    changed = git("diff", "--cached", "--name-status", "--no-renames")
    pictures = len(wanted.pictures) - missing
    if not changed.strip():
        head = git("rev-parse", "--short", "HEAD").strip() if on_remote else ""
        return Outcome("unchanged", head, wanted.words, pictures, missing, "")
    message = _summary(changed)
    git("commit", "--quiet", "--no-verify", "-m", message)
    git("push", "--quiet", "origin", f"HEAD:refs/heads/{BRANCH}", network=True)
    return Outcome("committed", git("rev-parse", "--short", "HEAD").strip(), wanted.words, pictures,
                   missing, message)
