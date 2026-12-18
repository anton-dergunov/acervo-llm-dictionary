"""Importing a bundle in one go (`services/bundle_import`, `docs/features/export.md`, "Import").

- `PUT /imports` takes the bundle's zip as the raw body, streamed to a file beside the media rather
  than held, and answers the import's id. One upload waits per owner; a new one replaces it.
- `POST /imports/{id}` takes the plan the device built from the bundle — every word as a parsed draft,
  every file by its path in the zip — and writes it all in one transaction, removing the upload
  however that ends. It answers how much was written; the device then pulls.
- `POST /imports` is the same for a plan that names no file, such as a single word file.

Two requests rather than one multipart body: the zip is the file the person picked, sent as it is,
and the plan is JSON, so neither has to be wrapped in the other.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from acervo import activity
from acervo.api.auth import owner_id
from acervo.api.errors import data
from acervo.api.payload import file_body, json_body
from acervo.repository import graph
from acervo.services import bundle_import

router = APIRouter()


@router.put("/imports")
async def upload(request: Request) -> JSONResponse:
    owner = owner_id(request)
    settings = request.app.state.settings
    started = time.monotonic()
    import_id, path = await run_in_threadpool(bundle_import.waiting_file, settings, owner)
    try:
        size = await file_body(request, path, bundle_import.BUNDLE_LIMIT)
    except BaseException:
        await run_in_threadpool(bundle_import.discard, settings, owner, import_id)
        raise
    activity.note("bundle received", import_id=import_id, bytes=size,
                  seconds=round(time.monotonic() - started, 2))
    return data({"importId": import_id}, status=201)


@router.post("/imports/{import_id}")
async def apply_upload(import_id: str, request: Request) -> JSONResponse:
    return await _apply(request, import_id)


@router.post("/imports")
async def apply_plan(request: Request) -> JSONResponse:
    return await _apply(request, None)


async def _apply(request: Request, import_id: str | None) -> JSONResponse:
    owner = owner_id(request)
    plan: dict[str, Any] = await json_body(request)
    graph.require_schema_version(plan.get("schemaVersion"))
    device = graph.require_device(plan.get("deviceId"))
    return data(await run_in_threadpool(
        bundle_import.apply, request.app.state.settings, owner, device, import_id, plan
    ))
