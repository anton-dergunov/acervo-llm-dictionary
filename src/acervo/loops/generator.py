"""LexiBeat's loop service with Acervo's voice behind it: the lexibeat container's command, and what
Acervo Desktop serves inside its own process (`acervo.standalone`).

`lexibeat.service.create_service` takes a `backend_factory` — a public entry point of that package —
so the speech a loop is made of runs on the **owner's** chain without the generator holding a
provider credential, a model catalogue, a rate limiter or a cooldown store. It calls home instead,
to `POST /pronunciations/take` for every line and to `POST /loops/write` for a format whose lines a
writer model writes, with a render-scoped token that arrives in the request and lives in the process
and nowhere else (docs/features/loops.md §2.3).

This file is the only place the two projects' vocabularies meet, and it is deliberately thin.
LexiBeat sees a `Backend` and a `Writer`; Acervo sees an authenticated HTTP client. If the balance ever changes —
if it became worth running LiteLLM in here — it is this file that changes and nothing else.

**It imports nothing of Acervo's**, because the container has this one file and no `acervo` package, and
nothing of Acervo imports it but the Mac application's server, since only there is `lexibeat` installed
beside the rest.

There is no startup dependency in either direction. Render requests arrive *from* the server, so the
server is up whenever a call comes home.

**A take refused for a reason that passes is asked for again** (`Patience`). When the owner's
directed voices are out of allowance, busy or unreachable, the take route answers that refusal
rather than reading the line in the plain voice — a loop's line is never in a second speaker
because of a quota — and this file waits and asks again. It is the one place outside Acervo's job
runner that does, and on purpose: the render is on this side, so waiting here holds no job and
no runner thread, and a render failed and started again would re-mix the track and, for a new loop,
write its lines anew. It is not a rate limiter or a cooldown store: it knows no provider, and waits
only for the server's answer to change.
"""

from __future__ import annotations

import io
import logging
import os
import sys
import threading
import time
from typing import Any

import httpx
import numpy as np
import soundfile
import uvicorn

from lexibeat.service import RenderContext, ServiceConfig, create_service
from lexibeat.voice import (
    BackendCapabilities,
    SpeechRequest,
    SynthesisResult,
    delivery_instruction,
    register_secret,
)
from lexibeat.writer import WriteRequest

# How Acervo describes a take on the wire, and what the two answers mean here.
DIRECTED, PLAIN = "directed", "plain"

# One line of a loop, over a chain that may be resting. Generous, because nobody is watching it
# arrive — the job polls an operation — and a take that times out costs the whole render.
TAKE_TIMEOUT = 180.0
# A whole programme's lines in one model call, over a chain that may walk several pairs.
WRITE_TIMEOUT = 300.0

# The take route's three refusals that pass on their own (`services/models.PASSING` there): a
# quota, a busy provider, a dropped connection. Every other refusal is a fact about the request — no
# voice for the language, a rejected key — and fails the render with Acervo's sentence at once.
PASSING = frozenset({"llm_rate_limited", "llm_unavailable", "llm_unreachable"})
# Half a minute usually clears a per-minute allowance (`acervo.models.cooldown`); doubling reaches a
# longer outage without telling the two apart, and a take that went through starts it again from the
# first, since that is an allowance refilling. Past PATIENCE of waiting for one take — the runner's
# own patience for a step — the voices are not having a bad minute, and the render fails saying so.
FIRST_WAIT = 30.0
LONGEST_WAIT = 300.0
PATIENCE = 25 * 60.0


def _capabilities(delivery: str) -> BackendCapabilities:
    """What this backend can do, which depends on which order the owner chose for loops.

    This is the whole of what §2.7's setting buys, and it cannot be guessed from in here — so Acervo
    states it in the request.

    **Directed**: the voice takes a director note, so each repetition is its own note and its own
    model call — three a line, ~72 for a twelve-word loop.

    **Plain**: the voice takes nothing, so one call a line is enough — ~24 calls — and its repetitions
    are that one recording, a little louder or softer. This is also the state a deployment with no
    instruction-following voice lands in.

    `languages=()` means "any": which languages can be spoken is the owner's chain's answer, and a
    table in here would be a second, wrong copy of it.

    **Mixing languages** in one line — a remark in English that quotes the Spanish word — is what an
    instruction-following voice does and a plain one does not, so it follows the same answer. A
    format that needs it renders its plainer fallback on a plain voice, and says so.

    **Two directed takes in flight.** The take route listens to each new directed take before it
    keeps it (about two seconds of Whisper on the NAS), so LexiBeat asks for take N+1 while the
    server checks take N, and the check hides behind the next provider call. A plain voice stays at
    one: nothing it records is checked, and its repetitions all ask for take 0, so two at once could
    both miss the cache and pay twice for one recording. One `httpx.Client` serves both threads.
    """
    if delivery == PLAIN:
        return BackendCapabilities("unsupported", "unsupported", "preset", languages=())
    return BackendCapabilities("instruction", "instruction", "preset", languages=(),
                               mixes_languages=True, in_flight=2)


