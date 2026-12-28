"""`acervo/loops/generator.py`, as the lexibeat container runs it: a take refused for a reason that passes is asked for again.

The take route answers a refusal that passes on its own — the directed voices out of allowance,
busy or unreachable — rather than reading the line in the plain voice, and the adapter waits and
asks again (docs/features/loops.md §2.3). LexiBeat itself is not in this virtualenv, so the three
names it takes from it are stood in for; everything under test is the adapter's own.
"""

from __future__ import annotations

import importlib.util
import io
import sys
import threading
import types
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import numpy as np
import pytest
import soundfile

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass
class Delivery:
    take: int = 0


@dataclass
class Language:
    code: str = "es"


@dataclass
class Request:
    text: str = "asco"
    language: Language = field(default_factory=Language)
    delivery: Delivery = field(default_factory=Delivery)
    role: str = "native"


def _stub_lexibeat(monkeypatch) -> None:
    package = types.ModuleType("lexibeat")
    service = types.ModuleType("lexibeat.service")
    service.RenderContext = object
    service.ServiceConfig = object
    service.create_service = lambda **_: None
    voice = types.ModuleType("lexibeat.voice")
    voice.BackendCapabilities = lambda *args, **kwargs: (args, kwargs)
    voice.SpeechRequest = Request
    voice.SynthesisResult = lambda *args: args
    voice.delivery_instruction = lambda delivery: f"take {delivery.take}, warmly"
    voice.register_secret = lambda secret: None
    writer = types.ModuleType("lexibeat.writer")
    writer.WriteRequest = object
    for name, module in {"lexibeat": package, "lexibeat.service": service,
                         "lexibeat.voice": voice, "lexibeat.writer": writer}.items():
        monkeypatch.setitem(sys.modules, name, module)


@pytest.fixture
def serve(monkeypatch):
    _stub_lexibeat(monkeypatch)
    spec = importlib.util.spec_from_file_location(
        "lexibeat_serve_under_test", REPO_ROOT / "src/acervo/loops/generator.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def flac() -> bytes:
    buffer = io.BytesIO()
    soundfile.write(buffer, np.zeros(2_400, dtype=np.float32), 24_000, format="FLAC")
    return buffer.getvalue()


def refused(code: str, status: int = 503) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": f"The speech model said {code}."}})


class Time:
    """A clock that moves only when the adapter sleeps."""

    def __init__(self) -> None:
        self.now = 1_000.0
        self.slept: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(round(seconds, 3))
        self.now += seconds


def voice(serve, answers, time: Time):
    """A directed voice whose route answers from `answers` in turn."""
    asked: list[dict] = []
    queue = list(answers)

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        return queue.pop(0) if queue else httpx.Response(200, content=flac())

    built = serve.AcervoVoice("http://server:8000/api/acervo/v1", "a-render-token", "directed")
    built._http = httpx.Client(transport=httpx.MockTransport(handler))
    built.patience = serve.Patience(clock=time.clock, sleep=time.sleep)
    built.asked = asked
    return built


@pytest.mark.parametrize("code", ["llm_rate_limited", "llm_unavailable", "llm_unreachable"])
def test_a_take_refused_for_a_reason_that_passes_is_asked_for_again(serve, code):
    time = Time()
    directed = voice(serve, [refused(code)], time)
    result = directed.synth(Request())
    assert len(directed.asked) == 2
    assert time.slept == [serve.FIRST_WAIT]
    assert result[1] == 24_000


@pytest.mark.parametrize(("code", "status"), [("no_voice_for_language", 422), ("unauthorized", 401),
                                              ("llm_configuration", 503)])
def test_a_refusal_that_waiting_cannot_change_fails_the_render_at_once(serve, code, status):
    time = Time()
    directed = voice(serve, [refused(code, status)], time)
    with pytest.raises(RuntimeError, match=rf"Acervo refused a take \({status}\): The speech model said {code}"):
        directed.synth(Request())
    assert len(directed.asked) == 1 and time.slept == []


def test_the_wait_doubles_while_refusals_go_on_and_starts_again_after_a_take_goes_through(serve):
    time = Time()
    directed = voice(serve, [refused("llm_rate_limited")] * 3, time)
    directed.synth(Request())
    assert time.slept == [30.0, 60.0, 120.0]

    time.slept.clear()
    later = voice(serve, [refused("llm_rate_limited")], time)
    later.patience = directed.patience  # the same render's next line
    later.synth(Request())
    assert time.slept == [30.0], "a take that went through is an allowance refilling"


def test_the_wait_is_never_longer_than_five_minutes(serve):
    time = Time()
    directed = voice(serve, [refused("llm_rate_limited")] * 6, time)
    directed.synth(Request())
    assert max(time.slept) == serve.LONGEST_WAIT


def test_past_its_patience_a_take_fails_the_render_with_acervos_sentence(serve):
    time = Time()
    directed = voice(serve, [refused("llm_rate_limited")] * 100, time)
    with pytest.raises(RuntimeError, match=r"Acervo refused a take \(503\): The speech model said llm_rate_limited"):
        directed.synth(Request())
    assert sum(time.slept) >= serve.PATIENCE
    assert sum(time.slept) < serve.PATIENCE + serve.LONGEST_WAIT + 1


def test_both_takes_in_flight_wait_out_one_refusal_together(serve):
    """A refusal on one take holds the other rather than letting it be refused a moment later."""
    lock = threading.Lock()
    clock = {"now": 0.0}
    slept: list[tuple[str, float]] = []

    def now() -> float:
        with lock:
            return clock["now"]

    def sleep(seconds: float) -> None:
        with lock:
            slept.append((threading.current_thread().name, seconds))
            clock["now"] += seconds

    patience = serve.Patience(clock=now, sleep=sleep)
    patience.refused()
    patience.refused()  # the second take, refused in the same breath: one wait covers both
    threads = [threading.Thread(target=patience.hold, name=f"take{index}") for index in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert clock["now"] >= serve.FIRST_WAIT
    assert all(seconds <= serve.FIRST_WAIT for _, seconds in slept)
    # The next refusal doubles: the second take in the same breath did not count as one of its own.
    patience.refused()
    assert patience.hold() == pytest.approx(2 * serve.FIRST_WAIT)
