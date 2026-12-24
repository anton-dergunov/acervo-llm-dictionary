"""`POST /pronunciations/take`: one line of a loop, as the master, cached by what it records.

The seam LexiBeat gets its voice through while holding no provider credential of its own. What is
stubbed is the provider and only the provider, exactly as in `test_pronunciations.py`.
"""

from __future__ import annotations

import io
import logging
import math
import struct
import wave

import pytest
from graph_records import vocabulary

from acervo.api.auth import TAKE_AUDIENCE, mint_render
from acervo.models import journal
from acervo.pronunciation import takes
from acervo.repository import accounts
from provider_rows import GOOGLE

MP3 = b"ID3\x04\x00an-mp3-of-some-length"


def wav(words: str) -> bytes:
    frames = bytearray()
    for index in range(2_400 * max(len(words), 1)):
        frames += struct.pack("<h", int(12_000 * math.sin(2 * math.pi * 220 * index / 24_000)))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(24_000)
        out.writeframes(bytes(frames))
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def a_voice(server, monkeypatch, tmp_path):
    server.add_provider(GOOGLE)
    calls: list[dict] = []

    def speech(row, model, words, **kwargs):
        calls.append({"provider": row.id, "model": model, "words": words, **kwargs})
        failure = getattr(speech, "failure", None)
        if failure is not None:
            raise failure
        answer = getattr(speech, "answer", None)
        return answer if answer is not None else (wav(words), "audio/wav")

    monkeypatch.setattr("acervo.models.google_tts.speech", speech)
    speech.calls = calls
    server.speech = speech
    server.push({"vocabularies": [vocabulary()]})
    return speech


def ask(server, **overrides):
    body = {"text": "asco", "language": "es", "direction": "repulsed, recoiling slightly", "take": 0}
    return server.post("/pronunciations/take", {**body, **overrides})


# ── the master ──────────────────────────────────────────────────────────────


def test_a_take_comes_back_as_the_lossless_master_and_not_as_a_clip(server):
    """The one place in Acervo that keeps audio uncompressed on purpose: a take is about to be
    stretched, pitched and mixed into a track that is itself encoded."""
    answer = ask(server)
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"].startswith("audio/flac")
    assert answer.content[:4] == b"fLaC"
    assert answer.headers["cache-control"] == "no-store"
    # Smaller than the WAV it came from, and bigger than the Opus a *clip* would have been.
    assert len(answer.content) < len(wav("asco"))


def test_the_answer_names_who_said_it_and_whether_the_direction_landed(server):
    answer = ask(server)
    assert answer.headers["x-acervo-provider"] == "google-cloud"
    assert answer.headers["x-acervo-model"] == "gemini-3.1-flash-tts-preview"
    assert answer.headers["x-acervo-direction"] == "sent"
    assert server.speech.calls[-1]["style"]


def test_the_generators_note_reaches_the_voice_whole(server):
    """A take's `direction` is not an adjective, and it must not be framed as one.

    It is the generator's entire director note for this repetition, pace and pitch included, and the
    pace and pitch are the *only* things that differ between a word's three takes. It used to go into
    the example template's `sounding {emotion}` slot, which made a sentence that was not one and then
    cancelled that clause with a "Keep a natural pace" of its own — so every take of a word came back
    read the same way, whether or not the word carried an emotion.
    """
    note = ("Speak warmly, as if teaching someone, but clearly, slightly briskly, "
            "with a slightly brighter pitch.")
    ask(server, direction=note, text="la balsa")

    style = server.speech.calls[-1]["style"]
    assert note in style
    assert "Spanish" in style
    assert "sounding Speak" not in style
    assert "natural pace" not in style


