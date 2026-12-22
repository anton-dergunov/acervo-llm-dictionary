"""`scripts/starter/record.py`: what a starter word says aloud, what is left to record, who reads it."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from acervo.models import chain
from acervo.models.errors import ChainExhausted, ProviderRefused, ProviderUnavailable
from acervo.models.local import load_local
from acervo.models.providers import Providers
from acervo.models.results import Answer, AudioResult

REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("starter_record", REPO_ROOT / "scripts" / "starter" / "record.py")
record = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = record
_spec.loader.exec_module(record)

Wanted = record.Wanted

DRAFT = {
    "headword": "abrazar",
    "senses": [
        {"order": 1, "examples": [{"text": "Te abrazo."}, {"text": "  "}]},
        {"order": 0, "examples": [{"text": "Voy a abrazar a mi amiga."}]},
    ],
}


def test_a_word_says_its_headword_then_its_examples_in_sense_order() -> None:
    assert record.wanted_in(DRAFT) == [
        Wanted("lexeme", "abrazar"),
        Wanted("example", "Voy a abrazar a mi amiga."),
        Wanted("example", "Te abrazo."),
    ]


def test_a_file_is_named_for_its_kind_and_its_words() -> None:
    headword = record.file_name(Wanted("lexeme", "abrazar"))
    assert headword.startswith("headword-") and headword.endswith(".ogg")
    assert record.file_name(Wanted("example", "Te abrazo.")).startswith("example-")
    assert record.file_name(Wanted("example", "Te abrazo")) != record.file_name(Wanted("example", "Te abrazo."))


def test_what_is_recorded_is_skipped_and_a_lost_file_is_recorded_again(tmp_path: Path) -> None:
    wanted = record.wanted_in(DRAFT)
    kept, lost = wanted[0], wanted[1]
    (tmp_path / record.file_name(kept)).write_bytes(b"ogg")
    held = [{"target": one.target, "text": one.text, "file": record.file_name(one)} for one in (kept, lost)]
    assert record.missing(wanted, held, tmp_path) == wanted[1:]


def test_replacing_counts_a_text_another_reader_recorded_as_missing(tmp_path: Path) -> None:
    wanted = record.wanted_in(DRAFT)
    gemini = record.Reader("vertex", "google-cloud", "gemini-3.1-flash-tts-preview", "Achernar", "es-MX", checked=True)
    held = []
    for one, model, voice in ((wanted[0], "gemini-3.1-flash-tts-preview", "Achernar"),
                              (wanted[1], "Wavenet", "es-US-Wavenet-A"),
                              (wanted[2], "gemini-3.1-flash-tts-preview", "Puck")):
        (tmp_path / record.file_name(one)).write_bytes(b"ogg")
        held.append({"target": one.target, "text": one.text, "file": record.file_name(one),
                     "providerId": "google-cloud", "modelId": model, "voice": voice})
    assert record.missing(wanted, held, tmp_path) == []
    assert record.missing(wanted, held, tmp_path, gemini) == wanted[1:]


class Ear:
    """A transcriber that hears what it is told to, one answer a take."""

    def __init__(self, *heard: str) -> None:
        self.heard = list(heard)

    def hear(self, audio: bytes, language: str) -> str:
        return self.heard.pop(0)


def test_a_take_heard_saying_more_is_recorded_once_more_and_the_second_kept(monkeypatch: pytest.MonkeyPatch,
                                                                            providers: Providers) -> None:
    takes = iter([b"first", b"second", b"third"])
    monkeypatch.setattr(record, "say", lambda text, reader, catalogue, wait=None: (next(takes), "audio/wav", "Achernar"))
    monkeypatch.setattr(record.encode, "compact", lambda data, mime: (data, "audio/ogg"))
    gemini = record.Reader("vertex", "google-cloud", "gemini-3.1-flash-tts-preview", "Achernar", "es-MX", checked=True)

    data, voice, check = record.take("Te abrazo.", gemini, providers, Ear("Te abrazo."))
    assert (data, check["added"], "retook" in check) == (b"first", [], False)

    data, voice, check = record.take("Te abrazo.", gemini, providers,
                                     Ear("Te abrazo, dijo ella con mucho cariño.", "Te abrazo, y luego se fue lejos."))
    assert data == b"third"
    assert check["retook"] == 1 and check["added"] and check["readded"]

    # One word said as a longer one is as wrong as a sentence added.
    takes = iter([b"first", b"second", b"plain"])
    data, voice, check = record.take("Я мою пол.", gemini, providers, Ear("Я – мою половину.", "Я мою пол."))
    assert (data, check["changed"], check["rechanged"]) == (b"second", ["пол→половину"], [])

    # A plain voice is not listened to.
    assert record.take("Te abrazo.", reader(), providers, None)[2] is None


def test_an_entry_the_draft_no_longer_says_is_dropped_with_its_file(tmp_path: Path) -> None:
    stale = {"target": "example", "text": "Ya no.", "file": "example-old.ogg"}
    fresh = {"target": "lexeme", "text": "abrazar", "file": record.file_name(Wanted("lexeme", "abrazar"))}
    kept = record.current([stale, fresh], record.wanted_in(DRAFT))
    assert kept == [fresh]
    record.write_clips(tmp_path, kept)
    (tmp_path / "example-old.ogg").write_bytes(b"ogg")
    (tmp_path / fresh["file"]).write_bytes(b"ogg")
    assert record.remove_orphans([(tmp_path, [], [])]) == 1
    assert sorted(path.name for path in tmp_path.glob("*.ogg")) == [fresh["file"]]
    assert json.loads((tmp_path / "clips.json").read_text()) == [fresh]


@pytest.fixture
def providers(tmp_path: Path) -> Providers:
    """A laptop's providers file, as `load_local` reads it."""
    path = tmp_path / "providers.local.json"
    path.write_text(json.dumps({"providers": [
        {"id": "plain", "family": "google-cloud", "models": {"audio": [
            {"id": "Wavenet", "voices": [{"name": "es-US-Wavenet-A", "locale": "es-US"},
                                         {"name": "es-ES-Wavenet-E", "locale": "es-ES"}]},
            {"id": "Standard", "voices": [{"name": "th-TH-Standard-A", "locale": "th-TH"}]},
        ]}, "key": "k"},
    ]}))
    return load_local(path)


