"""Private generator, optionally exposed through the two HTTPS frontends.

Jobs use independent, high entropy bearer capabilities. Input bytes are streamed
directly to a private directory. Nothing from the job store is mounted as static
content, including temporary files and server-side metadata.
"""
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import ClientDisconnect

from engine.data import VERSION
from engine.settings import Invalid, envelope, flags, parse_flags, parse_envelope
from engine.plan import generate
from engine.patch import compile_patch, MIME
from psx.state import abi
from .jobs import DOWNLOAD_SECONDS, IDLE_SECONDS, ROOT, JobError, Registry
from . import wasm
from .public import Admission, HOSTS

WEB = ROOT / "web"
PREFIX = "/ff7pe"
API = PREFIX + "/api/v2"
MAX_INPUT = 65536
ASSETS = frozenset({
    "index.html", "site.css", "app.js", "catalog.js","locale.js", "settings.js", "disc.js", "pc.js",
    "runner.js", "transfer.js", "tracker.js", "tracker.html", "tracker.css", "site.js", "music.js", "seed.js", "trace.js",
    "assets/planets-echoes.png", "score.js", "mixer.js", "progression.js",
    "assets/fonts/ChakraPetch-SemiBold.ttf", "assets/fonts/BarlowSemiCondensed-Medium.ttf",
    "assets/fonts/chakrapetch-OFL.txt", "assets/fonts/barlowsemicondensed-OFL.txt",
})
CSP = ("default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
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

def create_app(base=ROOT / ".tmp/private/jobs", *, public=False, **options):
    registry = Registry(base, **options)
    browser_ready = wasm.installed(Path("/srv/ff7pe/current/wasm").resolve()) if public else wasm.installed()
    admission = Admission()
    preparations = asyncio.Semaphore(4)
    @asynccontextmanager
    async def lifespan(app):
        await registry.start()
        try:
            yield
        finally:
            await registry.finish()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.state.registry = registry
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=HOSTS if public else ["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def private_headers(request, call_next):
        origin = request.headers.get("origin")
        expected = f"{'https' if public else request.url.scheme}://{request.headers.get('host')}"
        writing = request.method not in ("GET", "HEAD")
        if ((origin or (public and writing)) and origin != expected
            or request.headers.get("sec-fetch-site") == "cross-site" and writing):
            response = JSONResponse({"error": "Origine refusée."}, status_code=403)
        elif public and (request.url.query or not request.url.path.startswith(API + "/")):
            response = JSONResponse({"error": "Page inconnue."}, status_code=404)
        else:
            response = await call_next(request)
        response.headers.update({
            "Cache-Control": "private, no-store, no-transform" if public else "no-store",
            "Referrer-Policy": "no-referrer",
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

    async def validated(payload):
        if public and preparations.locked():
            raise JobError(503, "Toutes les places sont occupées. Réessaie plus tard.")
        async with preparations:
            return await asyncio.to_thread(prepare, payload)

    @app.get(API + "/status")
    async def status():
        return dict(version=VERSION, local_build=browser_ready, lifetime=DOWNLOAD_SECONDS, idle=IDLE_SECONDS, chunk_size=registry.chunk_size,
                    media=[dict(disc=n, size=size, sha256=digest)
                           for n, (size, digest) in enumerate(registry.media, 1)])

    @app.post(API + "/preview")
    async def preview(request: Request):
        if public:
            admission.allow(request.headers, "preview")
        config, p = await validated(await body(request))
        manifest = p.manifest()
        result = dict(hash=p.seal, icons=manifest["icons"], race=p.o["race"],
                      version=VERSION, flags=flags(config["settings"]), configuration=config)
        if not p.o["race"]:
            result.update(tracker=manifest | {"abi": abi(p)}, ceilings=p.ceilings)
        return result

    @app.post(API + "/patch")
    async def patch(request: Request):
        if public:
            admission.allow(request.headers, "preview")
        config = await body(request)
        if preparations.locked():
            raise JobError(503, "Générateur occupé.")
        async with preparations:
            data = await asyncio.to_thread(compile_patch, config)
        return Response(data, media_type=MIME)

    @app.post(API + "/job", status_code=201)
    async def create(request: Request):
        payload = await body(request)
        if payload.get("accepted") is not True:
            raise JobError(403, "Accepte les conditions avant de transférer tes disques.")
        owner = admission.allow(request.headers, "create") if public else None
        config, p = await validated(payload)
        token, job = await registry.create(config, p.seal, owner)
        prefix = "" if public and request.url.hostname == HOSTS[0] else PREFIX
        return job.view() | dict(token=token, link=prefix + "/#job=" + token)

    @app.get(API + "/job")
    async def view(request: Request):
        return (await current(request)).view()

    @app.put(API + "/job/disc/{number}")
    async def upload(request: Request, number: int):
        job = await current(request)
        part = request.headers.get("content-range")
        if public and (not part or request.headers.get("content-type") != "application/octet-stream"
                       or "content-encoding" in request.headers):
            raise JobError(422, "Plage de transfert invalide.")
        await registry.upload(job, number, request.headers.get("content-length"), request.stream(), part)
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
        if public:
            admission.allow(request.headers, "download")
        if len(job.readers) >= 3:
            raise JobError(429, "Trop de demandes. Réessaie dans un instant.")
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

    if public:
        return app

    @app.get(PREFIX)
    async def redirect():
        return RedirectResponse(PREFIX + "/")

    @app.get(PREFIX + "/wasm/{name}")
    async def browser_program(name: str):
        path = wasm.RUNTIME/name
        if not browser_ready or name not in wasm.FILES or path.resolve()!=path:
            raise JobError(404, "Page inconnue.")
        return FileResponse(path)

    @app.get(PREFIX + "/{resource:path}")
    async def resource(resource: str):
        name = resource or "index.html"
        path = WEB / name
        if name not in ASSETS or path.resolve() != path or not path.is_file():
            raise JobError(404, "Page inconnue.")
        return FileResponse(path)

    return app

