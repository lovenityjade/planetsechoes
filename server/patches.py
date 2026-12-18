"""Standalone private ASGI service. No static root, jobs, media or PSX dependencies."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import Response

from engine.patch import MAX_CONFIG, MIME, compile_patch, decode
from engine.settings import Invalid


@asynccontextmanager
async def lifespan(app):
    app.state.capacity = asyncio.Semaphore(2)
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
PATH = "/api/v1/patch"


@app.post(PATH)
async def patch(request: Request):
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return Response(status_code=415)
    if request.url.query or request.headers.get("content-encoding"):
        return Response(status_code=400)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_CONFIG:
            return Response(status_code=413)
        body.extend(chunk)
    capacity = request.app.state.capacity
    if capacity.locked():
        return Response(status_code=503)
    try:
        async with capacity:
            config = decode(bytes(body))
            data = await asyncio.to_thread(compile_patch, config)
    except (Invalid, ValueError, RecursionError):
        return Response(status_code=422)
    return Response(data, media_type=MIME, headers={
        "Content-Disposition": 'attachment; filename="seed.pepatch"',
        "Cache-Control": "private, no-store, no-transform",
        "X-Content-Type-Options": "nosniff",
    })