def test_a_vocabulary_is_read_by_the_first_pair_that_speaks_its_variety(providers: Providers) -> None:
    candidates = chain.resolve("audio", None, providers)
    mexico = record.reader_for(candidates, "es-MX")
    assert (mexico.model, mexico.voice, mexico.family) == ("Wavenet", "es-US-Wavenet-A", "google-cloud")
    assert record.reader_for(candidates, "es-ES").voice == "es-ES-Wavenet-E"
    assert record.reader_for(candidates, "th-TH").model == "Standard"
    assert record.reader_for(candidates, "ko-KR") is None


def reader() -> object:
    return record.Reader("plain", "google-cloud", "Wavenet", "es-US-Wavenet-A", "es-MX")


def exhausted() -> ChainExhausted:
    return ChainExhausted((("plain", "Wavenet"),), ProviderUnavailable("rate_limited", "429"))


def test_a_busy_provider_is_waited_out_and_asked_again(monkeypatch: pytest.MonkeyPatch, providers: Providers) -> None:
    answers = [exhausted(), exhausted()]
    asked = []

    def speak(text, language, **kwargs):
        asked.append((language, tuple(kwargs["chosen"]), kwargs["voice"]("plain", "Wavenet", language)))
        if answers:
            raise answers.pop(0)
        return type("Spoken", (), {"result": AudioResult(b"mp3", "audio/mpeg", Answer("plain", "Wavenet", 0.1, None),
                                                         voice="es-US-Wavenet-A")})()

    monkeypatch.setattr(record, "speak", speak)
    waits = []
    data, mime, voice = record.say("Hola.", reader(), providers, wait=waits.append)
    assert (data, mime, voice) == (b"mp3", "audio/mpeg", "es-US-Wavenet-A")
    assert waits == [5.0, 10.0]
    # Always the one pair and its one voice: never a backup halfway through a vocabulary.
    assert set(asked) == {("es-MX", (("plain", "Wavenet"),), "es-US-Wavenet-A")}


def test_a_refusal_or_a_provider_busy_through_every_try_stops_the_run(monkeypatch: pytest.MonkeyPatch,
                                                                     providers: Providers) -> None:
    def refused(text, language, **kwargs):
        raise ProviderRefused("auth", "bad key")

    monkeypatch.setattr(record, "speak", refused)
    with pytest.raises(record.Stop, match="refused"):
        record.say("Hola.", reader(), providers, wait=lambda seconds: None)

    def busy(text, language, **kwargs):
        raise exhausted()

    monkeypatch.setattr(record, "speak", busy)
    with pytest.raises(record.Stop, match="stayed unavailable"):
        record.say("Hola.", reader(), providers, wait=lambda seconds: None)
