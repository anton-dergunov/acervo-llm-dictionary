"""`admin accounts delete`: every row, the files only that account named, and a snapshot first."""

from __future__ import annotations

import logging
import secrets
from pathlib import Path

import pytest

from acervo import admin
from acervo.db import tables
from acervo.domain.ids import new_record_id
from acervo.pronunciation.ids import pronunciation_id
from acervo.repository import accounts, graph, jobs
from acervo.services import accounts as account_service
from acervo.services import snapshots
from graph_records import (
    DEVICE, attestation, example, image_prompt, lexeme, loop, sense, stamp, story, vocabulary,
)

SHARED = "images/shared/same-picture.webp"


def _file(media: Path, reference: str, size: int = 10) -> None:
    path = media / reference
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


def _graph(server, owner: str) -> list[str]:
    """One of everything that names a file, stored for `owner`, and the files on disk. The files'
    references, shared one included."""
    vocabulary_id = new_record_id()
    word = lexeme(vocabularyId=vocabulary_id)
    meaning = sense(word["id"])
    track = loop(vocabularyId=vocabulary_id, audioRef=f"loops/es/{new_record_id()}.mp3")
    tale = story(vocabularyId=vocabulary_id)
    photo = f"photos/{owner}/{secrets.token_hex(8)}.jpg"
    picture = f"images/{word['id']}/{new_record_id()}.webp"
    clip_picture = f"images/{word['id']}/{new_record_id()}-clip.webp"
    recording = f"audio/{word['id']}/{new_record_id()}.ogg"
    bed_track = f"music/{new_record_id()}.mp3"
    part_picture = f"stories/{tale['id']}/{new_record_id()}.webp"
    passage = f"stories/{tale['id']}/{new_record_id()}-00.ogg"
    changes = {
        "vocabularies": [vocabulary(id=vocabulary_id)],
        "lexemes": [word],
        "senses": [meaning],
        "attestations": [attestation(word["id"], photoRef=photo)],
        "examples": [example(meaning["id"], imageRef=clip_picture)],
        "imagePrompts": [
            image_prompt(word["id"], imageRef=picture, imageModelId="imagen"),
            image_prompt(word["id"], imageRef=SHARED, imageModelId="imagen"),
        ],
        "pronunciations": [{
            "id": pronunciation_id("lexeme", word["id"]), "lexemeId": word["id"], "targetKind": "lexeme",
            "targetId": word["id"], "text": "picar", "lang": "es", "audioRef": recording,
            "audioMime": "audio/ogg", "providerId": "google-tts", "modelId": "wavenet", "voice": None,
            "emotion": None, **stamp(),
        }],
        "loops": [track],
        "beds": [{
            "id": new_record_id(), "styleId": "sunlit-acoustic", "seed": 1, "engineVersion": "1.4.0",
            "bedFingerprint": "90c6ad267d159b0e", "sourceLoopId": track["id"], "audioRef": bed_track,
            "audioMime": "audio/mpeg", "durationSeconds": 60.0, **stamp(),
        }],
        "stories": [tale],
        "storyParts": [{
            "id": new_record_id(), "storyId": tale["id"], "position": 0, "heading": None,
            "headingTranslation": None, "text": "Hola.", "translation": "Hi.", "imagePrompt": None,
            "imageRef": part_picture, "imageModelId": "imagen", "attempts": 0, "failureReason": None,
            "audioProviderId": "google-tts", "audioModelId": "wavenet", "audioVoice": "es-A",
            "audioSegments": [{"text": "Hola.", "direction": "", "audioRef": passage,
                               "audioMime": "audio/ogg", "durationSeconds": 1.0}],
            **stamp(),
        }],
    }
    graph.merge_graph(owner, DEVICE, changes, enqueue=None,
                      place_photo=lambda _owner, _reference: (lambda: None))
    references = [photo, picture, clip_picture, recording, track["audioRef"], bed_track,
                  part_picture, passage, SHARED]
    for reference in references:
        _file(server.media, reference)
    return references


