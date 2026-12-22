"""The database's own snapshots: what is copied, when one is skipped, and how many are kept."""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from acervo import admin
from acervo.repository import accounts
from acervo.services import snapshots
from acervo.services.snapshots import Snapshot
from acervo.work import snapshots as snapshot_jobs
from graph_records import lexeme, sense, vocabulary

MOMENT = datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)


def _word(server, headword: str = "picar") -> None:
    if not server.pull().json()["data"]["changes"].get("vocabularies"):
        assert server.push({"vocabularies": [vocabulary()]}).status_code == 200
    word = lexeme(headword=headword, lemma=headword)
    assert server.push({"lexemes": [word], "senses": [sense(word["id"])]}).status_code == 200


def _lexemes(copy: Path) -> int:
    connection = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
    try:
        return connection.execute("SELECT count(*) FROM lexemes").fetchone()[0]
    finally:
        connection.close()


def test_a_snapshot_is_a_database_that_opens_and_holds_the_words(server):
    _word(server)

    taken = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)

    assert taken.name == "acervo-20261222T090000Z-manual.db"
    assert _lexemes(taken.path) == 1
    assert not list(server.settings.snapshots_path.glob("*.part")), "written beside and moved into place"
    again = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)
    assert again.name == "acervo-20261222T090000Z-2-manual.db", "the same second does not overwrite"
    assert [one.name for one in snapshots.listed(server.settings)] == [taken.name, again.name]


def test_an_unchanged_vocabulary_skips_the_daily_and_start_snapshots_but_not_the_asked_for_ones(server):
    _word(server)
    first = snapshots.take(server.settings, snapshots.DAILY, now=MOMENT, only_if_changed=True)
    assert first is not None

    assert snapshots.take(server.settings, snapshots.DAILY, only_if_changed=True) is None
    assert snapshots.take(server.settings, snapshots.START, only_if_changed=True) is not None, \
        "each kind is compared with its own newest, so a start after a daily is still taken"
    assert snapshots.take(server.settings, snapshots.START, only_if_changed=True) is None
    assert snapshots.take(server.settings, snapshots.MANUAL) is not None
    assert snapshots.take(server.settings, snapshots.ACCOUNT_DELETE) is not None


@pytest.mark.parametrize("change", ["word", "new account", "deleted account"])
def test_a_word_or_an_account_coming_or_going_counts_as_a_change(server, other, change):
    _word(server)
    snapshots.take(server.settings, snapshots.DAILY, now=MOMENT)
    assert snapshots.unchanged_since(server.settings, snapshots.DAILY) is not None

    if change == "word":
        _word(server, "cortar")
    elif change == "new account":
        accounts.create("third@account.example.com", "a long password")
    else:
        accounts.delete(other.owner)

    assert snapshots.unchanged_since(server.settings, snapshots.DAILY) is None


def test_a_snapshot_that_cannot_be_read_never_stops_a_new_one(server):
    taken = snapshots.take(server.settings, snapshots.DAILY, now=MOMENT)
    taken.path.write_bytes(b"not a database")

    assert snapshots.take(server.settings, snapshots.DAILY, only_if_changed=True) is not None


def _series(reason: str, start: datetime, days: int, root: Path = Path("/s")) -> list[Snapshot]:
    return [Snapshot(root / f"{reason}-{day}", start + timedelta(days=day), reason) for day in range(days)]


def test_retention_keeps_two_weeks_a_year_of_months_five_starts_and_every_asked_for_copy():
    dailies = _series(snapshots.DAILY, datetime(2025, 1, 1, tzinfo=timezone.utc), 500)
    starts = _series(snapshots.START, datetime(2026, 1, 1, tzinfo=timezone.utc), 8)
    asked = _series(snapshots.MANUAL, datetime(2024, 1, 1, tzinfo=timezone.utc), 3) + \
        _series(snapshots.ACCOUNT_DELETE, datetime(2024, 1, 1, tzinfo=timezone.utc), 2)

    keep = snapshots.kept(sorted(dailies + starts + asked, key=lambda one: one.taken))

    recent = {one.path for one in dailies[-snapshots.KEEP_DAILY:]}
    monthly = {one.path for one in dailies if one.taken.day == 1} - recent
    assert recent <= keep
    kept_months = sorted(one.taken.strftime("%Y-%m") for one in dailies if one.path in keep - recent)
    assert len(kept_months) == snapshots.KEEP_MONTHLY and len(set(kept_months)) == snapshots.KEEP_MONTHLY
    assert keep - recent - {one.path for one in starts + asked} <= monthly
    assert {one.path for one in starts} & keep == {one.path for one in starts[-snapshots.KEEP_START:]}
    assert {one.path for one in asked} <= keep