def test_the_voice_header_means_one_thing_on_both_paths(server):
    """The voice *asked for*, empty when the owner chose none — and the same on a hit and a miss.

    A cache hit cannot know what answered, so reporting the answering voice on a fresh recording
    would make one header mean two things depending on something the caller cannot see.
    """
    fresh = ask(server, text="una palabra nueva")
    cached = ask(server, text="una palabra nueva")
    assert fresh.headers["x-acervo-voice"] == cached.headers["x-acervo-voice"] == ""

    server.put("/pronunciations/settings", {
        "voices": {"google-cloud": {"gemini-3.1-flash-tts-preview": {"es": "Kore"}}}
    })
    chosen = ask(server, text="otra palabra")
    assert chosen.headers["x-acervo-voice"] == "Kore"
    assert ask(server, text="otra palabra").headers["x-acervo-voice"] == "Kore"


def test_no_direction_at_all_reads_as_none_rather_than_dropped(server):
    answer = ask(server, direction=None)
    assert answer.headers["x-acervo-direction"] == "none"
    assert server.speech.calls[-1]["style"] is None


def test_a_dropped_direction_is_an_answer_rather_than_a_failure(server):
    """A deployment with no instruction-following voice still gets loops — three distinguishable
    takes and no emotion — because LexiBeat varies them itself when it is told the direction went
    nowhere. The requirement is met by this contract rather than by a branch on either side."""
    assert server.put("/pronunciations/settings", {"delivery": {"loops": "plain"}}).status_code == 200
    answer = ask(server)
    assert answer.status_code == 200
    assert answer.headers["x-acervo-direction"] == "dropped"
    assert answer.headers["x-acervo-model"] == "Wavenet"
    assert server.speech.calls[-1]["style"] is None


def test_an_expressive_order_with_no_directed_voice_drops_the_direction_and_is_found_again(server):
    """The clear order reads for it, and the take it records is keyed on what was sent — nothing —
    so the second request for the same line is served from disk rather than paid for again."""
    server.put("/models/selection", {"chains": {
        "audioExpressive": [{"provider": "google-cloud", "model": "Standard"}],
        "audioPlain": [{"provider": "google-cloud", "model": "Wavenet"}],
    }})
    first = ask(server)
    assert first.headers["x-acervo-direction"] == "dropped"
    assert first.headers["x-acervo-model"] == "Wavenet"
    calls = len(server.speech.calls)
    again = ask(server)
    assert again.content == first.content and len(server.speech.calls) == calls


def test_a_take_recorded_plainly_is_not_served_once_a_directed_voice_answers_again(server):
    """One day without a directed voice must not leave a line flat in every later loop that uses the
    same words: the plain take is looked for only when no directed voice can read."""
    directed = server.put("/models/selection", {"chains": {
        "audioExpressive": [{"provider": "google-cloud", "model": "Standard"}],
        "audioPlain": [{"provider": "google-cloud", "model": "Wavenet"}],
    }})
    assert directed.status_code == 200
    assert ask(server).headers["x-acervo-direction"] == "dropped"
    server.put("/models/selection", {"chains": {"audioExpressive": None}})
    calls = len(server.speech.calls)
    again = ask(server)
    assert again.headers["x-acervo-direction"] == "sent"
    assert again.headers["x-acervo-model"] == "gemini-3.1-flash-tts-preview"
    assert len(server.speech.calls) == calls + 1


@pytest.mark.parametrize(("reason", "code"), [
    ("rate_limited", "llm_rate_limited"),
    ("unavailable", "llm_unavailable"),
    ("unreachable", "llm_unreachable"),
])
def test_directed_voices_that_only_have_to_wait_are_waited_for_and_never_read_plainly(server, reason, code):
    """A third of the starters' loop lines were in a second speaker because both directed voices
    were out of allowance for a minute. A refusal that passes on its own is answered, for the
    generator to ask again — even with the line's plain take already on disk."""
    from acervo.models.errors import ProviderUnavailable

    server.put("/pronunciations/settings", {"delivery": {"loops": "plain"}})
    assert ask(server).status_code == 200
    server.put("/pronunciations/settings", {"delivery": {"loops": "expressive"}})
    server.speech.failure = ProviderUnavailable(reason, "quota", provider_id="google-cloud", model="any")
    calls = len(server.speech.calls)

    answer = ask(server)
    assert answer.status_code in (502, 503), answer.text
    assert answer.json()["error"]["code"] == code
    assert {call["model"] for call in server.speech.calls[calls:]} == {
        "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-tts"}, "only the directed voices were asked"


