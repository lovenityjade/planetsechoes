"""Local HTTP service. Only the allowlisted web interface is public.

Jobs use independent, high entropy bearer capabilities. Input bytes are streamed
directly to a private directory. Nothing from the job store is mounted as static
content, including temporary files and server-side metadata.
"""
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import ClientDisconnect

from engine.data import VERSION
from engine.settings import Invalid, envelope, flags, parse_flags, parse_envelope
from engine.plan import generate
from psx.state import abi
from .jobs import DOWNLOAD_SECONDS, IDLE_SECONDS, ROOT, JobError, Registry

WEB = ROOT / "web"
PREFIX = "/ff7pe"
API = PREFIX + "/api/v2"
MAX_INPUT = 65536
ASSETS = frozenset({
    "index.html", "site.css", "app.js", "catalog.js","locale.js", "settings.js", "disc.js",
    "tracker.js", "tracker.html", "tracker.css", "site.js", "music.js", "seed.js", "trace.js",
    "assets/planets-echoes.png", "score.js", "mixer.js", "progression.js",
    "assets/fonts/ChakraPetch-SemiBold.ttf", "assets/fonts/BarlowSemiCondensed-Medium.ttf",
    "assets/fonts/chakrapetch-OFL.txt", "assets/fonts/barlowsemicondensed-OFL.txt",
})
CSP = ("default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
       "media-src 'self' blob:; img-src 'self' blob: data:; font-src 'self' blob:; "
       "style-src 'self' 'unsafe-inline'; form-action 'self'; "
       "connect-src 'self' http://127.0.0.1:17877")

def no_duplicates(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate settings")
    return obj

async def body(request):
    if request.headers.get("content-type", "").lower().split(";")[0] != "application/json":
        raise JobError(415, "Utilise un document JSON.")
    data = bytearray()
    async for block in request.stream():
        if len(data) + len(block) > MAX_INPUT:
            raise JobError(413, "Fichier trop volumineux.")
        data.extend(block)
    try:
        doc = json.loads(data.decode("utf8"), object_pairs_hook=no_duplicates)
        if type(doc) is not dict:
            raise ValueError("Expected object")
        json.dumps(doc, ensure_ascii=False, allow_nan=False).encode("utf8")
    except (ValueError, RecursionError) as exc:
        raise JobError(400, "Document JSON illisible.") from exc
    return doc

def prepare(payload):
    if payload.keys() - {"seed", "settings", "accepted", "flags", "configuration"}:
        raise Invalid("Paramètre de génération inconnu.")
    if len(payload.keys() & {"flags", "settings", "configuration"}) > 1:
        raise Invalid("Une seule source de réglages est permise.")
    if "configuration" in payload:
        seed, settings = parse_envelope(payload["configuration"])
        if "seed" in payload and payload["seed"] != seed:
            raise Invalid("Deux numéros de seed différents.")
    else:
        seed = payload.get("seed")
        settings = parse_flags(payload["flags"]) if "flags" in payload else payload.get("settings", {})
    config = envelope(seed, settings)
    plan = generate(seed, config["settings"])
    return config, plan

def create_app(base=ROOT / ".tmp/private/jobs", **options):
    registry = Registry(base, **options)
    @asynccontextmanager
    async def lifespan(app):
        await registry.start()
        try:
            yield
        finally:
            await registry.finish()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.registry = registry
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def private_headers(request, call_next):
        origin = request.headers.get("origin")
        if (origin and origin != f"{request.url.scheme}://{request.headers.get('host')}"
            or request.headers.get("sec-fetch-site") == "cross-site" and request.method not in ("GET", "HEAD")):
            return JSONResponse({"error": "Origine refusée."}, status_code=403)
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff", "Content-Security-Policy": CSP,
            "X-Frame-Options": "DENY", "Cross-Origin-Resource-Policy": "same-origin",
        })
        return response

    @app.exception_handler(JobError)
    async def invalid_job(request, exc):
        return JSONResponse({"error": exc.message}, status_code=exc.status)

    @app.exception_handler(Invalid)
    async def invalid_config(request, exc):
        return JSONResponse({"error": str(exc)}, status_code=422)

    @app.exception_handler(ClientDisconnect)
    async def disconnect(request, exc):
        return JSONResponse({"error": "Transfert interrompu."}, status_code=400)

    async def current(request):
        return await registry.lookup(request.headers.get("authorization"))

    @app.get(API + "/status")
    async def status():
        return dict(version=VERSION, lifetime=DOWNLOAD_SECONDS, idle=IDLE_SECONDS,
                    media=[dict(disc=n, size=size, sha256=digest)
                           for n, (size, digest) in enumerate(registry.media, 1)])

    @app.post(API + "/preview")
    async def preview(request: Request):
        config, p = await asyncio.to_thread(prepare, await body(request))
        manifest = p.manifest()
        result = dict(hash=p.seal, icons=manifest["icons"], race=p.o["race"],
                      version=VERSION, flags=flags(config["settings"]), configuration=config)
        if not p.o["race"]:
            result.update(tracker=manifest | {"abi": abi(p)}, ceilings=p.ceilings)
        return result

    @app.post(API + "/job", status_code=201)
    async def create(request: Request):
        payload = await body(request)
        if payload.get("accepted") is not True:
            raise JobError(403, "Accepte les conditions avant de transférer tes disques.")
        config, p = await asyncio.to_thread(prepare, payload)
        token, job = await registry.create(config, p.seal)
        return job.view() | dict(token=token, link=PREFIX + "/#job=" + token)

    @app.get(API + "/job")
    async def view(request: Request):
        return (await current(request)).view()

    @app.put(API + "/job/disc/{number}")
    async def upload(request: Request, number: int):
        job = await current(request)
        await registry.upload(job, number, request.headers.get("content-length"), request.stream())
        return job.view()

    @app.post(API + "/job/start", status_code=202)
    async def start(request: Request):
        job = await current(request)
        registry.queue(job)
        return job.view()

    @app.delete(API + "/job")
    async def erase(request: Request):
        await registry.erase(await current(request))
        return {"deleted": True}

    @app.get(API + "/job/download")
    async def download(request: Request):
        job = await current(request)
        if job.phase != "ready":
            raise JobError(409, "Le jeu est encore en préparation.")
        path = job.path / "download.zip"
        if path.is_symlink() or not path.is_file():
            await registry.erase(job)
            raise JobError(410, "Téléchargement indisponible.")
        length = path.stat().st_size

        async def chunks():
            if job.closed:
                return
            with path.open("rb") as stream:
                job.readers.add(stream)
                try:
                    while not job.closed and registry.clock() < job.expires:
                        data = stream.read(512 * 1024)
                        if not data:
                            break
                        yield data
                        await asyncio.sleep(0)
                finally:
                    job.readers.discard(stream)
        return StreamingResponse(chunks(), media_type="application/zip", headers={
            "Content-Length": str(length),
            "Content-Disposition": f'attachment; filename="Planets-Echoes-{job.seed_hash}.zip"',
        })

    @app.get(PREFIX)
    async def redirect():
        return RedirectResponse(PREFIX + "/")

    @app.get(PREFIX + "/{resource:path}")
    async def resource(resource: str):
        name = resource or "index.html"
        path = WEB / name
        if name not in ASSETS or path.resolve() != path or not path.is_file():
            raise JobError(404, "Page inconnue.")
        return FileResponse(path)

    return app

