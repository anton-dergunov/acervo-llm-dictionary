"""Putting back a story a bundle carried: `POST /stories/import`.

What it must do is what the story job does, without the job and without a model: rows, pictures and
narration, written together, and nothing queued (`docs/features/export.md`, "Import").
"""

from __future__ import annotations

import base64
import io
import math
import struct
import wave

from graph_records import lexeme, sense, vocabulary, vocabulary_id
from PIL import Image

from acervo.pronunciation import encode
from acervo.repository import graph, jobs

DEVICE = "device000000001"
API = "/api/acervo/v1"


def wav(seconds: float = 0.5) -> bytes:
    frames = bytearray()
    for index in range(int(24_000 * seconds)):
        frames += struct.pack("<h", int(12_000 * math.sin(2 * math.pi * 220 * index / 24_000)))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(24_000)
        out.writeframes(bytes(frames))
    return buffer.getvalue()


def webp() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 120, 40)).save(buffer, format="WEBP", quality=80)
    return buffer.getvalue()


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


def story(made, **overrides):
    opus = encode.to_opus(wav())
    return {
        "vocabularyId": made[0]["vocabularyId"], "typeId": "funny", "styleId": "watercolor",
        "title": "El mercado", "titleTranslation": "The market", "emoji": "🛒", "modelId": "gemini-test",
        "guidance": "", "starred": True, "archived": False,
        "words": [{"lexemeId": one["id"], "sourceText": one["headword"], "forms": [one["headword"]],
                   "translationForms": ["word"]} for one in made],
        "parts": [
            {"heading": "Uno", "headingTranslation": "One", "text": "Hola. Adiós.", "translation": "Hi. Bye.",
             "imagePrompt": "A market.", "picture": b64(webp()), "imageModelId": "image-test",
             "audioProviderId": "google", "audioModelId": "voice-test", "audioVoice": "Kore",
             "passages": [{"text": "Hola. ", "direction": "warmly", "audio": b64(opus)},
                          {"text": "Adiós.", "direction": "", "audio": b64(wav())}]},
            {"heading": "", "headingTranslation": "", "text": "Fin.", "translation": "End.",
             "imagePrompt": "", "picture": None, "imageModelId": "", "audioProviderId": "",
             "audioModelId": "", "audioVoice": "", "passages": []},
        ],
        **overrides,
    }


def send(server, body, device: str = DEVICE):
    import json

    headers = {**server.auth, "Content-Type": "application/json", "X-Acervo-Device": device}
    return server.client.post(f"{API}/stories/import", headers=headers,
                              content=json.dumps(body).encode())


def media_files(server) -> list[str]:
    return sorted(str(path.relative_to(server.media)) for path in server.media.rglob("*") if path.is_file())


def test_a_story_is_written_whole_and_nothing_is_queued(server):
    made = words(server)
    before = jobs.open_jobs(server.owner)
    carried = story(made)
    answer = send(server, carried)
    assert answer.status_code == 201, answer.text
    row = answer.json()["data"]

    assert row["title"] == "El mercado" and row["parts"] == 2 and row["starred"] is True
    assert row["vocabularyId"] == vocabulary_id("es") and row["language"] == "es"
    assert jobs.open_jobs(server.owner) == before, "an import spends nothing, so it queues nothing"

    first, second = graph.story_parts(server.owner, row["id"])
    assert first["imageRef"].startswith(f"stories/{row['id']}/") and first["imageModelId"] == "image-test"
    assert (server.media / first["imageRef"]).read_bytes() == base64.b64decode(carried["parts"][0]["picture"]), \
        "a picture Acervo drew is already a master, and is kept byte for byte"
    passages = first["audioSegments"]
    assert [one["text"] for one in passages] == ["Hola. ", "Adiós."]
    assert passages[0]["direction"] == "warmly"
    assert (server.media / passages[0]["audioRef"]).read_bytes() == base64.b64decode(
        carried["parts"][0]["passages"][0]["audio"]), "compressed audio passes through untouched"
    assert passages[1]["audioMime"] == encode.STORED_MIME, "an uncompressed passage is stored as a clip is"
    assert all(one["durationSeconds"] > 0.4 for one in passages), "the length is measured, not taken on trust"
    assert first["audioVoice"] == "Kore"

    assert not second["imageRef"] and not second["imageModelId"] and second["audioSegments"] == []
    assert not second["audioProviderId"], "a part nobody read names no voice"

    held = graph.story_words(server.owner, row["id"])
    assert [one["lexemeId"] for one in held] == [one["id"] for one in made]
    assert held[0]["forms"] == ["palabra0"] and held[0]["translationForms"] == ["word"]


def test_a_word_from_another_vocabulary_is_refused_and_leaves_no_file(server):
    made = words(server)
    elsewhere = words(server, 1, language="pt")
    answer = send(server, story(made + elsewhere))
    assert answer.status_code == 400
    assert "one vocabulary" in answer.json()["error"]["message"]
    assert media_files(server) == []


def test_another_accounts_word_is_not_found(server, other):
    made = words(server)
    other.push({"vocabularies": [vocabulary()]})
    theirs = lexeme(headword="ajeno", lemma="ajeno", status="active")
    other.push({"lexemes": [theirs], "senses": [sense(theirs["id"])]})
    answer = send(server, story(made, words=[{"lexemeId": theirs["id"], "sourceText": "ajeno"}]))
    assert answer.status_code == 404


def test_narration_of_other_words_is_refused_naming_the_part(server):
    made = words(server)
    carried = story(made)
    carried["parts"][0]["text"] = "Hola. Adiós, amigo."
    answer = send(server, carried)
    assert answer.status_code == 400
    assert "Part 1" in answer.json()["error"]["message"]
    assert media_files(server) == []


def test_bytes_that_are_not_a_picture_or_a_recording_are_refused(server):
    made = words(server)
    picture = story(made)
    picture["parts"][0]["picture"] = b64(b"not a picture")
    assert send(server, picture).status_code == 400

    audio = story(made)
    audio["parts"][0]["passages"][1]["audio"] = b64(b"not audio")
    answer = send(server, audio)
    assert answer.status_code == 400 and "Passage 2 of part 1" in answer.json()["error"]["message"]
    assert media_files(server) == []


def test_a_merge_that_fails_takes_the_files_with_it(server, monkeypatch):
    made = words(server)

    def refuse(*_args, **_kwargs):
        raise RuntimeError("the database went away")

    monkeypatch.setattr(graph, "merge_graph", refuse)
    answer = send(server, story(made))
    assert answer.status_code == 500
    assert media_files(server) == []


def test_a_body_past_the_limit_is_refused_before_it_is_read(server, monkeypatch):
    from acervo.api.routes import stories as route

    monkeypatch.setattr(route, "STORY_IMPORT_LIMIT", 1024)
    answer = send(server, story(words(server)))
    assert answer.status_code == 413
