"""Making a loop, and reading what the generator can be asked for.

- `POST /loops` writes the loop and its words and queues the render. It takes **word ids**, never a
  query: the interface sampled them from the scope on screen and the server does not re-derive that
  scope. Choosing words by hand is therefore the same route with a different list, and no server
  change at all.
- `POST /loops/{id}/music` renders a loop again with other music: a family, a seed, or both (a
  favourite). It queues the same `loop` job with those as its input and leaves the row alone, so the
  loop goes on describing the track it holds until the new one lands and replaces it.
- `DELETE /loops/{id}` tombstones the loop and its words and unlinks the track. It is a route
  rather than an ordinary client write for the reason the image routes are: a track is megabytes,
  nothing else would ever remove it, and the row and the file have to be written by the same party.
- `GET /loops/schema` is an **allow-listed passthrough**, and one route rather than a prefix: each is
  written out, so a route the generator grows never silently becomes an Acervo route, and no path a
  client sends is concatenated into a URL. That is the rule `api/routes/speech.py` already lives by.
  It adds the two things only Acervo knows: whether a writing model is set up, and whether the loop
  voice can mix languages.
- `POST /loops/write` is the generator's writer calling home, with its render's token, for a format
  that takes its lines from a model. It answers the owner's text chain's text, and nothing else.
- `GET /loops/samples/{name}` is one music style's sample, by the name `GET /loops/schema` gave it;
  `POST /loops/samples/{family}` makes one now, for a tap that got there before the warming job, and
  answers its name. A sample is a cache beside the database, never media, so it has its own route.
- `DELETE /beds/{id}` lets go of a kept bed and unlinks its music, for `DELETE /loops/{id}`'s reason.
- `POST /loops/import` puts back a finished loop a bundle carried — rows, track and script together,
  and no job and no call to the generator (`services/loop_import`). One request per loop, so a loop
  arrives whole or not at all; the track rides in the JSON as base64, as a story's files do.
- `GET /loops/{id}/script` answers what the writer wrote for a loop, for an export to carry: the
  script is server-only (`repository/loop_scripts`), and without it New music on the imported loop
  would ask the writer for other lines.
- `PUT /loops/{id}/script` stores a script corrected by hand, so the next `POST /loops/{id}/music`
  (the loop's own style and seed, for the same music) says the corrected lines. Acervo does not
  judge the script: the generator does, when it renders, and refuses one it cannot use with its
  sentence rather than writing new lines. No interface sends it yet: the starters' corrections do
  (`scripts/starter/make_showcase.py --revise`).

It answers Acervo's own `{"data": …}` envelope rather than the generator's body verbatim. The speech
proxy is the one exception in this API, and it exists to keep a packaged typed client working; there
is no such client here, and a second exception would make the first one a pattern.

`POST /loops` writes the row **and then** queues the job, in that order and not atomically. If the
queue fails, the loop shows as never rendered and Try again queues another — which is §2.9's derived
state doing its job rather than a gap.

Not `schemaVersion`-gated, for `images.py`'s reason: the rows this writes go through `merge_graph`
and are gated there like every other write.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

from acervo.api.auth import owner_id, write_caller
from acervo.api.errors import data
from acervo.api.payload import binary_body, json_body
from acervo.errors import ApiError
from acervo.repository import graph, jobs
from acervo.services import music as music_alone
from acervo.services.loop_import import import_loop
from acervo.services.loops import create, edit_script, music, remove, schema, script_of, write

router = APIRouter()

# A loop's track is a few megabytes and at most `loops.TRACK_LIMIT`, and base64 adds a third. Room for
# the largest track the server would keep from a render, and a refusal before anything larger is held.
LOOP_IMPORT_LIMIT = 96 * 1024 * 1024


@router.get("/loops/schema")
async def read_schema(request: Request) -> JSONResponse:
    """What the generator offers: its formats, its families, and whether it has its samples."""
    owner = owner_id(request)
    return data(await run_in_threadpool(schema, request.app.state.settings, owner))


@router.post("/loops/write")
async def write_lines(request: Request) -> JSONResponse:
    """A render's lines, written by the owner's text chain. Accepts a render token or a session."""
    account, loop = write_caller(request)
    body = await json_body(request)
    return data(await run_in_threadpool(write, request.app.state.settings, account["id"], body, loop))


@router.post("/loops")
async def make(request: Request) -> JSONResponse:
    owner = owner_id(request)
    body = await json_body(request)
    device = graph.require_device(body.get("deviceId"))

    loop = await run_in_threadpool(create, request.app.state.settings, owner, device, body)
    # The row exists whether or not this succeeds, which is the point: a queue that failed leaves a
    # loop that was asked for and not made, and that is exactly what an empty `audioRef` says.
    # The chosen music rides on the job rather than on the row: it is an instruction for the render,
    # not a fact about the loop — the loop's own `styleId` is what the render *chose*. Carrying it
    # here is also what makes Try again ask for the same music, since a re-enqueue reuses `input`.
    family = str(body.get("family") or "").strip()
    queued = await run_in_threadpool(
        lambda: jobs.enqueue(owner, "loop", trigger="manual", subject_kind="loop",
                             subject_id=loop["id"], input={"family": family} if family else {})
    )
    return data({"loop": loop, "job": queued}, status=202)


@router.post("/loops/import")
async def put_back(request: Request) -> JSONResponse:
    """A loop an export carried, written whole, with the device in a header as a story's is."""
    owner = owner_id(request)
    device = graph.require_device(request.headers.get("x-acervo-device"))
    payload = await binary_body(request, LOOP_IMPORT_LIMIT)
    try:
        body = json.loads(payload)
    except ValueError:
        raise ApiError(400, "invalid_input", "That loop could not be read.") from None
    if not isinstance(body, dict):
        raise ApiError(400, "invalid_input", "That loop could not be read.")
    return data(await run_in_threadpool(import_loop, request.app.state.settings, owner, device, body),
                status=201)


