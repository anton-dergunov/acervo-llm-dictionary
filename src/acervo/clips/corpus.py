"""The narrow client against the spoken-usage corpus, and the only place its wire shape is read.

The corpus is a **separate repository and a separate service** (`docs/features/spoken-clips.md`
§2.2): Acervo does not hold it, does not import `speech_retrieval` and never opens its database. It
talks to one pinned `/api/v1` contract over HTTP, and the version it talks to is
`deploy/acervo/speech/pin.json`.

Written by hand rather than taken from the wheel, deliberately. Installing that package to reach it
would drag FastAPI, uvicorn, yt-dlp and simplemma into Acervo's image to make four GET requests, and
it would put the service *inside* the process the whole design keeps it outside of.

This module stands alone the way `models/cloudflare.py` does: no `acervo.settings`, no
`acervo.errors`, no graph. It speaks its own refusals and `services/clips.py` translates them, for
the same reason `acervo.models` decides *what kind of thing* went wrong while `services/models.py`
decides what Acervo's wire calls it.

**Everything the corpus says is turned into a `Candidate` here and nowhere else.** A raw response
dict must not escape this module — that is the rule `dictionary.ts` lives by for the artifact format,
and it is what makes a pinned-version bump one file to read rather than a search.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable
from urllib.parse import quote

import httpx

TIMEOUT_SECONDS = 20.0

REQUEST_ID_HEADER = "X-Request-ID"

# The API caps at 50 and defaults to 20. Twenty is what `spoken-clips.md` §2.7 fixes as the bounded
# candidate set: with ten, the model chose worse (`experiments/clip-selection/`).
CANDIDATE_LIMIT = 20


class CorpusError(Exception):
    """Something the corpus did that was not an answer.

    `reason` is this package's own vocabulary, not Acervo's wire codes:

    - `unreachable` — nobody there: a refused or dropped connection.
    - `slow` — connected, and no answer within the bound. The service is there and may answer next time.
    - `unavailable` — a 5xx, or a service that is not ready.
    - `rejected` — a **400**: a query this corpus will never accept, whatever happens next. Over
      five tokens, or a language it does not know. Not a failure, and the caller marks the word
      searched rather than leaving it for a sweep that would ask the same question forever.
    - `missing` — a passage asked for by its id that the corpus no longer holds.
    - `refused` — anything else terminal.
    """

    def __init__(self, reason: str, detail: str = "", status: int | None = None,
                 code: str = "") -> None:
        super().__init__(detail or reason)
        self.status = status
        # The corpus's own word for a refusal, where one status has several meanings.
        self.code = code
        self.reason = reason
        self.detail = detail


@dataclass(frozen=True)
class Candidate:
    """One segment the corpus offers, in the only shape the rest of Acervo sees.

    `matched_surface` is the corpus's `match.text`, which it guarantees occurs verbatim in
    `sentence` at `[char_start:char_end]`. That guarantee is what lets `Example.matchedForm` hold
    it — the invariant is verbatim, untrimmed and un-normalised — and the selector re-checks it
    anyway rather than trusting a promise across a service boundary.
    """

    segment_id: str
    sentence: str
    matched_surface: str
    char_start: int
    char_end: int
    clip_start: float
    clip_end: float
    video_url: str
    video_title: str
    channel: str
    caption_kind: str
    speech_style: tuple[str, ...]
    varieties: tuple[str, ...]
    boundary_reason: str
    rank: int
    # What is said just before and just after, about 25 words each way. It is not part of the clip:
    # it is there so that the model can tell what the passage lacks on its own.
    context_before: str = ""
    context_after: str = ""

    @property
    def start_second(self) -> int:
        """The stored start. Floored, because a clip must begin at or before the speech does."""
        return max(0, math.floor(self.clip_start))

    @property
    def end_second(self) -> int:
        """The stored end. Ceiled, for the same reason, and always after the start."""
        return max(self.start_second + 1, math.ceil(self.clip_end))


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _strings(value: Any) -> tuple[str, ...]:
    return tuple(_text(one) for one in value if _text(one)) if isinstance(value, list) else ()


def _around(context: Any) -> str:
    """The text beside a passage. Nothing where a video begins or ends."""
    return _text(context.get("text")) if isinstance(context, dict) else ""


def _candidate(row: Any) -> Candidate | None:
    """One result row, or nothing if it is missing what a clip cannot do without."""
    if not isinstance(row, dict):
        return None
    match = row.get("match") if isinstance(row.get("match"), dict) else {}
    video = row.get("video") if isinstance(row.get("video"), dict) else {}
    boundary = row.get("boundary") if isinstance(row.get("boundary"), dict) else {}
    segment_id, sentence, url = _text(row.get("segment_id")), _text(row.get("sentence")), _text(video.get("url"))
    # `videoRef` is what every clip field hangs on, so a row without one is not a candidate at all.
    if not (segment_id and sentence and url):
        return None
    return Candidate(
        segment_id=segment_id,
        sentence=sentence,
        matched_surface=_text(match.get("text")),
        char_start=int(match.get("char_start") or 0),
        char_end=int(match.get("char_end") or 0),
        clip_start=float(row.get("clip_start") or 0.0),
        clip_end=float(row.get("clip_end") or 0.0),
        video_url=url,
        video_title=_text(video.get("title")),
        channel=_text(video.get("channel")),
        caption_kind=_text(video.get("caption_kind")),
        speech_style=_strings(video.get("speech_style")),
        varieties=_strings(video.get("varieties")),
        boundary_reason=_text(boundary.get("reason")),
        rank=int(row.get("rank") or 0),
        context_before=_around(row.get("context_before")),
        context_after=_around(row.get("context_after")),
    )


def _unique(rows: Iterable[Candidate]) -> tuple[Candidate, ...]:
    """One entry per segment, keeping the best rank.

    The corpus answers per *occurrence*, so a sentence saying the word twice arrives twice. Offering
    the same sentence to the model twice spends candidate budget on nothing and invites it to pick
    the one the request did not index.
    """
    best: dict[str, Candidate] = {}
    for row in rows:
        held = best.get(row.segment_id)
        if held is None or row.rank < held.rank:
            best[row.segment_id] = row
    return tuple(sorted(best.values(), key=lambda row: (row.rank, row.segment_id)))


@dataclass(frozen=True)
class Operation:
    """An update or rebuild the corpus is running, as far as Acervo needs to know it."""

    id: str
    status: str
    successful: bool | None
    error: str | None
    #: YouTube refused requests, so the update stopped early.
    refused: bool = False
    #: New videos it added.
    downloaded: int = 0

    @property
    def finished(self) -> bool:
        return self.status not in ("queued", "running")


@dataclass(frozen=True)
class UpdateLanguage:
    language: str
    downloaded: int
    #: `target`, `limit`, `exhausted`, `failed`, `refused`, or nothing for an update that did not say.
    stopped: str | None


@dataclass(frozen=True)
class Update:
    """What one update of the past year brought."""

    completed_at: str
    status: str
    downloaded: int
    #: Usable videos in all languages after it, where that was counted.
    videos: int | None
    refused: bool
    languages: tuple[UpdateLanguage, ...]
    error: str | None


@dataclass(frozen=True)
class Updates:
    """The past year's updates, newest first, and the numbers the service uses when given none."""

    target_videos: int
    acquisition_limit: int
    updates: tuple[Update, ...]


