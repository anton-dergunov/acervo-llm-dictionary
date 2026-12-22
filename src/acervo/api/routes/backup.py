"""Settings ▸ Data ▸ Back up to git: the repository, its token, and how the last run went.

Back up now is `POST /jobs` with kind `backup`, like every other job a person asks for. The token is
never sent back: only its first and last four characters.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from acervo.api.auth import owner_id
from acervo.api.errors import data
from acervo.api.payload import json_body
from acervo.services import backup

router = APIRouter()


@router.get("/backup")
def read(request: Request) -> JSONResponse:
    return data(backup.view(request.app.state.settings, owner_id(request)))


@router.put("/backup")
async def write(request: Request) -> JSONResponse:
    """Check the address and token against the repository, then keep them. An absent token keeps
    the one already kept, so the address can be changed without pasting it again."""
    owner = owner_id(request)
    body = await json_body(request)
    settings = request.app.state.settings
    await run_in_threadpool(backup.configure, settings, owner, body.get("remote"), body.get("token"))
    return data(backup.view(settings, owner))


@router.delete("/backup")
async def remove(request: Request) -> JSONResponse:
    owner = owner_id(request)
    settings = request.app.state.settings
    await run_in_threadpool(backup.forget, settings, owner)
    return data(backup.view(settings, owner))