def _rows(owner: str) -> dict[str, int]:
    from sqlalchemy import func, select

    from acervo.repository.session import reading

    with reading() as connection:
        found = {}
        for table in tables.metadata.sorted_tables:
            if "owner" in table.c:
                found[table.name] = connection.execute(
                    select(func.count()).select_from(table).where(table.c.owner == owner)
                ).scalar_one()
        return {name: count for name, count in found.items() if count}


def test_every_column_that_names_a_file_is_one_the_deletion_reads():
    """A new media column left out of the list would be a file that outlives its account."""
    named = {
        (table.name, column.name)
        for table in tables.metadata.sorted_tables
        for column in table.c
        if column.name.endswith("_ref") and column.name not in ("clip_ref", "video_ref")
    }
    assert named == set(accounts.MEDIA_COLUMNS)
    assert "audio_segments" in tables.metadata.tables[accounts.SEGMENTS[0]].c


def test_deleting_an_account_removes_its_rows_and_only_its_files(server, other, caplog):
    mine = _graph(server, server.owner)
    theirs = _graph(server, other.owner)
    pending = server.media / "photos" / other.owner / "pending" / "waiting.jpg"
    _file(server.media, str(pending.relative_to(server.media)))
    before = server.pull().json()["data"]
    assert _rows(other.owner)

    with caplog.at_level(logging.INFO, logger="acervo.activity"):
        outcome = account_service.delete_account(server.settings, "second@account.example.com")

    assert _rows(other.owner) == {}, "every owner-scoped table, sync_state included"
    assert accounts.by_email("second@account.example.com") is None
    assert all(not (server.media / reference).exists() for reference in theirs if reference != SHARED)
    assert not pending.exists(), "a photo still waiting to be added goes with the account"
    assert (server.media / SHARED).exists(), "a file the other account names too stays"
    assert all((server.media / reference).exists() for reference in mine)
    assert not (server.media / "photos" / other.owner).exists(), "the directories it leaves empty go"
    # Less the shared one, plus the pending photo.
    assert outcome.files == len(theirs) - 1 + 1 and outcome.shared == 1
    assert outcome.snapshot is not None and outcome.snapshot.is_file()

    # The remaining account sees exactly what it saw.
    assert server.pull().json()["data"]["changes"] == before["changes"]
    # The deleted account's token is refused from now on.
    assert other.pull().status_code == 401

    lines = [record.getMessage() for record in caplog.records]
    assert any(line.startswith("account deleted") and f"owner={other.owner}" in line for line in lines)
    assert sum(line.startswith("media removed") and "reason=account" in line for line in lines) == outcome.files
    assert not any("second@account.example.com" in line for line in lines), "the owner id, not the email"


def test_the_snapshot_is_taken_before_anything_is_deleted(server, other, monkeypatch):
    _graph(server, other.owner)
    seen = {}
    real = accounts.delete

    def watching(owner):
        found = snapshots.listed(server.settings)
        seen["snapshots"] = [one.reason for one in found]
        seen["held"] = dict(snapshots.copies.mark_of(found[-1].path))
        return real(owner)

    monkeypatch.setattr(accounts, "delete", watching)
    account_service.delete_account(server.settings, "second@account.example.com")

    assert seen["snapshots"] == [snapshots.ACCOUNT_DELETE]
    assert other.owner in seen["held"], "the snapshot still holds the account"


def test_a_dry_run_says_what_would_go_and_changes_nothing(server, other):
    _graph(server, server.owner)
    theirs = _graph(server, other.owner)
    rows = _rows(other.owner)

    outcome = account_service.delete_account(server.settings, "second@account.example.com", dry_run=True)

    assert outcome.rows == rows
    assert outcome.files == len(theirs) - 1 and outcome.shared == 1
    assert outcome.bytes == 10 * outcome.files
    assert _rows(other.owner) == rows
    assert all((server.media / reference).exists() for reference in theirs)
    assert snapshots.listed(server.settings) == [], "a dry run takes no snapshot"


def test_an_account_with_open_work_is_not_deleted(server, other):
    _graph(server, other.owner)
    jobs.enqueue(other.owner, "enrich", trigger="save", subject_kind="lexeme", subject_id=new_record_id())

    with pytest.raises(account_service.Refused, match="open job"):
        account_service.delete_account(server.settings, "second@account.example.com")

    assert _rows(other.owner)
    assert snapshots.listed(server.settings) == []