class Patience:
    """One wait shared by every take of a render in flight.

    Shared, because LexiBeat keeps two directed takes in flight: a refusal on one holds the other
    too, rather than letting it be refused a moment later and the two arrive together again. That
    is all the pacing a render gets, and all it needs — the allowance is the provider's to know, and
    the refusal is how it says so.
    """

    def __init__(self, *, clock=time.monotonic, sleep=time.sleep) -> None:
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._resume_at = 0.0
        self._wait = FIRST_WAIT

    def hold(self) -> float:
        """Wait until the render may ask again. Answers how long this call waited."""
        waited = 0.0
        while True:
            with self._lock:
                delay = self._resume_at - self._clock()
            if delay <= 0:
                return waited
            self._sleep(delay)
            waited += delay

    def refused(self) -> None:
        """A passing refusal: every take waits, longer each time it keeps happening."""
        with self._lock:
            now = self._clock()
            if self._resume_at > now:
                return  # another take was refused in the same breath; one wait covers both
            self._resume_at = now + self._wait
            self._wait = min(self._wait * 2, LONGEST_WAIT)

    def answered(self) -> None:
        with self._lock:
            self._wait = FIRST_WAIT


class AcervoVoice:
    """LexiBeat's `Backend`, satisfied structurally, over one authenticated route."""

    name = "acervo"
    model_id = "acervo:pronunciations/take"
    load_seconds = 0.0

    def __init__(self, base_url: str, token: str, delivery: str) -> None:
        self.capabilities = _capabilities(delivery)
        self.sample_rate = 24_000  # replaced by whatever the answer actually carries
        self._delivery = delivery
        self._url = base_url.rstrip("/") + "/pronunciations/take"
        self._token = token
        self._http = httpx.Client(timeout=TAKE_TIMEOUT)
        self.patience = Patience()

    def synth(self, request: SpeechRequest) -> SynthesisResult:
        started = time.perf_counter()
        # Directed: the *whole* director note, prosody words included, because the model is the only
        # thing varying the repetitions. Plain: nothing, and the same take index every time, so
        # Acervo answers all three repetitions from one cached recording rather than paying for
        # three identical ones. `take` is in Acervo's cache key, which is what makes that work.
        directed = self._delivery != PLAIN
        body = {
            "text": request.text,
            "language": request.language.code,
            "direction": delivery_instruction(request.delivery) if directed else None,
            "take": request.delivery.take if directed else 0,
            # Who says it. Acervo answers a guide line in the owner's guide voice, where one is set.
            "role": request.role,
        }
        waited = 0.0
        while True:
            waited += self.patience.hold()
            answer = self._http.post(
                self._url, json=body, headers={"Authorization": f"Bearer {self._token}"}
            )
            if answer.status_code == 200:
                self.patience.answered()
                break
            if _code(answer) not in PASSING or waited >= PATIENCE:
                break
            self.patience.refused()
        if answer.status_code != 200:
            # Acervo's own message, which already names what the owner can do about it — a chain with
            # no voice for this language, an exhausted allowance, a rotated key. Re-wording it here
            # would only lose that.
            raise RuntimeError(
                f"Acervo refused a take ({answer.status_code}): {_message(answer)}"
            )

        audio, rate = soundfile.read(io.BytesIO(answer.content), dtype="float32", always_2d=True)
        return SynthesisResult(
            np.asarray(audio, dtype=np.float32).mean(axis=1),
            int(rate),
            time.perf_counter() - started,
            {
                "provider": answer.headers.get("x-acervo-provider", ""),
                "model": answer.headers.get("x-acervo-model", ""),
                "voice": answer.headers.get("x-acervo-voice", ""),
                # `sent`, `dropped` or `none`. Recorded rather than acted on: what to do about a
                # dropped direction was decided when the capabilities were declared.
                "direction": answer.headers.get("x-acervo-direction", ""),
                "delivery": self._delivery,
            },
            "instruction-rate" if directed else "natural",
        )

    def close(self) -> None:
        self._http.close()


