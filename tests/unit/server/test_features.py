"""What `/health` says this server has, which is what the interface shows (`services/features.py`)."""

from __future__ import annotations

import pytest

from acervo.services import features as module

HEALTH = "/api/acervo/v1/health"


def told(server) -> dict[str, bool]:
    return server.client.get(HEALTH).json()["data"]["features"]


@pytest.fixture()
def bare(server, monkeypatch, tmp_path):
    """A machine with none of the optional libraries, no git and no place for dictionaries."""
    monkeypatch.setattr(server.settings, "dictionaries_path", tmp_path / "none")
    monkeypatch.setattr(module, "find_spec", lambda name: None)
    monkeypatch.setattr(module.shutil, "which", lambda name: None)


def test_a_server_with_nothing_beside_it_says_so(server, bare):
    assert told(server) == {"clips": False, "loops": False, "anki": False, "map": False,
                            "photo": False, "dictionaries": False, "backup": False}


@pytest.mark.parametrize(("feature", "settings"), [
    ("clips", {"speech_url": "http://corpus.test/api/v1"}),
    ("loops", {"lexibeat_url": "http://loops.test/api/v1"}),
    ("anki", {"anki_sync_endpoint": "http://anki.test/", "anki_sync_username": "learner",
              "anki_sync_password": "a-password"}),
])
def test_an_address_turns_on_its_own_feature_and_no_other(server, bare, monkeypatch, feature, settings):
    for name, value in settings.items():
        monkeypatch.setattr(server.settings, name, value)
    assert [name for name, there in told(server).items() if there] == [feature]


@pytest.mark.parametrize(("feature", "library"), [
    ("map", "sentence_transformers"), ("photo", "wtpsplit_lite"),
])
def test_an_installed_library_turns_on_its_own_feature(server, bare, monkeypatch, feature, library):
    monkeypatch.setattr(module, "find_spec", lambda name: object() if name == library else None)
    assert [name for name, there in told(server).items() if there] == [feature]


def test_the_backup_needs_git(server, bare, monkeypatch):
    monkeypatch.setattr(module.shutil, "which", lambda name: "/usr/bin/git" if name == "git" else None)
    assert [name for name, there in told(server).items() if there] == ["backup"]


def test_an_empty_dictionaries_folder_is_a_place_for_them(server, bare, monkeypatch, tmp_path):
    monkeypatch.setattr(server.settings, "dictionaries_path", tmp_path)
    assert [name for name, there in told(server).items() if there] == ["dictionaries"]


def test_asking_loads_none_of_the_heavy_libraries():
    """`/health` is asked once a minute and by every device at startup; importing torch to answer it
    would cost half a gigabyte."""
    import subprocess
    import sys

    code = ("import sys; from acervo.services.features import features; "
            "from acervo.settings import Settings; features(Settings()); "
            "print([name for name in ('torch', 'sentence_transformers', 'wtpsplit_lite') if name in sys.modules])")
    ran = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert ran.stdout.strip() == "[]"
