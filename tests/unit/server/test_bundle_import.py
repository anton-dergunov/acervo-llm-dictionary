"""Importing a bundle in one go: `PUT /imports`, then `POST /imports/{id}` (`services/bundle_import`).

One upload and one plan, written in one transaction, whole or not at all, and nothing queued
(`docs/features/export.md`, "Import"). Stories and loops are in `test_story_import.py` and
`test_loop_import.py`; recordings in `test_pronunciations.py`.
"""

from __future__ import annotations

import asyncio
import io
import zipfile

import pytest
from bundle_plans import brief, media_files, sense_draft, waiting, webp, word
from graph_records import lexeme, sense, stamp, vocabulary, vocabulary_id

from acervo.domain import SCHEMA_VERSION
from acervo.repository import graph, jobs
from acervo.services import bundle_import


def held(server, key):
    return [row for row in server.pull().json()["data"]["changes"][key] if not row["deleted"]]


def scratch(server):
    """Two words: one with a brief and its picture in the bundle, one with nothing drawn."""
    itch = sense_draft(0, "Causar picor.", images=[brief()])
    chop = sense_draft(1, "Cortar en trozos.")
    picar = word("picar", [itch, chop])
    picar["pictures"] = [{"senseId": itch["id"], "path": "media/picar-1.webp", "drawnBy": "vertex/imagen-4"}]
    return picar, itch, chop


def test_a_bundle_lands_whole_in_one_write_and_queues_nothing(server):
    italian = vocabulary(id=vocabulary_id("it"), language="it", definitionLang="it", displayName="Italiano")
    picar, itch, chop = scratch(server)
    mangiare = word("mangiare", [sense_draft(0, "Mangiare.", language="it")], language="it", topics=["Cibo"])
    picture = webp()
    cursor = server.pull().json()["data"]["cursor"]

    answer = server.import_bundle(
        {"vocabularies": [vocabulary(), italian],
         "topics": [{"id": "topiccibo000001", "name": "Cibo", "order": 0, **stamp()}],
         "words": [picar, mangiare]},
        {"media/picar-1.webp": picture, "es/picar.yaml": b"never read by the server"},
    )
    assert answer.status_code == 200, answer.json()
    assert answer.json()["data"] == {"words": 2, "pictures": 1, "recordings": 0, "stories": 0, "loops": 0,
                                     "files": 1}
    assert jobs.open_jobs(server.owner) == [], "an import spends nothing, so it queues nothing"

    lexemes = {row["headword"]: row for row in held(server, "lexemes")}
    assert lexemes["picar"]["id"] == picar["draft"]["id"], "the ids the device minted are the ids stored"
    assert lexemes["mangiare"]["vocabularyId"] == vocabulary_id("it")
    assert lexemes["mangiare"]["topicIds"] == ["topiccibo000001"], "a topic the bundle brings can be named"

    pictures = {row["senseId"]: row for row in held(server, "imagePrompts")}
    drawn = pictures[itch["id"]]
    assert drawn["imageModelId"] == "vertex/imagen-4", "a picture put back is an ordinary drawn one, and can be redrawn"
    assert drawn["prompt"] == "A hand scratching a back.", "its brief came with it"
    assert (server.media / drawn["imageRef"]).read_bytes() == picture, "a master is kept byte for byte"
    assert chop["id"] not in pictures, "a sense with no picture has no record of one"
    assert not server.painter.calls

    revisions = sorted(row["revision"] for key in ("lexemes", "senses", "imagePrompts") for row in held(server, key))
    assert revisions[0] == cursor + 1 + 3, "one write: the vocabularies and topic first, then every word"
    assert waiting(server) == [], "the upload is removed once applied"


def test_a_word_file_alone_needs_no_upload(server):
    server.push({"vocabularies": [vocabulary()]})
    answer = server.import_bundle({"words": [word("picar")]})
    assert answer.status_code == 200, answer.json()
    assert [row["headword"] for row in held(server, "lexemes")] == ["picar"]


def test_a_merge_that_fails_leaves_no_file_no_record_and_no_upload(server, monkeypatch):
    server.push({"vocabularies": [vocabulary()]})
    picar, *_ = scratch(server)

    def refuse(*_args, **_kwargs):
        raise RuntimeError("the database went away")

    monkeypatch.setattr(graph, "merge_graph", refuse)
    answer = server.import_bundle({"words": [picar]}, {"media/picar-1.webp": webp()})
    assert answer.status_code == 500
    monkeypatch.undo()
    assert media_files(server) == [] and waiting(server) == []
    assert held(server, "lexemes") == []


def test_a_refused_word_names_itself_and_nothing_of_the_bundle_lands(server):
    server.push({"vocabularies": [vocabulary()]})
    picar, *_ = scratch(server)
    broken = word("rascar", [sense_draft(0, "")])
    answer = server.import_bundle({"words": [picar, broken]}, {"media/picar-1.webp": webp()})
    assert answer.status_code == 400
    assert media_files(server) == [] and held(server, "lexemes") == []