def test_directed_voices_that_answer_nothing_usable_drop_the_direction_and_serve_the_plain_take(server):
    """Waiting changes nothing for an answer of the wrong shape, so that is still a dropped
    direction: the plain take already recorded is served."""
    from acervo.models.errors import ProviderUnavailable

    server.put("/pronunciations/settings", {"delivery": {"loops": "plain"}})
    plain = ask(server)
    server.put("/pronunciations/settings", {"delivery": {"loops": "expressive"}})
    server.speech.failure = ProviderUnavailable("unusable", "no audio", provider_id="google-cloud", model="any")
    answer = ask(server)
    assert answer.status_code == 200 and answer.content == plain.content
    assert answer.headers["x-acervo-direction"] == "dropped"


def test_an_answer_that_arrived_compressed_is_passed_through_untouched(server):
    server.speech.answer = (MP3, "audio/mpeg")
    answer = ask(server)
    assert answer.content == MP3
    assert answer.headers["content-type"].startswith("audio/mpeg")


# ── the cache ───────────────────────────────────────────────────────────────


def test_the_same_line_is_recorded_once_and_served_from_disk_after(server):
    first = ask(server)
    calls = len(server.speech.calls)
    second = ask(server)
    assert second.content == first.content
    assert len(server.speech.calls) == calls, "the second ask should not have reached a provider"


def test_each_take_of_one_line_is_its_own_recording(server):
    """The subtle one. The director note quantises a continuous prosody into adjectives, so two
    takes can carry byte-identical instructions; without the index in the key the cache would hand
    back one recording for both and the repetition would sound *more* mechanical, not less."""
    ask(server, take=0)
    calls = len(server.speech.calls)
    assert ask(server, take=1).status_code == 200
    assert len(server.speech.calls) == calls + 1


def test_a_different_direction_is_a_different_recording(server):
    ask(server, direction="repulsed")
    calls = len(server.speech.calls)
    ask(server, direction="delighted")
    assert len(server.speech.calls) == calls + 1


def test_takes_land_in_the_cache_beside_the_database_and_never_in_the_media_volume(server):
    ask(server)
    kept, size = takes.usage(server.settings.takes_path)
    assert kept == 1 and size > 0
    assert not list(server.media.rglob("*.flac"))


def test_a_take_is_not_read_from_a_stored_pronunciation(server):
    """Tempting and wrong: a stored clip is Opus compressed for a phone, and stretching it would put
    a second lossy generation in front of the master."""
    answer = ask(server, direction=None)
    assert answer.content[:4] == b"fLaC"
    assert answer.content[:4] != b"OggS"


# ── what is refused ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("overrides", [
    {"text": ""}, {"text": "x" * 501}, {"language": "not a tag"},
    {"take": -1}, {"take": 99}, {"take": "first"},
])
def test_a_request_that_cannot_be_spoken_is_refused(server, overrides):
    assert ask(server, **overrides).status_code == 400


# ── the token ───────────────────────────────────────────────────────────────


def test_a_render_token_may_call_this_route(server):
    user = accounts.by_id(server.owner)
    token = mint_render(server.client.app.state.jwt_secret, user, render="loopmorning0001")
    answer = server.client.post(
        "/api/acervo/v1/pronunciations/take",
        headers={"Authorization": f"Bearer {token}"},
        json={"text": "asco", "language": "es", "direction": None, "take": 0},
    )
    assert answer.status_code == 200, answer.text
    assert answer.content[:4] == b"fLaC"


