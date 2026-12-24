"""Where Japanese words' pitch falls, for the line over a word on its page (`docs/features/articles.md`,
"Readings").

One read, asked in batches after a pull and for a word being looked at, and kept on the device
(`web/src/accentStore.ts`). A POST only because two hundred words do not fit an address. A word with
no accent here is ordinary (a phrase, a name, a spelling said two ways), so it is answered with null
and writes nothing.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from acervo.api.auth import owner_id
from acervo.api.errors import data
from acervo.api.payload import json_body
from acervo.errors import ApiError
from acervo.services import accents

router = APIRouter()

MOST = 200


def _word(value: object) -> accents.Word:
    if not isinstance(value, dict) or not isinstance(value.get("headword"), str) or not value["headword"].strip():
        raise ApiError(400, "words_required", "Each word needs its headword.")
    text = {field: value.get(field) if isinstance(value.get(field), str) else None for field in ("reading", "pos")}
    return accents.Word(value["headword"], **text)


@router.post("/accents")
async def pitch_accents(request: Request) -> JSONResponse:
    owner_id(request)
    asked = (await json_body(request)).get("words")
    if not isinstance(asked, list) or not asked:
        raise ApiError(400, "words_required", "Ask for at least one word.")
    if len(asked) > MOST:
        raise ApiError(400, "too_many_words", f"Ask for at most {MOST} words at a time.", noted={"asked": len(asked)})
    words = [_word(one) for one in asked]

    directory = Path(request.app.state.settings.accents_path)
    dataset = accents.dataset(directory)
    if dataset is None:
        raise ApiError(503, "accents_unavailable",
                       "This server holds no pitch accents. They are fetched when the server image is built, "
                       "so a deploy that rebuilds the image brings them.", noted={"directory": str(directory)})
    try:
        found = await run_in_threadpool(accents.read, directory, words)
    except sqlite3.Error as error:
        raise ApiError(503, "accents_unavailable", "This server's pitch accents cannot be read.",
                       noted={"directory": str(directory), "reason": str(error)}) from error
    return data({"dataset": dataset, "accents": found})
