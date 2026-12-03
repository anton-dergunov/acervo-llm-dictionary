"""Putting back a loop a bundle carried: `POST /loops/import`, and `GET /loops/{id}/script` for export.

What it must do is what the render's store step does, without the render: rows, track and script,
written together, nothing queued and no generator asked (`docs/features/export.md`, "Import").
"""

from __future__ import annotations

import base64
import json

from graph_records import lexeme, sense, vocabulary, vocabulary_id

from acervo.repository import graph, jobs, loop_scripts

DEVICE = "device000000001"
API = "/api/acervo/v1"
TRACK = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" * 64
SCRIPT = {"lines": [{"text": "Hoy hablamos de la comida."}]}


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def words(server, count: int = 2, language: str = "es"):
    server.push({"vocabularies": [vocabulary(language=language, definitionLang=language)]})
    made = []
    for index in range(count):
        entry = lexeme(headword=f"palabra{index}", lemma=f"palabra{index}", status="active", language=language)
        server.push({"lexemes": [entry], "senses": [sense(entry["id"])]})
        made.append(entry)
    return made


def loop(made, **overrides):
    return {
        "vocabularyId": made[0]["vocabularyId"], "format": "radio-lesson", "switches": {"quiz": True},
        "fallbackFrom": None, "styleId": "lofi", "seed": 1234, "engineVersion": "2.1.0",
        "bedFingerprint": "f35282aaf3c40245", "durationSeconds": 92.5, "starred": True, "archived": False,
        "items": [{"lexemeId": one["id"], "sourceText": one["headword"], "targetText": "word",
                   "emotion": None, "startSeconds": 10.0 * index, "sourceRevealSeconds": 10.0 * index + 1,
                   "targetRevealSeconds": None, "endSeconds": 10.0 * index + 9} for index, one in enumerate(made)],
        "cues": [
            {"group": 0, "kind": "intro", "section": "intro", "item": None, "side": None, "role": "guide",
             "language": "en", "text": "Today: food.", "take": 0, "startSeconds": 0.0, "endSeconds": 2.0},
            {"group": 1, "kind": "word", "section": "words", "item": 1, "side": "source", "role": "native",
             "language": "es", "text": "palabra1", "take": 1, "startSeconds": 11.0, "endSeconds": 12.0},
        ],
        "script": SCRIPT, "track": b64(TRACK),
        **overrides,
    }


def send(server, body, device: str = DEVICE):
    headers = {**server.auth, "Content-Type": "application/json", "X-Acervo-Device": device}
    return server.client.post(f"{API}/loops/import", headers=headers, content=json.dumps(body).encode())


def media_files(server) -> list[str]:
    return sorted(str(path.relative_to(server.media)) for path in server.media.rglob("*") if path.is_file())


def test_a_loop_is_written_whole_and_nothing_is_queued(server):
    made = words(server)
    before = jobs.open_jobs(server.owner)
    answer = send(server, loop(made))
    assert answer.status_code == 201, answer.text
    row = answer.json()["data"]

    assert row["vocabularyId"] == vocabulary_id("es") and row["language"] == "es"
    assert row["format"] == "radio-lesson" and row["switches"] == {"quiz": True}
    assert row["styleId"] == "lofi" and row["seed"] == 1234 and row["bedFingerprint"] == "f35282aaf3c40245"
    assert row["starred"] is True and row["durationSeconds"] == 92.5 and row["audioMime"] == "audio/mpeg"
    assert row["audioRef"].startswith(f"loops/es/{row['id']}-") and row["audioRef"].endswith(".mp3"), \
        "an imported track is named as a rendered one is"
    assert (server.media / row["audioRef"]).read_bytes() == TRACK, "the track is stored as it arrived"
    assert jobs.open_jobs(server.owner) == before, "an import spends nothing, so it queues nothing"

    items = sorted(graph.loop_items(server.owner, row["id"]), key=lambda one: one["position"])
    assert [one["lexemeId"] for one in items] == [one["id"] for one in made]
    assert items[1]["startSeconds"] == 10.0 and items[1]["sourceRevealSeconds"] == 11.0
    cues = sorted(graph.loop_cues(server.owner, row["id"]), key=lambda one: one["position"])
    assert cues[0]["loopItemId"] is None and cues[1]["loopItemId"] == items[1]["id"]
    assert cues[1]["side"] == "source" and cues[1]["take"] == 1
    assert loop_scripts.script(server.owner, row["id"]) == SCRIPT, "New music keeps the lines"


def test_the_script_is_read_back_for_an_export(server, other):
    made = words(server)
    row = send(server, loop(made)).json()["data"]
    answer = server.client.get(f"{API}/loops/{row['id']}/script", headers=server.auth)
    assert answer.status_code == 200 and answer.json()["data"] == {"script": SCRIPT}

    drill = send(server, loop(made, format="classic", script=None)).json()["data"]
    assert server.client.get(f"{API}/loops/{drill['id']}/script", headers=server.auth).json()["data"] == {"script": None}

    assert other.client.get(f"{API}/loops/{row['id']}/script", headers=other.auth).status_code == 404


def test_a_word_from_another_vocabulary_is_refused_and_leaves_no_file(server):
    made = words(server)
    elsewhere = words(server, 1, language="pt")
    answer = send(server, loop(made + elsewhere))
    assert answer.status_code == 400
    assert "one vocabulary" in answer.json()["error"]["message"]
    assert media_files(server) == []


def test_a_vocabulary_not_held_is_not_found(server):
    made = words(server)
    answer = send(server, loop(made, vocabularyId="nosuchvocabula1"))
    assert answer.status_code == 404
    assert media_files(server) == []


def test_another_accounts_word_is_not_found(server, other):
    made = words(server)
    theirs = words(other, 1)
    carried = loop(made)
    carried["items"][0]["lexemeId"] = theirs[0]["id"]
    assert send(server, carried).status_code == 404


def test_a_line_naming_a_word_the_loop_lacks_is_refused_by_number(server):
    made = words(server)
    carried = loop(made)
    carried["cues"][1]["item"] = 5
    answer = send(server, carried)
    assert answer.status_code == 400 and "Line 2" in answer.json()["error"]["message"]
    assert media_files(server) == []


def test_a_track_that_is_not_an_mp3_is_refused(server):
    made = words(server)
    answer = send(server, loop(made, track=b64(b"OggS-not-what-a-render-writes")))
    assert answer.status_code == 400 and answer.json()["error"]["code"] == "unreadable_audio"
    assert media_files(server) == []


def test_a_merge_that_fails_takes_the_track_with_it(server, monkeypatch):
    made = words(server)

    def refuse(*_args, **_kwargs):
        raise RuntimeError("the database went away")

    monkeypatch.setattr(graph, "merge_graph", refuse)
    answer = send(server, loop(made))
    assert answer.status_code == 500
    assert media_files(server) == []


def test_a_body_past_the_limit_is_refused_before_it_is_read(server, monkeypatch):
    from acervo.api.routes import loops as route

    monkeypatch.setattr(route, "LOOP_IMPORT_LIMIT", 1024)
    answer = send(server, loop(words(server)))
    assert answer.status_code == 413