def test_a_render_token_may_call_nothing_else(server):
    """What the audience buys. A token lifted from the loop container is *only* this route."""
    user = accounts.by_id(server.owner)
    token = mint_render(server.client.app.state.jwt_secret, user, render="loopmorning0001")
    headers = {"Authorization": f"Bearer {token}"}
    assert server.client.get("/api/acervo/v1/graph?schemaVersion=11&since=0", headers=headers).status_code == 401
    assert server.client.get("/api/acervo/v1/pronunciations/settings", headers=headers).status_code == 401


def test_an_ordinary_session_may_call_it_too(server):
    """The owner's own session is strictly more privileged, so refusing it would buy nothing."""
    assert ask(server).status_code == 200


def test_an_unsigned_or_absent_token_is_refused(server):
    assert server.client.post("/api/acervo/v1/pronunciations/take", json={}).status_code == 401
    assert server.client.post(
        "/api/acervo/v1/pronunciations/take", headers={"Authorization": "Bearer nonsense"}, json={}
    ).status_code == 401


def test_the_audience_is_the_route_it_names(server):
    assert TAKE_AUDIENCE == "acervo:pronunciations/take"


# ── the guide's voice ───────────────────────────────────────────────────────

GEMINI = "gemini-3.1-flash-tts-preview"


def test_a_guide_line_is_said_by_the_guide_voice_and_a_native_one_is_not(server):
    server.put("/pronunciations/settings", {
        "voices": {"google-cloud": {GEMINI: {"es": "Kore", "en": "Kore"}}},
        "guideVoices": {"google-cloud": {GEMINI: {"en": "Charon"}}},
    })
    guide = ask(server, text="disgust", language="en", role="guide")
    assert guide.headers["x-acervo-voice"] == "Charon"
    assert server.speech.calls[-1]["voice"] == "Charon"
    # The same English words as a native line — an English vocabulary's own word — keep the voice
    # chosen for English, and are a recording of their own rather than the guide's take.
    native = ask(server, text="disgust", language="en", role="native")
    assert native.headers["x-acervo-voice"] == "Kore"
    assert server.speech.calls[-1]["voice"] == "Kore"
    assert ask(server, text="asco").headers["x-acervo-voice"] == "Kore"


def test_without_a_guide_voice_every_line_is_said_by_the_one_voice(server):
    server.put("/pronunciations/settings", {
        "voices": {"google-cloud": {GEMINI: {"en": "Puck"}}}})
    assert ask(server, text="disgust", language="en", role="guide").headers["x-acervo-voice"] == "Puck"


def test_a_guide_voice_for_the_language_beats_a_usual_one_for_its_variety(server):
    """`en` was chosen for the guide, and `en-GB` for the English vocabulary's own words."""
    server.push({"vocabularies": [vocabulary(language="en", region="GB", definitionLang="en", glossLangs=["es"],
                                             displayName="English", order=1)]})
    view = server.put("/pronunciations/settings", {
        "voices": {"google-cloud": {GEMINI: {"en-GB": "Kore"}}},
        "guideVoices": {"google-cloud": {GEMINI: {"en": "Charon"}}},
        "first": {"expressive": {"en-GB": ["google-cloud", "gemini-2.5-flash-tts"]}},
        "guideFirst": {"expressive": {"en": ["google-cloud", GEMINI]}},
    }).json()["data"]
    assert view["guideLanguages"] == ["en-GB", "es"]
    assert view["guideReaders"]["expressive"]["en-GB"][0]["voice"]["name"] == "Charon"
    guide = ask(server, text="disgust", language="en", role="guide")
    assert guide.headers["x-acervo-voice"] == "Charon" and guide.headers["x-acervo-model"] == GEMINI
    assert ask(server, text="disgust", language="en").headers["x-acervo-model"] == "gemini-2.5-flash-tts"


def test_a_role_that_is_neither_is_refused(server):
    answer = ask(server, role="narrator")
    assert answer.status_code == 400
    assert "native or guide" in answer.json()["error"]["message"]