class Corpus:
    """Read routes, the operator's update route, and no retries.

    No retries for `client.py`'s reason: a caller that wants them owns them, and a retry layer here
    would change how a job behaves without changing a line of the job.
    """

    def __init__(self, base_url: str, *, timeout: float = TIMEOUT_SECONDS,
                 http: httpx.Client | None = None, operator_token: str = "",
                 request_id: str = "") -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        # The seam `AcervoClient` uses, and how the fake corpus is injected in tests.
        self._http = http
        # Sent only on the operator routes. It never leaves this process.
        self._operator_token = operator_token
        # Whose work this is, as the caller's own logs name it. The corpus logs under it and says
        # it back in an error, so a refusal there can be matched to the search that caused it.
        self._request_id = request_id

    def _get(self, path: str, params: dict[str, Any] | None = None, *,
             operator: bool = False) -> Any:
        return self._send("GET", path, params=params, operator=operator)

    def _send(self, method: str, path: str, *, params: dict[str, Any] | None = None,
              body: Any = None, operator: bool = False) -> Any:
        url = f"{self.base_url}{path}"
        headers = {
            **({"Authorization": f"Bearer {self._operator_token}"} if operator else {}),
            **({REQUEST_ID_HEADER: self._request_id} if self._request_id else {}),
        }
        try:
            if method == "GET":
                sender = self._http.get if self._http is not None else httpx.get
                response = sender(url, params=params, timeout=self.timeout,
                                  **({"headers": headers} if headers else {}))
            else:
                sender = self._http.post if self._http is not None else httpx.post
                response = sender(url, json=body, timeout=self.timeout,
                                  **({"headers": headers} if headers else {}))
        except httpx.ReadTimeout as error:
            raise CorpusError("slow", str(error)) from None
        except httpx.HTTPError as error:
            raise CorpusError("unreachable", str(error)) from None

        if response.status_code == 400:
            raise CorpusError("rejected", _message(response))
        if response.status_code == 503:
            raise CorpusError("unavailable", _message(response))
        if response.status_code >= 500:
            raise CorpusError("unavailable", f"The corpus answered with status {response.status_code}.")
        if response.status_code >= 400:
            raise CorpusError("refused", _message(response), response.status_code, _code(response))
        try:
            return response.json()
        except ValueError:
            raise CorpusError("refused", "The corpus did not answer with JSON.") from None

    def status(self) -> dict[str, Any]:
        """What the corpus holds. `ready` is false until an index exists, and that is a 200.

        `indexed_languages` is the one field a caller must read before searching: a language the
        corpus does not index yet may be indexed later, so a word in one has not been *consulted*
        and must not be marked as though it had.

        `translation` is about the *player's* target text, not the article's — a different surface
        with a different owner (`docs/features/spoken-clips.md` §2.13). It is carried because it is
        the one thing about this service that can be switched off without anything saying so: the
        player renders one grey sentence whether no provider is configured, the chain has no
        credential here, or a model answered badly, and there was nowhere to read which. The service
        cannot name the model that answers: it asks Acervo, which walks the owner's own models.
        """
        payload = self._get("/status")
        if not isinstance(payload, dict):
            raise CorpusError("refused", "The corpus did not describe itself.")
        translation = payload.get("translation")
        translation = translation if isinstance(translation, dict) else {}
        return {
            "ready": bool(payload.get("ready")),
            "builtAt": _text(payload.get("built_at")) or None,
            "indexedLanguages": _strings(payload.get("indexed_languages")),
            "videos": int(payload.get("videos") or 0),
            "segments": int(payload.get("segments") or 0),
            # The languages an update adds to, which are those with a channel switched on.
            "languages": [
                {"language": _text(row.get("source_language")), "videos": int(row.get("videos") or 0)}
                for row in payload.get("languages") or []
                if isinstance(row, dict) and row.get("enabled")
            ],
            "translation": {"available": bool(translation.get("provider_available"))},
        }

    def search(self, language: str, query: str, *, limit: int = CANDIDATE_LIMIT,
               variety: str | None = None) -> tuple[Candidate, ...]:
        """The bounded candidate set for one word.

        `match_mode=auto` unions surface and contiguous lemma matches, which is why the lemma is
        the right query: `estar podrido de` retrieves `estoy podrido de`. `order=ranked` is the
        corpus's own quality order — the model is the last gate, not the retrieval mechanism.

        `variety` (`es-MX`) puts that country's speakers before everybody else and leaves nobody out.
        It must name a country: the corpus answers 400 to `es-419`, which would read as a query it
        can never serve.
        """
        payload = self._get(
            "/search",
            {"language": language, "q": query, "match_mode": "auto", "order": "ranked",
             "limit": max(1, min(int(limit), 50)), **({"variety": variety} if variety else {})},
        )
        if not isinstance(payload, dict):
            raise CorpusError("refused", "The corpus did not answer with a search result.")
        rows = payload.get("results")
        if not isinstance(rows, list):
            return ()
        found = (_candidate(row) for row in rows)
        return _unique(row for row in found if row is not None)

    def clip(self, segment_id: str) -> Candidate:
        """One passage by its id, for a clip the owner chose from a search of their own.

        It carries no matched form: only a search knows what was searched for, so the caller supplies
        the form and checks it against the sentence.
        """
        try:
            payload = self._get(f"/clips/{quote(segment_id, safe='')}")
        except CorpusError as error:
            if error.status == 404:
                raise CorpusError("missing", error.detail, error.status) from None
            raise
        return self._passage(payload)

    def clip_at(self, video_url: str, start: float, end: float, text: str) -> Candidate:
        """A stored clip whose id the corpus no longer knows, by its place in the video and its text."""
        try:
            payload = self._get("/clips", {"video_url": video_url, "start": start, "end": end,
                                           "text": text})
        except CorpusError as error:
            # Only its own word for this counts: a corpus too old to have the route also answers 404,
            # and that says nothing about the clip.
            if error.code == "clip_not_found":
                raise CorpusError("missing", error.detail, error.status, error.code) from None
            raise
        return self._passage(payload)

    @staticmethod
    def _passage(payload: Any) -> Candidate:
        # The same passage a search answers with, except that its text is under another name here.
        found = _candidate({**payload, "sentence": payload.get("source_text")}
                           if isinstance(payload, dict) else None)
        if found is None:
            raise CorpusError("refused", "The corpus did not answer with a passage.")
        return found

    # ── the operator's routes ─────────────────────────────────────────────────

    def start_update(self, *, target_videos: int | None = None,
                     acquisition_limit: int | None = None) -> Operation:
        """Ask the corpus to fetch what its enabled channels have new, and rebuild its index.

        One runs at a time on that side: asking while one is active answers with the active one, so
        a nightly run and an Update now follow the same operation rather than starting two. A number
        left out is the service's own.
        """
        numbers = {"target_videos": target_videos, "acquisition_limit": acquisition_limit}
        payload = self._send(
            "POST", "/corpus/operations",
            body={"operation": "update", **{k: v for k, v in numbers.items() if v is not None}},
            operator=True,
        )
        return _operation(payload)

    def operation(self, operation_id: str) -> Operation:
        return _operation(self._get(f"/corpus/operations/{operation_id}", operator=True))

    def updates(self) -> Updates:
        """What each update of the past year brought."""
        payload = self._get("/corpus/updates", operator=True)
        if not isinstance(payload, dict) or not isinstance(payload.get("updates"), list):
            raise CorpusError("refused", "The corpus did not list its updates.")
        return Updates(
            target_videos=int(payload.get("target_videos") or 0),
            acquisition_limit=int(payload.get("acquisition_limit") or 0),
            updates=tuple(_update(row) for row in payload["updates"]
                          if isinstance(row, dict) and _text(row.get("completed_at"))),
        )


