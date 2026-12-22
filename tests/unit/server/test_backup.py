"""The git backup: what the tree holds, when a commit is made, and what a failure leaves behind.

Against a bare repository on disk (`file://`), so no network: the HTTPS-only rule is the route's, and
`store` writes a remote as given.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path

import pytest

from acervo import activity, admin
from acervo.errors import ApiError
from acervo.services import backup
from graph_records import example, image_prompt, lexeme, loop, sense, study_state, vocabulary

TOKEN = "github_pat_0123456789abcdefWXYZ"


def git(where: Path, *arguments: str) -> str:
    return subprocess.run(["git", *arguments], cwd=where, capture_output=True, text=True,
                          check=True).stdout


@pytest.fixture
def remote(tmp_path) -> Path:
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch=main", str(bare)], check=True)
    return bare


@pytest.fixture
def backed(server, remote):
    backup.store(server.settings, server.owner, remote.as_uri(), TOKEN)
    return server


def _clone(remote: Path, into: Path) -> Path:
    subprocess.run(["git", "clone", "--quiet", remote.as_uri(), str(into)], check=True)
    return into


def _commits(remote: Path) -> list[str]:
    return git(remote, "log", "--format=%s", "main").splitlines()


def _stored(server, collection: str, identifier: str) -> dict:
    return next(one for one in server.pull().json()["data"]["changes"][collection]
                if one["id"] == identifier)


def _word(server, headword: str, *, picture: str | None = None) -> dict:
    if not server.pull().json()["data"]["changes"].get("vocabularies"):
        assert server.push({"vocabularies": [vocabulary()]}).status_code == 200
    word = lexeme(headword=headword, lemma=headword)
    meaning = sense(word["id"])
    changes = {"lexemes": [word], "senses": [meaning], "examples": [example(meaning["id"])],
               "studyStates": [study_state(word["id"])]}
    if picture:
        (server.media / "images").mkdir(exist_ok=True)
        (server.media / "images" / picture).write_bytes(f"picture {picture}".encode())
        changes["imagePrompts"] = [image_prompt(word["id"], senseId=meaning["id"],
                                                imageRef=f"images/{picture}", imageModelId="imagen")]
    answer = server.push(changes)
    assert answer.status_code == 200, answer.text
    return word


def test_a_word_is_one_file_with_everything_that_hangs_off_it_and_its_picture(backed, remote, tmp_path):
    word = _word(backed, "picar", picture="a1b2.webp")

    outcome = backup.run(backed.settings, backed.owner)

    assert outcome.outcome == "committed" and outcome.words == 1 and outcome.pictures == 1
    tree = _clone(remote, tmp_path / "clone")
    document = json.loads((tree / "es" / f"picar.{word['id']}.json").read_text(encoding="utf-8"))
    assert document["lexeme"]["headword"] == "picar"
    assert {key for key in document if key != "lexeme"} == {"senses", "examples", "imagePrompts",
                                                           "studyStates"}
    assert (tree / "pictures" / "a1b2.webp").read_bytes() == b"picture a1b2.webp"
    assert json.loads((tree / "acervo-backup.json").read_text())["format"] == backup.FORMAT
    assert len(json.loads((tree / "vocabularies.json").read_text())) == 1
    assert (tree / "README.md").is_file()
    assert _commits(remote) == ["Backup: word: 1 added; picture: 1 added; other files: 6 added"]


def test_nothing_changed_makes_no_commit(backed, remote):
    _word(backed, "picar")
    backup.run(backed.settings, backed.owner)

    again = backup.run(backed.settings, backed.owner)

    assert again.outcome == "unchanged"
    assert len(_commits(remote)) == 1
    assert backup.last_run(backed.settings, backed.owner)["outcome"] == "unchanged"


def test_a_deleted_word_leaves_the_tree_and_takes_its_picture_with_it(backed, remote, tmp_path):
    word = _word(backed, "picar", picture="a1b2.webp")
    _word(backed, "cortar")
    backup.run(backed.settings, backed.owner)
    held = _stored(backed, "lexemes", word["id"])

    backed.push({"lexemes": [{**held, "deleted": True}]})
    for prompt in backed.pull().json()["data"]["changes"]["imagePrompts"]:
        backed.push({"imagePrompts": [{**prompt, "deleted": True}]})
    outcome = backup.run(backed.settings, backed.owner)

    assert outcome.outcome == "committed"
    tree = _clone(remote, tmp_path / "clone")
    assert not list(tree.glob("es/picar.*.json")), "a tombstone is not written; the history holds it"
    assert list(tree.glob("es/cortar.*.json"))
    assert not (tree / "pictures").exists()
    assert "removed" in _commits(remote)[0]


def test_a_loop_is_a_file_of_its_own(backed, remote, tmp_path):
    _word(backed, "picar")
    made = loop()
    assert backed.push({"loops": [made]}).status_code == 200

    backup.run(backed.settings, backed.owner)

    tree = _clone(remote, tmp_path / "clone")
    assert json.loads((tree / "loops" / f"{made['id']}.json").read_text())["loop"]["id"] == made["id"]


def test_a_lost_working_copy_carries_on_from_the_remotes_history(backed, remote):
    _word(backed, "picar")
    backup.run(backed.settings, backed.owner)
    shutil.rmtree(backup.working_copy(backed.settings, backed.owner))

    assert backup.run(backed.settings, backed.owner).outcome == "unchanged"
    _word(backed, "cortar")
    assert backup.run(backed.settings, backed.owner).outcome == "committed"

    assert len(_commits(remote)) == 2, "a fast-forward on the first commit, never a second root"


def test_a_commit_whose_push_failed_is_made_again_once_the_remote_answers(backed, remote, tmp_path):
    _word(backed, "picar")
    gone = tmp_path / "away.git"
    remote.rename(gone)
    with pytest.raises(ApiError):
        backup.run(backed.settings, backed.owner)
    gone.rename(remote)

    assert backup.run(backed.settings, backed.owner).outcome == "committed"
    assert len(_commits(remote)) == 1


def test_no_repository_means_nothing_to_do(server):
    assert backup.run(server.settings, server.owner) is None


def _steps(server, kind: str) -> dict[str, dict]:
    from acervo.repository import jobs

    job = next(one for one in jobs.recent(server.owner) if one["kind"] == kind)
    return {step["name"]: step for step in job["steps"]}


def test_back_up_now_without_a_repository_is_skipped(server):
    from acervo.repository import jobs
    from acervo.work.runner import Runner

    jobs.enqueue(server.owner, "backup", trigger="manual", subject_kind="backup", subject_id="backup")
    Runner(server.settings).run_until_idle()

    assert _steps(server, "backup")["backup"]["state"] == "skipped"


def test_back_up_now_backs_up_and_a_failure_carries_its_sentence(backed, remote, tmp_path):
    from acervo.repository import jobs
    from acervo.work.runner import Runner

    _word(backed, "picar")
    jobs.enqueue(backed.owner, "backup", trigger="manual", subject_kind="backup", subject_id="backup")
    Runner(backed.settings).run_until_idle()
    done = _steps(backed, "backup")["backup"]
    assert done["state"] == "done" and done["detail"]["outcome"] == "committed"
    assert len(_commits(remote)) == 1

    remote.rename(tmp_path / "away.git")
    _word(backed, "cortar")
    jobs.enqueue(backed.owner, "backup", trigger="manual", subject_kind="backup", subject_id="backup")
    Runner(backed.settings).run_until_idle()
    failed = _steps(backed, "backup")["backup"]
    assert failed["state"] == "failed" and failed["error"] == "backup_failed"
    assert failed["message"] == backup.last_run(backed.settings, backed.owner)["error"]


def test_the_nightly_run_backs_up_after_the_corpus_and_obeys_its_switch(backed, remote):
    from acervo.repository import jobs, schedule_settings
    from acervo.work import nightly
    from acervo.work.runner import Runner

    assert nightly.STEPS == ("corpus.update", "backup")
    _word(backed, "picar")
    schedule_settings.save(backed.owner, steps={"corpus.update": False, "backup": False})
    jobs.enqueue(backed.owner, "nightly", trigger="schedule", subject_kind="schedule",
                 subject_id="nightly")
    Runner(backed.settings).run_until_idle()
    assert _steps(backed, "nightly")["backup"]["state"] == "skipped"
    assert not git(remote, "branch", "--list", "main").strip(), "nothing was pushed"

    schedule_settings.save(backed.owner, steps={"corpus.update": False, "backup": True})
    jobs.enqueue(backed.owner, "nightly", trigger="schedule", subject_kind="schedule",
                 subject_id="nightly")
    Runner(backed.settings).run_until_idle()
    assert _steps(backed, "nightly")["backup"]["state"] == "done"
    assert len(_commits(remote)) == 1


# ── failures and the token ─────────────────────────────────────────────────


def test_an_unreachable_repository_fails_with_its_sentence_and_never_the_token(
        server, tmp_path, monkeypatch):
    logs = tmp_path / "logs" / "activity.log"
    from acervo import logfiles
    logfiles.open_rotating(activity.LOGGER, logs, 1_000_000, 1)
    try:
        backup.store(server.settings, server.owner, (tmp_path / "nowhere.git").as_uri(), TOKEN)
        _word(server, "picar")

        with pytest.raises(ApiError) as failed:
            backup.run(server.settings, server.owner)

        assert failed.value.code == "backup_failed"
        last = backup.last_run(server.settings, server.owner)
        assert last["outcome"] == "failed" and last["error"] == failed.value.message
        entries = activity.select(activity.entries({"act": logs}), failed=True)
        assert any(text.startswith("backup failed") for _, _, _, text in entries), entries
    finally:
        logger = logging.getLogger(activity.LOGGER)
        for handler in list(logger.handlers):
            if getattr(handler, "acervo_log_file", False):
                handler.close()
                logger.removeHandler(handler)
        logger.propagate = True
    assert TOKEN not in logs.read_text(encoding="utf-8")
    config = backup.working_copy(server.settings, server.owner) / ".git" / "config"
    assert TOKEN not in config.read_text(encoding="utf-8")


@pytest.mark.parametrize("stderr, expected", [
    ("remote: Invalid username or password.\nfatal: Authentication failed for 'https://github.com/a/b.git/'",
     "github.com refused the token"),
    ("remote: Repository not found.\nfatal: repository 'https://github.com/a/b.git/' not found",
     "There is no repository at https://github.com/a/b.git"),
    ("fatal: unable to access 'https://github.com/a/b.git/': Could not resolve host: github.com",
     "github.com could not be reached"),
    (" ! [rejected]        HEAD -> main (fetch first)\nerror: failed to push some refs",
     "The repository refused the push"),
])
def test_gits_complaints_become_sentences_the_owner_can_act_on(stderr, expected):
    said = backup._sentence(stderr + f"\n{TOKEN}", TOKEN, "https://github.com/a/b.git")
    assert said.startswith(expected)
    assert TOKEN not in said


def test_the_summary_counts_words_pictures_and_the_rest():
    said = backup._summary("A\tes/picar.abc.json\nM\tes/cortar.def.json\nM\tes/comer.ghi.json\n"
                           "A\tpictures/a.webp\nD\tstories/x.json\nM\tplays.json\n")
    assert said == ("Backup: words: 1 added, 2 changed; picture: 1 added; story: 1 removed; "
                    "other file: 1 changed")


# ── the route ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("remote_text", [
    "git@git.example.com:you/acervo.git", "http://github.com/you/acervo.git",
    "https://you:token@git.example.com/you/acervo.git", "https://github.com/", "",
])
def test_the_route_takes_only_an_https_address_without_credentials(server, remote_text):
    answer = server.put("/backup", {"remote": remote_text, "token": TOKEN})
    assert answer.status_code == 400, answer.text
    assert server.get("/backup").json()["data"]["remote"] is None


def test_the_route_checks_the_token_before_keeping_it_and_never_sends_it_back(server, monkeypatch):
    seen = []
    monkeypatch.setattr(backup, "check_access", lambda remote, token: seen.append((remote, token)))
    address = "https://github.com/you/acervo-backup.git"

    answer = server.put("/backup", {"remote": address, "token": TOKEN})

    assert answer.status_code == 200, answer.text
    assert seen == [(address, TOKEN)]
    body = answer.json()["data"]
    assert body["remote"] == address and body["token"] == "gith…WXYZ"
    assert TOKEN not in answer.text and TOKEN not in server.get("/backup").text
    # A new address without a token keeps the one already kept.
    assert server.put("/backup", {"remote": address.replace("acervo", "words")}).status_code == 200
    assert seen[-1][1] == TOKEN

    assert server.delete("/backup").json()["data"]["remote"] is None
    assert backup.configured(server.settings, server.owner) is None


def test_a_refused_token_is_the_owners_answer_and_nothing_is_kept(server, monkeypatch):
    def refuse(remote, token):
        raise backup.GitFailed("github.com refused the token. Check that it has not expired.")
    monkeypatch.setattr(backup, "check_access", refuse)

    answer = server.put("/backup", {"remote": "https://github.com/you/b.git", "token": TOKEN})

    assert answer.status_code == 422
    assert "refused the token" in answer.json()["error"]["message"]
    assert backup.configured(server.settings, server.owner) is None


def test_back_up_now_is_a_job(server):
    answer = server.post("/jobs", {"kind": "backup"})
    assert answer.status_code == 202, answer.text
    assert answer.json()["data"]["subject"] == {"kind": "backup", "id": "backup"}


def test_the_secrets_file_is_private(backed):
    assert backup.secrets_path(backed.settings).stat().st_mode & 0o777 == 0o600


def test_the_commands_show_and_run(backed, remote, monkeypatch, capsys):
    from conftest import OWNER_EMAIL
    monkeypatch.setattr(admin, "read_settings", lambda: backed.settings)
    _word(backed, "picar")

    assert admin.main(["backup", "run", "--email", OWNER_EMAIL]) == 0
    assert "committed" in capsys.readouterr().out
    assert admin.main(["backup", "show"]) == 0
    shown = capsys.readouterr().out
    assert remote.as_uri() in shown and TOKEN not in shown