def test_a_word_already_stored_under_a_minted_id_is_refused(server):
    entry = lexeme(headword="picar", lemma="picar", status="active")
    server.push({"vocabularies": [vocabulary()], "lexemes": [entry], "senses": [sense(entry["id"])]})
    again = word("picar")
    again["draft"]["id"] = entry["id"]
    again["minted"][0] = entry["id"]
    answer = server.import_bundle({"words": [again]})
    assert answer.status_code == 409, "an import adds words; it never overwrites one"


@pytest.mark.parametrize("change, files, said", [
    (lambda plan: plan["words"][0]["pictures"].append(dict(plan["words"][0]["pictures"][0])),
     {"media/picar-1.webp": webp()}, "names one file twice"),
    (lambda plan: None, {"media/other.webp": webp()}, "is not in the bundle"),
    (lambda plan: None, {"media/picar-1.webp": b"not a picture"}, "could not be read as an image"),
    (lambda plan: plan["words"][0]["pictures"][0].update(senseId="nosuchsense0001"),
     {"media/picar-1.webp": webp()}, "a meaning the word does not have"),
])
def test_a_bundle_that_does_not_match_its_plan_is_refused_whole(server, change, files, said):
    server.push({"vocabularies": [vocabulary()]})
    picar, *_ = scratch(server)
    plan = {"words": [picar]}
    change(plan)
    answer = server.import_bundle(plan, files)
    assert answer.status_code == 400 and said in answer.json()["error"]["message"], answer.json()
    assert media_files(server) == [] and waiting(server) == [] and held(server, "lexemes") == []


@pytest.mark.parametrize("says_so", [True, False])
def test_a_name_in_utf8_is_read_as_one_whether_or_not_the_zip_says_so(server, says_so):
    """A Mac's own archiver does not say so, and Safari unpacks a download, so a starter vocabulary is
    often compressed again before it is imported."""
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        for name in ("media/ja/兄-1.webp", "media/es/picar-1.webp"):
            archive.writestr(name, name.encode())
    data = bytearray(packed.getvalue())
    if not says_so:
        for mark, field in ((b"PK\x03\x04", 7), (b"PK\x01\x02", 9)):
            at = data.find(mark)
            while at != -1:
                data[at + field] &= ~0x08
                at = data.find(mark, at + 4)
    with zipfile.ZipFile(io.BytesIO(bytes(data))) as archive:
        bundle = bundle_import._Bundle(server.settings, archive)
        for name in ("media/ja/兄-1.webp", "media/es/picar-1.webp"):
            assert bundle.read(name, "The picture") == name.encode()


def test_a_plan_naming_files_needs_its_upload(server):
    server.push({"vocabularies": [vocabulary()]})
    picar, *_ = scratch(server)
    answer = server.import_bundle({"words": [picar]})
    assert answer.status_code == 400 and "no bundle was uploaded" in answer.json()["error"]["message"]
    gone = server.post("/imports/nosuchimport001", {"schemaVersion": SCHEMA_VERSION, "deviceId": "device000000001"})
    assert gone.status_code == 404


def test_an_upload_that_is_not_a_zip_is_refused(server):
    uploaded = server.client.put("/api/acervo/v1/imports", headers=server.auth, content=b"not a zip")
    import_id = uploaded.json()["data"]["importId"]
    answer = server.post(f"/imports/{import_id}", {"schemaVersion": SCHEMA_VERSION,
                                                   "deviceId": "device000000001", "words": []})
    assert answer.status_code == 400 and "not a zip" in answer.json()["error"]["message"]
    assert waiting(server) == []


def test_a_new_upload_replaces_one_left_waiting(server):
    first = server.client.put("/api/acervo/v1/imports", headers=server.auth, content=b"first").json()["data"]
    second = server.client.put("/api/acervo/v1/imports", headers=server.auth, content=b"second").json()["data"]
    assert first["importId"] != second["importId"]
    assert waiting(server) == [f"{server.owner}/{second['importId']}/bundle.zip"]
    answer = server.post(f"/imports/{first['importId']}", {"schemaVersion": SCHEMA_VERSION,
                                                          "deviceId": "device000000001"})
    assert answer.status_code == 404


def test_an_upload_past_the_limit_is_refused_and_not_kept(server, monkeypatch):
    monkeypatch.setattr(bundle_import, "BUNDLE_LIMIT", 1024)
    answer = server.client.put("/api/acervo/v1/imports", headers=server.auth, content=b"x" * 4096)
    assert answer.status_code == 413
    assert waiting(server) == []


def test_an_upload_that_stops_partway_is_refused_in_words(tmp_path):
    from starlette.requests import ClientDisconnect

    from acervo.api.payload import file_body
    from acervo.errors import ApiError

    class Stopping:
        headers = {"content-length": "1000"}

        async def stream(self):
            yield b"x" * 100
            raise ClientDisconnect()

    with pytest.raises(ApiError) as refused:
        asyncio.run(file_body(Stopping(), tmp_path / "bundle.zip", 10_000))
    assert refused.value.code == "upload_stopped" and refused.value.noted["received"] == 100


def test_a_server_that_starts_removes_uploads_left_waiting(server):
    server.client.put("/api/acervo/v1/imports", headers=server.auth, content=b"left behind")
    assert waiting(server)
    bundle_import.sweep(server.settings)
    assert not (server.media / ".imports").exists()
