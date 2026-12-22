"""Deleting an account: its rows, its files, and the snapshot taken before either goes.

Reached only from `admin accounts delete`. Registration is closed, so an operator makes every
account by hand, and this is how one is taken away again (a test account, or somebody who has
left a shared server).

The order is what makes it safe to run against a live server:

1. refuse while the account has open jobs, since one could write a file after its rows are gone;
2. take an `account-delete` snapshot (`services/snapshots.py`), and refuse if it cannot be taken;
3. delete the rows in one transaction (`repository/accounts.delete`);
4. remove the files only that account named, through `services/media.remove`, and the directories
   kept per owner (pending photos, a waiting import, drawn meaning maps).

A file another account also names is left alone. The media is not in the snapshot: a deleted
account's pictures and recordings are gone for good once this has run.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from acervo import activity
from acervo.repository import accounts, jobs
from acervo.services import media as media_files
from acervo.services import bundle_import, meaning, snapshots
from acervo.settings import Settings


class Refused(RuntimeError):
    """The account was not deleted. The message says why, in the operator's words."""


@dataclass
class Outcome:
    email: str
    owner: str
    rows: dict[str, int]
    files: int = 0
    bytes: int = 0
    shared: int = 0
    snapshot: Path | None = None
    dry_run: bool = False
    missing: int = field(default=0)
    """Files a row named that were already gone: nothing to remove, and not an error."""


def _size(path: Path) -> int:
    try:
        return path.stat().st_size if path.is_file() else 0
    except OSError:
        return 0


def _photo_files(media: Path, owner: str) -> list[str]:
    """Every file under the owner's photo directory, pending ones included, relative to the media
    root so each goes through `media.remove` like any other."""
    root = media / "photos" / owner
    if not root.is_dir():
        return []
    return sorted(str(path.relative_to(media)) for path in root.rglob("*") if path.is_file())


def _prune_empty(media: Path, references: list[str]) -> None:
    """Remove the directories the files leave empty, up to (never including) the media root.

    Deepest first, so a directory emptied by removing its last subdirectory goes too. `rmdir` only:
    a directory that still holds anything stays, whoever's it is.
    """
    root = media.resolve()
    candidates: set[Path] = set()
    for reference in references:
        directory = (media / reference).resolve().parent
        while directory != root and root in directory.parents:
            candidates.add(directory)
            directory = directory.parent
    for directory in sorted(candidates, key=lambda path: len(path.parts), reverse=True):
        try:
            directory.rmdir()
        except OSError:
            pass


def _refuse(sentence: str, **pairs: object) -> Refused:
    activity.note("account delete refused", failed=True, error=sentence, **pairs)
    return Refused(sentence)


def delete_account(settings: Settings, email: str, *, dry_run: bool = False) -> Outcome:
    account = accounts.by_email(email)
    if account is None:
        raise _refuse(f"There is no account for {email}.")
    owner = account["id"]
    media = Path(settings.media_path)

    open_jobs = jobs.open_jobs(owner)
    if open_jobs:
        raise _refuse(
            f"{email} has {len(open_jobs)} open job(s). Cancel them first "
            "(admin jobs cancel --all, or one by id), then delete the account.", owner=owner)

    if dry_run:
        held = accounts.holdings(owner)
        files = sorted(set(held.files) | set(_photo_files(media, owner)))
        present = [reference for reference in files if (media / reference).is_file()]
        return Outcome(email=email, owner=owner, rows=held.rows, files=len(present),
                       bytes=sum(_size(media / reference) for reference in present),
                       shared=len(held.shared), missing=len(files) - len(present), dry_run=True)

    try:
        snapshot = snapshots.take(settings, snapshots.ACCOUNT_DELETE)
    except snapshots.SnapshotFailed as failure:
        raise _refuse(f"No snapshot could be taken, so nothing was deleted. {failure}",
                      owner=owner) from failure
    assert snapshot is not None

    try:
        held = accounts.delete(owner)
    except Exception as failure:  # noqa: BLE001 - the transaction rolled back; say so in its words
        raise _refuse(f"The account was not deleted: {failure}", owner=owner) from failure

    outcome = Outcome(email=email, owner=owner, rows=held.rows, shared=len(held.shared),
                      snapshot=snapshot.path)
    references = sorted(set(held.files) | set(_photo_files(media, owner)))
    for reference in references:
        size = _size(media / reference)
        if media_files.remove(media, reference, "account"):
            outcome.files += 1
            outcome.bytes += size
        else:
            outcome.missing += 1
    # Kept per owner beside the media, none of them a record's file: an upload waiting to be
    # imported (`services/bundle_import`) and the drawn meaning maps (`services/meaning`).
    for directory in (bundle_import.owner_directory(settings, owner), meaning.owner_maps(settings, owner)):
        if directory.is_dir():
            shutil.rmtree(directory, ignore_errors=True)
    _prune_empty(media, references)
    activity.note("account deleted", owner=owner, rows=sum(held.rows.values()), files=outcome.files,
                  bytes=outcome.bytes, shared=outcome.shared, snapshot=snapshot.name)
    return outcome
