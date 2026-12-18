"""Putting back a story a bundle carried, through the bundle import (`services/story_import`).

What it must do is what the story job does, without the job and without a model: rows, pictures and
narration, written together, and nothing queued (`docs/features/export.md`, "Import").
"""

from __future__ import annotations

import io
import math
import struct
import wave

from bundle_plans import media_files, webp
from graph_records import lexeme, sense, vocabulary, vocabulary_id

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


def words(server, count: int = 2, language: str = "es"):
    server.push({"vocabularies": [vocabulary(language=language, definitionLang=language)]})
    made = []
    for index in range(count):
        entry = lexeme(headword=f"palabra{index}", lemma=f"palabra{index}", status="active", language=language)
        server.push({"lexemes": [entry], "senses": [sense(entry["id"])]})
        made.append(entry)
    return made


PICTURE, OPUS, WAV = "stories/mercado/1.webp", "stories/mercado/1-1.opus", "stories/mercado/1-2.wav"


def files() -> dict[str, bytes]:
    """The story's files as its bundle carries them, by the paths `story` names."""
    return {PICTURE: webp(), OPUS: encode.to_opus(wav()), WAV: wav()}


def story(made, **overrides):
    return {
        "vocabularyId": made[0]["vocabularyId"], "typeId": "funny", "styleId": "watercolor",
        "title": "El mercado", "titleTranslation": "The market", "emoji": "🛒", "modelId": "gemini-test",
        "guidance": "", "starred": True, "archived": False,
        "words": [{"lexemeId": one["id"], "sourceText": one["headword"], "forms": [one["headword"]],
                   "translationForms": ["word"]} for one in made],
        "parts": [
            {"heading": "Uno", "headingTranslation": "One", "text": "Hola. Adiós.", "translation": "Hi. Bye.",
             "imagePrompt": "A market.", "picture": PICTURE, "imageModelId": "image-test",
             "audioProviderId": "google", "audioModelId": "voice-test", "audioVoice": "Kore",
             "passages": [{"text": "Hola. ", "direction": "warmly", "audio": OPUS},
                          {"text": "Adiós.", "direction": "", "audio": WAV}]},
            {"heading": "", "headingTranslation": "", "text": "Fin.", "translation": "End.",
             "imagePrompt": "", "picture": None, "imageModelId": "", "audioProviderId": "",
             "audioModelId": "", "audioVoice": "", "passages": []},
        ],
        **overrides,
    }


def send(server, body, carried: dict[str, bytes] | None = None):
    return server.import_bundle({"stories": [body]}, carried or files())


def stored(server) -> dict:
    (row,) = [one for one in server.pull().json()["data"]["changes"]["stories"] if not one["deleted"]]
    return row


def test_a_story_is_written_whole_and_nothing_is_queued(server):
    made = words(server)
    before = jobs.open_jobs(server.owner)
    carried = files()
    answer = send(server, story(made), carried)
    assert answer.status_code == 200, answer.text
    row = stored(server)

    assert row["title"] == "El mercado" and row["parts"] == 2 and row["starred"] is True
    assert row["vocabularyId"] == vocabulary_id("es") and row["language"] == "es"
    assert jobs.open_jobs(server.owner) == before, "an import spends nothing, so it queues nothing"

    first, second = graph.story_parts(server.owner, row["id"])
    assert first["imageRef"].startswith(f"stories/{row['id']}/") and first["imageModelId"] == "image-test"
    assert (server.media / first["imageRef"]).read_bytes() == carried[PICTURE], \
        "a picture Acervo drew is already a master, and is kept byte for byte"
    passages = first["audioSegments"]
    assert [one["text"] for one in passages] == ["Hola. ", "Adiós."]
    assert passages[0]["direction"] == "warmly"
    assert (server.media / passages[0]["audioRef"]).read_bytes() == carried[OPUS], \
        "compressed audio passes through untouched"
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
    assert send(server, story(made), {**files(), PICTURE: b"not a picture"}).status_code == 400

    answer = send(server, story(made), {**files(), WAV: b"not audio"})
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


def test_stories_of_one_bundle_follow_each_other_in_their_vocabulary(server):
    made = words(server)
    second = story(made, title="El puerto")
    second["parts"] = [second["parts"][1]]
    answer = server.import_bundle({"stories": [story(made), second]}, files())
    assert answer.status_code == 200, answer.text
    rows = [one for one in server.pull().json()["data"]["changes"]["stories"] if not one["deleted"]]
    (first, first_title), (second_at, second_title) = sorted((one["position"], one["title"]) for one in rows)
    assert (first_title, second_title, second_at - first) == ("El mercado", "El puerto", 1)