def _update(row: dict[str, Any]) -> Update:
    videos = row.get("videos")
    return Update(
        completed_at=_text(row.get("completed_at")),
        status=_text(row.get("status")) or "failed",
        downloaded=int(row.get("downloaded") or 0),
        videos=videos if isinstance(videos, int) else None,
        refused=bool(row.get("refused")),
        languages=tuple(
            UpdateLanguage(_text(one.get("source_language")), int(one.get("downloaded") or 0),
                           _text(one.get("stopped")) or None)
            for one in row.get("languages") or [] if isinstance(one, dict)
        ),
        error=_text(row.get("error")) or None,
    )


def _operation(payload: Any) -> Operation:
    if not isinstance(payload, dict) or not _text(payload.get("operation_id")):
        raise CorpusError("refused", "The corpus did not describe the operation.")
    successful = payload.get("successful")
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    return Operation(
        id=_text(payload.get("operation_id")),
        status=_text(payload.get("status")) or "failed",
        successful=successful if isinstance(successful, bool) else None,
        error=_text(payload.get("error")) or None,
        refused=any(isinstance(one, dict) and one.get("stopped") == "refused"
                    for one in summary.get("languages") or []),
        downloaded=int(summary.get("downloaded") or 0),
    )


def _message(response: httpx.Response) -> str:
    """The corpus's own error message, which is `{"error": {"code", "message"}}`."""
    return _error(response, "message")


def _code(response: httpx.Response) -> str:
    return _error(response, "code")


def _error(response: httpx.Response, name: str) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    error = body.get("error") if isinstance(body, dict) else None
    return _text(error.get(name)) if isinstance(error, dict) else ""
