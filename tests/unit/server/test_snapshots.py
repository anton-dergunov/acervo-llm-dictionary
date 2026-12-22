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