@router.get("/loops/{loop_id}/script")
async def read_script(loop_id: str, request: Request) -> JSONResponse:
    """What the writer wrote for this loop, or null for a format with no writer."""
    owner = owner_id(request)
    return data(await run_in_threadpool(script_of, owner, loop_id))


@router.put("/loops/{loop_id}/script")
async def correct_script(loop_id: str, request: Request) -> JSONResponse:
    """Keep a script corrected by hand, for the next render of this loop to say."""
    owner = owner_id(request)
    body = await json_body(request)
    # A render open now would replace the script with the one it returns, losing the edit.
    if await run_in_threadpool(jobs.open_for, owner, "loop", loop_id) is not None:
        raise ApiError(409, "loop_busy", "This loop is already being made; wait for it to finish.")
    return data(await run_in_threadpool(edit_script, owner, loop_id, body))


@router.post("/loops/{loop_id}/music")
async def change_music(loop_id: str, request: Request) -> JSONResponse:
    """New music for a loop: another style, the same style afresh, or a kept favourite."""
    owner = owner_id(request)
    body = await json_body(request)
    # One render at a time for a loop. A second request would queue behind the first, and the one
    # the owner is waiting to hear would be replaced by the other a few minutes later.
    if await run_in_threadpool(jobs.open_for, owner, "loop", loop_id) is not None:
        raise ApiError(409, "loop_busy", "This loop is already being made; wait for it to finish.")
    given = await run_in_threadpool(music, request.app.state.settings, owner, loop_id, body)
    queued = await run_in_threadpool(
        lambda: jobs.enqueue(owner, "loop", trigger="manual", subject_kind="loop",
                             subject_id=loop_id, input=given)
    )
    return data({"job": queued}, status=202)


@router.delete("/loops/{loop_id}")
async def drop(loop_id: str, request: Request) -> JSONResponse:
    """Delete a loop, its words and its track."""
    owner = owner_id(request)
    device = graph.require_device(request.headers.get("x-acervo-device"))
    return data(
        await run_in_threadpool(remove, request.app.state.settings, owner, device, loop_id)
    )


@router.get("/loops/samples/{name:path}")
async def read_sample(name: str, request: Request) -> FileResponse:
    """A music style's sample. Its name carries a digest of its bytes, so a device keeps it."""
    owner_id(request)
    path = music_alone.sample_file(request.app.state.settings, name)
    return FileResponse(path, media_type="audio/mpeg")


@router.post("/loops/samples/{family}")
async def make_sample(family: str, request: Request) -> JSONResponse:
    """A style's sample made now, waited for, and named: the warming job had not reached it."""
    owner_id(request)
    name = await run_in_threadpool(music_alone.sample_now, request.app.state.settings, family)
    return data({"family": family, "sample": name})


@router.delete("/beds/{bed_id}")
async def let_go(bed_id: str, request: Request) -> JSONResponse:
    """Stop keeping a bed: its row, and its music."""
    owner = owner_id(request)
    device = graph.require_device(request.headers.get("x-acervo-device"))
    return data(
        await run_in_threadpool(music_alone.remove_bed, request.app.state.settings, owner, device,
                                bed_id)
    )