def test_no_snapshot_means_nothing_is_deleted(server, other, monkeypatch):
    _graph(server, other.owner)
    blocked = server.settings.snapshots_path
    blocked.parent.mkdir(parents=True, exist_ok=True)
    blocked.write_text("a file where the directory should be")

    with pytest.raises(account_service.Refused, match="No snapshot could be taken"):
        account_service.delete_account(server.settings, "second@account.example.com")

    assert _rows(other.owner)


def test_an_unknown_address_is_refused(server):
    with pytest.raises(account_service.Refused, match="There is no account for nobody@"):
        account_service.delete_account(server.settings, "nobody@account.example.com")


def test_the_command_asks_for_the_address_again(server, other, monkeypatch, capsys):
    _graph(server, other.owner)
    monkeypatch.setattr(admin, "read_settings", lambda: server.settings)
    monkeypatch.setattr("sys.stdin", _Lines("someone-else@account.example.com\n"))

    assert admin.main(["accounts", "delete", "--email", "second@account.example.com"]) == 2
    assert "did not match" in capsys.readouterr().err
    assert _rows(other.owner)

    monkeypatch.setattr("sys.stdin", _Lines("second@account.example.com\n"))
    assert admin.main(["accounts", "delete", "--email", "second@account.example.com"]) == 0
    printed = capsys.readouterr().out
    assert "Deleted second@account.example.com" in printed and "acervo-" in printed
    assert _rows(other.owner) == {}


def test_the_command_dry_run_asks_nothing(server, other, monkeypatch, capsys):
    _graph(server, other.owner)
    monkeypatch.setattr(admin, "read_settings", lambda: server.settings)
    monkeypatch.setattr("sys.stdin", _Lines(""))

    assert admin.main(["accounts", "delete", "--email", "second@account.example.com", "--dry-run"]) == 0
    printed = capsys.readouterr().out
    assert "Would delete second@account.example.com" in printed and "Nothing was deleted." in printed


class _Lines:
    """A pipe, as `docker exec -i` gives: not a terminal."""

    def __init__(self, text: str) -> None:
        self.lines = text.splitlines(keepends=True)

    def isatty(self) -> bool:
        return False

    def readline(self) -> str:
        return self.lines.pop(0) if self.lines else ""


def test_foreign_keys_are_enforced_again_after_a_deletion(server, other):
    """The deletion switches them off on its own connection; no connection the pool hands out
    afterwards may still have them off."""
    import sqlalchemy

    from acervo.repository.session import transaction

    _graph(server, other.owner)
    accounts.delete(other.owner)

    for _ in range(5):
        with pytest.raises(sqlalchemy.exc.IntegrityError):
            with transaction() as connection:
                connection.exec_driver_sql(
                    "INSERT INTO senses (id, owner, lexeme, definition, definition_lang, glosses, domain,"
                    " emoji, sense_order, deleted, created_at, edited_at, edited_by, revision)"
                    " VALUES ('danglingsense01', ?, 'nolexemehere001', '', 'es', '[]', '', '', 0, 0,"
                    " '2026-01-01T00:00:00.000Z', '2026-01-01T00:00:00.000Z', 'x', 1)",
                    (server.owner,))


def test_a_reference_from_another_account_rolls_the_deletion_back(server, other):
    """Related records share an owner; a row that broke that would be left pointing at nothing."""
    from acervo.repository.session import engine

    _graph(server, other.owner)
    _graph(server, server.owner)
    with engine().begin() as connection:
        theirs = connection.exec_driver_sql(
            "SELECT id FROM lexemes WHERE owner = ? LIMIT 1", (other.owner,)).scalar_one()
        connection.exec_driver_sql("UPDATE senses SET lexeme = ? WHERE owner = ?", (theirs, server.owner))
    rows = _rows(other.owner)

    with pytest.raises(RuntimeError, match="would point at what this one held"):
        accounts.delete(other.owner)

    assert _rows(other.owner) == rows