def test_pruning_removes_the_files_and_says_which(server, caplog):
    for day in range(snapshots.KEEP_START + 2):
        snapshots.take(server.settings, snapshots.START, now=MOMENT + timedelta(days=day))

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="acervo.activity"):
        snapshots.take(server.settings, snapshots.START, now=MOMENT + timedelta(days=30))

    assert len(snapshots.listed(server.settings)) == snapshots.KEEP_START
    removed = [record.getMessage() for record in caplog.records if record.getMessage().startswith("snapshot removed")]
    (line,) = removed
    assert "reason=pruned" in line and "acervo-20261224T090000Z-start.db" in line, "the oldest went"


class Clock:
    def __init__(self, moment: datetime) -> None:
        self.now = moment.timestamp()

    def __call__(self) -> float:
        return self.now

    def advance(self, **delta) -> None:
        self.now += timedelta(**delta).total_seconds()


def test_the_tick_takes_one_a_day_and_says_so_when_nothing_changed(server, monkeypatch, caplog):
    monkeypatch.setattr(server.settings, "timezone", "Europe/London")
    _word(server)
    clock = Clock(MOMENT)
    tick = snapshot_jobs.timer(server.settings, clock)

    tick()
    assert [one.reason for one in snapshots.listed(server.settings)] == [snapshots.DAILY]
    clock.advance(hours=2)
    tick()
    assert len(snapshots.listed(server.settings)) == 1, "one a day"

    clock.advance(days=1)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="acervo.activity"):
        tick()
        clock.advance(hours=2)
        tick()
    assert len(snapshots.listed(server.settings)) == 1, "nothing changed"
    unchanged = [record.getMessage() for record in caplog.records
                 if record.getMessage().startswith("snapshot unchanged")]
    assert len(unchanged) == 1, "one line that day, not one an hour"

    clock.advance(days=1)
    _word(server, "cortar")
    tick()
    assert len(snapshots.listed(server.settings)) == 2


def test_a_restart_later_the_same_day_takes_no_second_daily(server):
    _word(server)
    clock = Clock(datetime.now(timezone.utc))
    snapshot_jobs.timer(server.settings, clock)()
    _word(server, "cortar")

    snapshot_jobs.timer(server.settings, clock)()

    assert len(snapshots.listed(server.settings)) == 1


def test_the_served_application_takes_a_start_snapshot(server):
    _word(server)

    with server.client:
        pass

    assert snapshots.START in {one.reason for one in snapshots.listed(server.settings)}


def test_the_commands_list_and_take(server, monkeypatch, capsys):
    monkeypatch.setattr(admin, "read_settings", lambda: server.settings)

    assert admin.main(["snapshots", "list"]) == 0
    assert "No snapshots" in capsys.readouterr().out
    assert admin.main(["snapshots", "take"]) == 0
    assert "-manual.db" in capsys.readouterr().out
    assert admin.main(["snapshots", "list"]) == 0
    assert "1 snapshot(s)" in capsys.readouterr().out


# ── restoring ──────────────────────────────────────────────────────────────

NOBODY = ("127.0.0.1", 9)  # the discard port: nothing listens there


def _headwords(server) -> set[str]:
    return {one["headword"] for one in server.pull().json()["data"]["changes"]["lexemes"]
            if not one["deleted"]}