def test_the_settings_offer_voices_in_the_language_the_guide_speaks(server):
    view = server.get("/pronunciations/settings").json()["data"]
    assert view["languages"] == ["es"] and view["guideLanguages"] == ["en"]
    gemini = next(entry for entry in view["orders"]["expressive"] if entry["model"] == GEMINI)
    assert "Charon" in [voice["name"] for voice in gemini["voices"]["en"]]
    assert view["guideVoices"] == {}
    refused = server.put("/pronunciations/settings", {
        "guideVoices": {"google-cloud": {GEMINI: {"en": "Nobody"}}}})
    assert refused.json()["error"]["code"] == "unknown_voice"


# ── listening to a take ─────────────────────────────────────────────────────
#
# Whisper is `conftest.EarStub`, which hears nothing unless told; the default line's direction is
# "repulsed, recoiling slightly", so hearing «Asco. Repulsed.» is the direction spoken after the text.

LEAK = "Asco. Repulsed."


def outcome(caplog) -> logging.LogRecord:
    return [record for record in caplog.records
            if record.name == journal.LOGGER and " outcome " in record.getMessage()][-1]


def test_a_take_that_spoke_its_direction_is_recorded_again_by_the_other_directed_model(server, ear, caplog, monkeypatch):
    answers = iter([wav("a"), wav("a much longer second take")])
    styles = []

    def speech(row, model, words, **kwargs):
        server.speech.calls.append({"provider": row.id, "model": model, "words": words, **kwargs})
        styles.append(kwargs.get("style"))
        return next(answers), "audio/wav"

    monkeypatch.setattr("acervo.models.google_tts.speech", speech)
    ear.saying = [LEAK]
    with caplog.at_level(logging.INFO, logger=journal.LOGGER):
        answer = ask(server)

    assert answer.status_code == 200, answer.text
    calls = server.speech.calls
    assert len(calls) == 2 and len(ear.calls) == 2, "recorded exactly once more, and heard again"
    assert calls[0]["model"] != calls[1]["model"], "one model stuck on a direction mostly stays stuck"
    assert calls[0]["voice"] == calls[1]["voice"]
    assert styles[0] == styles[1], "asked with the same direction"
    line = outcome(caplog)
    assert line.levelno == logging.INFO
    message = line.getMessage()
    assert "result=recorded" in message and "retook=1" in message
    assert 'heard="Asco. Repulsed."' in message and "leaked=repulsed" in message
    # The second take is the one kept: served from the cache, without a call, and without a check.
    again = ask(server)
    assert again.content == answer.content and len(server.speech.calls) == 2 and len(ear.calls) == 2


@pytest.mark.parametrize("wrong", ["¡F you!", "", "Asco, qué rico está todo esto."],
                         ids=["something else", "nothing at all", "a sentence of its own"])
def test_a_take_that_does_not_say_its_text_is_recorded_again(server, ear, caplog, wrong):
    ear.saying = [wrong, "¡Asco!"]
    with caplog.at_level(logging.INFO, logger=journal.LOGGER):
        assert ask(server).status_code == 200
    assert len(server.speech.calls) == 2
    line = outcome(caplog)
    assert line.levelno == logging.INFO
    assert "result=recorded" in line.getMessage() and "retook=1" in line.getMessage()
    assert ("unheard=" in line.getMessage() or "added=" in line.getMessage()) and "kept_" not in line.getMessage()


def numbered(server, monkeypatch) -> None:
    """Each recording a different length, so the one kept can be told."""
    def speech(row, model, words, **kwargs):
        server.speech.calls.append({"provider": row.id, "model": model, "words": words, **kwargs})
        return wav("a" * len(server.speech.calls)), "audio/wav"

    monkeypatch.setattr("acervo.models.google_tts.speech", speech)


def seconds_of(answer) -> float:
    import soundfile

    return round(soundfile.info(io.BytesIO(answer.content)).duration, 1)


