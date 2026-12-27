"""The meaning map of one vocabulary (docs/features/meaning-map.md).

`?have=` is the `version` the device already holds — the fingerprint and whether the regions are
named — and a map still current answers `{"current": true}` alone. A plain `def`, so the drawing — seconds
when the vocabulary changed, nothing when it did not — runs in the threadpool and never on the event loop.

Two things are left to jobs, whose completion on `/events` is how a device knows to ask again. A freshly
drawn map with regions queues `map.name`. A map whose model stopped partway, its allowance spent, queues
`map.draw`; with no earlier map to show, the answer is `{"drawing": true, "read", "senses"}`.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from acervo.api.auth import owner_id
from acervo.api.errors import data
from acervo.repository import jobs
from acervo.services import meaning

router = APIRouter()


@router.get("/map/{vocabulary}")
def read_map(request: Request, vocabulary: str) -> JSONResponse:
    owner = owner_id(request)
    settings = request.app.state.settings
    waiting = jobs.open_for(owner, "map.draw", vocabulary)
    answer, follow = meaning.current_map(
        settings, owner, vocabulary, have=request.query_params.get("have") or None,
        waiting_for=waiting["input"].get("model") if waiting else None,
    )
    if follow == "name":
        jobs.enqueue(owner, "map.name", trigger="manual", subject_kind="vocabulary", subject_id=vocabulary,
                     input={"fingerprint": answer["fingerprint"]})
    elif follow == "draw":
        jobs.enqueue(owner, "map.draw", trigger="manual", subject_kind="vocabulary", subject_id=vocabulary,
                     input={"model": meaning.model_name(settings, owner)})
    return data(answer)