def test_a_restore_brings_the_snapshot_back_under_a_new_dataset_identity(server, other):
    _word(server, "picar")
    taken = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)
    _word(server, "cortar")
    before = {server.pull().json()["data"]["datasetId"], other.pull().json()["data"]["datasetId"]}

    restored = snapshots.restore(server.settings, taken.name, now=MOMENT + timedelta(hours=1),
                                 server_address=NOBODY)

    assert _headwords(server) == {"picar"}, "the word written after the snapshot is gone"
    after = {server.pull().json()["data"]["datasetId"], other.pull().json()["data"]["datasetId"]}
    assert restored.accounts == 2
    assert not before & after, "every account's devices stop rather than claim to be in sync"
    assert restored.replaced.reason == snapshots.BEFORE_RESTORE
    assert _lexemes(restored.replaced.path) == 2, "the replaced database, with both words, is kept"
    assert restored.replaced.path in snapshots.kept(snapshots.listed(server.settings))
    assert not list(server.settings.snapshots_path.parent.glob("acervo.db.part"))


def test_a_restore_removes_the_replaced_databases_write_ahead_files(server):
    _word(server)
    taken = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)
    live = Path(server.settings.database_path)
    wal = live.with_name(live.name + "-wal")
    _word(server, "cortar")
    assert wal.exists(), "the server writes through a write-ahead log"

    snapshots.restore(server.settings, taken.name, server_address=NOBODY)

    assert not wal.exists(), "the log belonged to the replaced database, and replaying it would undo the restore"
    assert _headwords(server) == {"picar"}


def test_restoring_the_before_restore_copy_undoes_a_restore(server):
    _word(server, "picar")
    taken = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)
    _word(server, "cortar")
    first = snapshots.restore(server.settings, taken.name, server_address=NOBODY)

    snapshots.restore(server.settings, first.replaced.name, server_address=NOBODY)

    assert _headwords(server) == {"picar", "cortar"}


def _unchanged(server, refusal: str) -> None:
    assert _headwords(server) == {"picar"}, refusal
    assert not [one for one in snapshots.listed(server.settings)
                if one.reason == snapshots.BEFORE_RESTORE], "nothing was copied either"


def test_a_restore_refuses_a_name_that_is_not_a_snapshot(server):
    _word(server)
    taken = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)

    for name in ("acervo-20261222T090000Z-manul.db", "../acervo.db"):
        with pytest.raises(snapshots.RestoreRefused) as refused:
            snapshots.restore(server.settings, name, server_address=NOBODY)
        assert taken.name in str(refused.value), "the nearest names are offered"
    _unchanged(server, "an unknown name")


def test_a_restore_refuses_a_snapshot_from_another_schema(server):
    _word(server)
    taken = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)
    connection = sqlite3.connect(taken.path)
    connection.execute("UPDATE alembic_version SET version_num = 'older'")
    connection.commit()
    connection.close()

    with pytest.raises(snapshots.RestoreRefused, match="schema revision older"):
        snapshots.restore(server.settings, taken.name, server_address=NOBODY)
    _unchanged(server, "another schema")


def test_a_restore_refuses_while_the_server_answers(server, monkeypatch):
    _word(server)
    taken = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)
    monkeypatch.setattr(snapshots, "_server_answers", lambda address: True)

    with pytest.raises(snapshots.RestoreRefused, match="--restore-snapshot"):
        snapshots.restore(server.settings, taken.name)
    _unchanged(server, "a running server")


def test_the_restore_command_says_what_it_replaced_and_how_to_undo_it(server, monkeypatch, capsys):
    monkeypatch.setattr(admin, "read_settings", lambda: server.settings)
    monkeypatch.setattr(snapshots, "_server_answers", lambda address: False)
    _word(server)
    taken = snapshots.take(server.settings, snapshots.MANUAL, now=MOMENT)

    assert admin.main(["snapshots", "restore", taken.name]) == 0
    out = capsys.readouterr().out
    assert f"Restored {taken.name}." in out
    assert "-before-restore.db" in out and "to undo this, restore" in out

    assert admin.main(["snapshots", "restore", "acervo-nothing.db"]) == 2
    assert "There is no snapshot called acervo-nothing.db" in capsys.readouterr().err
