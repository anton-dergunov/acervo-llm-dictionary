"""What a voice is sent: the text without its closing full stop (`speak.py`, the third decision)."""

from __future__ import annotations

import pytest

from acervo.models import listing
from acervo.pronunciation.speak import as_said, speak
from provider_rows import GOOGLE_KEYED, google_voices, providers


@pytest.mark.parametrize(("text", "sent"), [
    ("Я мою пол.", "Я мою пол"),
    ("В анкете нужно указать пол. ", "В анкете нужно указать пол"),
    ("Hola.", "Hola"),
    ("No sé...", "No sé..."),
    ("No sé…", "No sé…"),
    ("¿Vienes?", "¿Vienes?"),
    ("¡Qué bien!", "¡Qué bien!"),
    ("私は学生です。", "私は学生です。"),
    ("मैं घर जा रहा हूँ।", "मैं घर जा रहा हूँ।"),
    ("Он сказал: «Пол.»", "Он сказал: «Пол.»"),
    ("пол", "пол"),
    (".", "."),
], ids=lambda value: value)
def test_only_one_closing_full_stop_is_left_out(text, sent):
    assert as_said(text) == sent


def test_the_voice_is_sent_the_trimmed_text(monkeypatch):
    sent: list[str] = []

    def speech(row, model, words, **_):
        sent.append(words)
        return b"RIFF-not-really-audio", "audio/wav"

    monkeypatch.setattr("acervo.models.google_tts.speech", speech)
    monkeypatch.setattr(listing, "_google_voices", google_voices)
    spoken = speak("Я мою пол.", "ru", chosen=None, catalogue=providers(GOOGLE_KEYED))
    assert sent == ["Я мою пол"]
    assert spoken.result.data