def test_the_last_retake_can_be_the_right_one(server, ear, caplog, monkeypatch):
    numbered(server, monkeypatch)
    ear.saying = ["¡F you!", LEAK, "Asco."]
    with caplog.at_level(logging.INFO, logger=journal.LOGGER):
        answer = ask(server)
    assert seconds_of(answer) == 0.3, "the third recording"
    assert "result=recorded" in outcome(caplog).getMessage() and "retook=2" in outcome(caplog).getMessage()
    styles = [str(call.get("style")) for call in server.speech.calls]
    assert "repulsed" in styles[0] and styles[0] == styles[1], "the first retake is asked with the same direction"
    assert "repulsed" not in styles[2], "the last without it"
    assert "accent_only=1" in outcome(caplog).getMessage()
    assert ask(server).content == answer.content and len(server.speech.calls) == 3, "found again under the direction"


@pytest.mark.parametrize(("heard", "kept"), [
    (["Hmm.", "¡F you!", "Hmm."], 0.2),
    ([LEAK, "¡F you!", "Asco, recoiling."], 0.2),
    ([LEAK, LEAK, LEAK], 0.1),
], ids=["the nearest to its text", "any before one that spoke its direction", "the first of equals"])
def test_a_line_never_said_right_keeps_the_closest_take_and_warns(server, ear, caplog, monkeypatch, heard, kept):
    numbered(server, monkeypatch)
    ear.saying = list(heard)
    with caplog.at_level(logging.INFO, logger=journal.LOGGER):
        answer = ask(server)
    assert answer.status_code == 200, "the check never fails a loop"
    assert len(server.speech.calls) == 3, "and never asks for more"
    assert seconds_of(answer) == kept
    line = outcome(caplog)
    assert line.levelno == logging.WARNING
    assert "result=kept-wrong" in line.getMessage() and "retook=2" in line.getMessage()
    assert "kept_heard=" in line.getMessage()
    assert ask(server).content == answer.content and len(server.speech.calls) == 3, "cached, and not heard again"


def test_a_retake_that_cannot_be_recorded_keeps_the_first_and_says_so(server, ear, caplog, monkeypatch):
    from acervo.models.errors import ProviderUnavailable

    ear.saying = [LEAK]
    original = server.speech

    def speech(row, model, words, **kwargs):
        if len(original.calls) >= 1:
            original.calls.append({"provider": row.id, "model": model, **kwargs})
            raise ProviderUnavailable("rate_limited", "quota", provider_id=row.id, model=model)
        return original(row, model, words, **kwargs)

    monkeypatch.setattr("acervo.models.google_tts.speech", speech)
    with caplog.at_level(logging.INFO, logger=journal.LOGGER):
        answer = ask(server)
    assert answer.status_code == 200, answer.text
    assert answer.content[:4] == b"fLaC"
    line = outcome(caplog)
    assert line.levelno == logging.WARNING
    assert "result=kept-wrong" in line.getMessage() and "retake=refused:" in line.getMessage()
    assert "could not be recorded again" in line.getMessage()
    assert len(original.calls) == 3, "both directed models were asked, and never the plain voice"
    assert ask(server).content == answer.content, "the first take was stored"


def test_a_cached_take_is_not_heard_again(server, ear):
    ask(server)
    ask(server)
    assert len(ear.calls) == 1


def test_a_take_sent_no_direction_is_not_heard(server, ear):
    assert ask(server, direction=None).headers["x-acervo-direction"] == "none"
    assert ear.calls == []


def test_a_check_that_cannot_run_lets_the_take_through_and_says_why(server, ear, caplog):
    ear.failure = RuntimeError("Invalid data found when processing input")
    with caplog.at_level(logging.INFO, logger=journal.LOGGER):
        answer = ask(server)
    assert answer.status_code == 200
    assert len(server.speech.calls) == 1
    line = outcome(caplog)
    assert line.levelno == logging.WARNING
    assert 'result=unchecked check="RuntimeError: Invalid data found when processing input"' in line.getMessage()
    assert ask(server).content == answer.content, "kept, and not checked again"