class AcervoWriter:
    """LexiBeat's `Writer`, satisfied structurally, over `POST /loops/write`.

    One call per render, for a format whose lines a model writes. The owner's text chain answers —
    its rate limits, its cooldowns, its call log — and the generator reads the text itself.
    """

    def __init__(self, base_url: str, token: str) -> None:
        self._url = base_url.rstrip("/") + "/loops/write"
        self._token = token

    def write(self, request: WriteRequest) -> str:
        with httpx.Client(timeout=WRITE_TIMEOUT) as http:
            answer = http.post(self._url, json={"prompt": request.prompt, "purpose": request.purpose},
                               headers={"Authorization": f"Bearer {self._token}"})
        if answer.status_code != 200:
            # Acervo's own sentence — which provider refused, and why — kept whole for the job.
            raise RuntimeError(f"Acervo could not write the lines ({answer.status_code}): "
                               f"{_message(answer)}")
        body = answer.json()
        data = body.get("data") if isinstance(body, dict) else None
        return str((data or {}).get("text") or "")


def _code(answer: httpx.Response) -> str:
    """The code of Acervo's error shape, or empty for anything else."""
    try:
        body = answer.json()
    except ValueError:
        return ""
    error = body.get("error") if isinstance(body, dict) else None
    return str(error.get("code") or "") if isinstance(error, dict) else ""


def _message(answer: httpx.Response) -> str:
    """Acervo's error shape is `{"error": {"code", "message"}}`; anything else is said as it came."""
    try:
        body = answer.json()
    except ValueError:
        return answer.text[:300]
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict) and error.get("message"):
        return str(error["message"])
    return answer.text[:300]


def create(acervo: str, config: ServiceConfig) -> Any:
    """The generator, calling home to the Acervo server whose API is at `acervo`."""
    return create_service(
        config=config,
        backend_factory=lambda context: voice_for(acervo, context),
        writer_factory=lambda context: writer_for(acervo, context),
    )


def voice_for(acervo: str, context: RenderContext) -> AcervoVoice:
    """One voice per render, built around the credential that came with it."""
    if not context.credentials:
        raise RuntimeError(
            "This render carried no speech token. Acervo mints one per render and sends it as "
            "`speech.token`; without it there is no way to ask for a voice."
        )
    # So a token can never reach a provider error message, a log line or a traceback.
    register_secret(context.credentials)
    return AcervoVoice(acervo, context.credentials, _delivery_of(context))


def writer_for(acervo: str, context: RenderContext) -> AcervoWriter:
    """One writer per render, around the same credential as its voice."""
    if not context.credentials:
        raise RuntimeError("A render that needs its lines written came with nowhere to ask.")
    register_secret(context.credentials)
    return AcervoWriter(acervo, context.credentials)


def _delivery_of(context: RenderContext) -> str:
    """Which order the owner chose for loops, as Acervo resolved it and sent it.

    It rides on the request because it cannot be found out from in here: this side holds no
    settings, no catalogue and no credential, and the answer is the owner's rather than the
    deployment's. It arrives as `speech.delivery` and reaches the factory untouched.

    Anything other than `plain` is `directed`, which is the better-sounding answer and therefore the
    right one for a hand-run `curl` that says nothing.
    """
    wanted = context.delivery or DIRECTED
    return PLAIN if str(wanted).lower() == PLAIN else DIRECTED


def _quiet_health_probe(record: logging.LogRecord) -> bool:
    """Drop the container's own healthcheck from the access log when it answers 200.

    `acervo.access_log` does this for the server and the corpus; this image carries no `acervo`
    package, so the same rule is written out here. uvicorn's access record is (client, method, path
    with query string, HTTP version, status).
    """
    args = record.args
    return not (isinstance(args, tuple) and len(args) >= 5
                and args[2] == "/api/v1/health" and args[4] == 200)


def main() -> None:
    acervo = os.environ.get("ACERVO_API_URL", "").strip()
    if not acervo:
        raise SystemExit("ACERVO_API_URL is not set, so there is nowhere to ask for a voice. "
                         "It should point at the server's own API on the compose network.")
    host = os.environ.get("LEXIBEAT_SERVICE_HOST", "0.0.0.0")  # noqa: S104 — the container's own port
    port = int(os.environ.get("LEXIBEAT_SERVICE_PORT", "8000"))
    print(f"lexibeat: takes come from {acervo}", file=sys.stderr, flush=True)
    server = uvicorn.Config(create(acervo, ServiceConfig.from_environment()), host=host, port=port, log_level="info")
    logging.getLogger("uvicorn.access").addFilter(_quiet_health_probe)
    uvicorn.Server(server).run()


if __name__ == "__main__":
    main()
