"""Exercise the same API used by the frontend, including teardown and recovery."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import socket
import threading
import time
import zipfile

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from engine.settings import envelope
from psx.disc import LIMIT
from server.app import API, PREFIX, MAX_INPUT, create_app
from server.jobs import DOWNLOAD_SECONDS, IDLE_SECONDS, JobError, Registry

DATA = [b"one", b"two", b"three"]
MEDIA = [(len(d), hashlib.sha256(d).hexdigest()) for d in DATA]
CONFIG = dict(accepted=True, seed="PE test 42", settings={"race":True})
JOB = API + "/job"
READY = b"private archive"

async def fake(job):
    assert json.loads((job.path/"config.json").read_bytes()) == envelope("PE test 42", {"race":True})
    for n, obj in enumerate(DATA, 1):
        assert (job.path / "discs" / f"{n}.bin").read_bytes() == obj
    (job.path/"download.zip").write_bytes(READY)
    return {"hash": job.seed_hash}

def start(c):
    result = c.post(JOB, json=CONFIG)
    assert result.status_code == 201, result.text
    private = result.json()
    assert private["link"] == PREFIX + "/#job=" + private["token"]
    return {"Authorization": "Bearer " + private["token"]}

def fill(c, headers):
    for n in (3, 1, 2):
        r = c.put(f"{JOB}/disc/{n}", headers=headers, content=DATA[n-1])
        assert r.status_code == 200, r.text
    assert c.post(JOB+"/start", headers=headers).status_code == 202

def wait(c, headers, phase, timeout=10):
    deadline = time.monotonic() + timeout
    while True:
        r = c.get(JOB, headers=headers)
        data = r.json()
        if data.get("phase") == phase:
            return data
        assert data.get("phase") == "building" and time.monotonic() < deadline, data
        time.sleep(0.04)

def test_validate_no_io(tmp_path):
    with TestClient(create_app(tmp_path, media=MEDIA)) as c:
        assert c.get(API+"/status").json()["lifetime"] == 86400
        for path in ("/docs", "/openapi.json", PREFIX+"/.tmp/private/jobs", PREFIX+"/server/jobs.py",
                     PREFIX+"/assets/..%2f..%2fREADME.md", PREFIX+"/.git/config"):
            assert c.get(path).status_code == 404
        assert c.get(PREFIX+"/assets/planets-echoes.png").status_code == 200
        assert c.post(JOB,json=CONFIG,headers={"origin":"https://example.org"}).status_code == 403
        assert c.post(JOB,json=CONFIG,headers={"host":"foreign-domain.test"}).status_code == 400
        assert c.post(JOB,json={"seed":"ABC"}).status_code == 403
        assert c.post(JOB,json=CONFIG|{"seed":"../sample"}).status_code == 422
        assert c.post(JOB,json=CONFIG|{"accepted":1}).status_code == 403
        assert c.post(JOB,json=CONFIG|{"settings":{"permadeath":True,"character_gating":True}}).status_code == 422
        assert c.post(JOB,json=CONFIG|{"seed":"q"*MAX_INPUT}).status_code == 413
        assert c.post(JOB,content=b'{"a":0,"a":1}',headers={"content-type":"application/json"}).status_code == 400
        assert c.post(JOB,content="bad").status_code == 415
        preview = c.post(API+"/preview",json=CONFIG).json()
        assert "tracker" not in preview and "ceilings" not in preview
        pub = c.post(API+"/preview",json={"seed":CONFIG["seed"]}).json()
        assert "abi" in pub["tracker"] and pub["hash"] == preview["hash"]
        assert c.post(API+"/preview",json={"configuration":pub["configuration"]}).json() == pub
        assert c.post(API+"/preview",json={"seed":CONFIG["seed"],"flags":pub["flags"]}).json() == pub
        assert not list(tmp_path.iterdir())

def test_lifecycle_tmp(tmp_path):
    now = [100000]
    options = dict(media=MEDIA, generate=fake, clock=lambda:now[0], max_jobs=1)
    with TestClient(create_app(tmp_path, **options)) as c:
        h = start(c)
        path, = tmp_path.iterdir()
        assert not path.stat().st_mode & 0o077
        token = h["Authorization"][7:]
        assert path.name == hashlib.sha256(token.encode()).hexdigest()
        assert token not in (path/"job.json").read_text()
        assert c.get(JOB+"?token="+token).status_code == 404
        assert c.get(JOB+"/download", headers={"Authorization":"Bearer "+"z"*43}).status_code == 404
        assert c.get(JOB+"/download", headers=h).status_code == 409
        assert c.post(JOB,json=CONFIG).status_code == 503
        assert c.post(JOB+"/start", headers=h).status_code == 409
        assert c.put(JOB+"/disc/0", headers=h,content=b"xx").status_code == 400
        assert c.put(JOB+"/disc/1", headers=h,content=b"x").status_code == 422
        assert c.put(JOB+"/disc/1", headers=h,content=b"two").status_code == 422
        assert not list((path/"discs").iterdir())
        fill(c,h)
        assert c.put(JOB+"/disc/1",headers=h,content=b"one").status_code == 409
        assert c.post(JOB+"/start", headers=h).status_code == 409
        result = wait(c,h,"ready")
        assert result["expires"] == now[0] + DOWNLOAD_SECONDS
        assert sorted(p.name for p in path.iterdir()) == ["download.zip","job.json"]
        assert token not in (path/"job.json").read_text()
    with TestClient(create_app(tmp_path, **options)) as c:
        now[0] += DOWNLOAD_SECONDS - 1
        resp = c.get(JOB+"/download",headers=h)
        assert resp.content == READY and resp.headers["cache-control"] == "no-store"
        now[0] += 1
        assert c.get(JOB+"/download",headers=h).status_code == 404
        assert not path.exists()
        h = start(c)
        assert c.put(JOB+"/disc/1",headers=h,content=b"one").status_code == 200
        assert c.put(JOB+"/disc/1",headers=h,content=b"one").status_code == 409
        now[0] += IDLE_SECONDS
        assert c.get(JOB, headers=h).status_code == 404
        h = start(c)
        fill(c,h)
        wait(c,h,"ready")
        assert c.delete(JOB,headers=h).json() == {"deleted":True}
        assert c.get(JOB+"/download",headers=h).status_code == 404
        assert not list(tmp_path.iterdir())

def test_cancel_and_failure(tmp_path):
    async def fail(job):
        (job.path/"download.zip").write_bytes(b"incomplete")
        return {"hash":"BAD"}
    async def hang(job):
        await asyncio.Event().wait()
    for worker in (fail, hang):
        with TestClient(create_app(tmp_path, media=MEDIA, generate=worker)) as c:
            h = start(c)
            fill(c,h)
            if worker == fail:
                assert not wait(c,h,"failed")["report"]
                assert not list(tmp_path.iterdir())
            assert c.delete(JOB,headers=h).status_code == 200
            assert not list(tmp_path.iterdir())

def test_interrupted_upload_and_single_owner(tmp_path):
    async def run():
        registry = Registry(tmp_path, media=MEDIA)
        await registry.start()
        token, job = await registry.create({}, "FF111111")
        with pytest.raises(BlockingIOError):
            await Registry(tmp_path).start()
        async def cancelled():
            yield b"on"
            await registry.erase(job)
            yield b"e"
        with pytest.raises(JobError):
            await registry.upload(job, 1, "3", cancelled())
        with pytest.raises(JobError):
            await registry.lookup("Bearer " + token)
        assert not list(tmp_path.iterdir())
        await registry.finish()
    asyncio.run(run())

@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1", reason="Private three-disc service test")
def test_real_network_job(tmp_path):
    private = tmp_path/"jobs"
    server = uvicorn.Server(uvicorn.Config(create_app(private), access_log=False, log_level="warning"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        url = "http://127.0.0.1:" + str(sock.getsockname()[1])
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic()+10
            while not server.started:
                assert time.monotonic() < deadline
                time.sleep(.02)
            with httpx.Client(base_url=url,timeout=90,trust_env=False) as c:
                h = start(c)
                path, = private.iterdir()
                for n in (1,2,3):
                    with Path(f".tmp/pristine/ff7-{n}.bin").open("rb") as src:
                        r = c.put(JOB+f"/disc/{n}",headers=h,content=src)
                        assert r.status_code==200,r.text
                assert c.post(JOB+"/start",headers=h).status_code == 202
                data = wait(c,h,"ready",timeout=int(os.getenv("PE_BUILD_TIMEOUT","180")))
                assert data["report"]["sectors"] <= LIMIT
                assert sorted(p.name for p in path.iterdir()) == ["download.zip","job.json"]
                target=tmp_path/"user.zip"
                with c.stream("GET",JOB+"/download",headers=h) as response, target.open("xb") as out:
                    for chunk in response.iter_bytes(2**20):out.write(chunk)
                assert target.stat().st_size==int(response.headers["content-length"])
                with zipfile.ZipFile(target) as package:
                    assert "seed.json" not in package.namelist() and "spoiler.json" not in package.namelist()
                    name, = [x for x in package.namelist() if x.endswith(".bin")]
                    with package.open(name) as disc:
                        assert hashlib.file_digest(disc,"sha256").hexdigest()==data["report"]["sha256"]
                    assert json.loads(package.read("tracker.json"))["hash"] == data["hash"]
                target.unlink()
                assert c.delete(JOB,headers=h).status_code == 200
                assert not list(private.iterdir())
        finally:
            server.should_exit=True
            thread.join(timeout=10)


def test_https_upload_resumes_and_erases_sources(tmp_path):
    pieces = [[hashlib.sha256(obj[i:i+2]).hexdigest() for i in range(0,len(obj),2)] for obj in DATA]
    options = dict(media=MEDIA, generate=fake, public=True, chunk_size=2, chunk_hashes=pieces)
    origin = "https://planetsechoes.com"
    with TestClient(create_app(tmp_path, **options), base_url=origin) as c:
        assert c.get(PREFIX+"/index.html").status_code == 404
        assert c.get(API+"/status").json()["chunk_size"] == 2
        assert c.post(JOB,json=CONFIG).status_code == 403
        assert c.post(JOB,json=CONFIG,headers={"Origin":"http://planetsechoes.com"}).status_code == 403
        assert c.post(JOB,json=CONFIG,headers={"Origin":"https://example.org","Host":"example.org"}).status_code == 400
        c.headers["Origin"] = origin
        first = c.post(JOB,json=CONFIG).json()
        assert first["link"] == "/#job="+first["token"]
        h = {"Authorization":"Bearer "+first["token"], "Content-Type":"application/octet-stream"}
        assert c.get(JOB+"?token=x",headers=h).status_code == 404
        assert c.get(JOB).status_code == 404
        assert c.put(JOB+"/disc/1",headers=h,content=b"one").status_code == 422
        folder, = tmp_path.iterdir()
        def part(n, span, content):
            return c.put(f"{JOB}/disc/{n}",headers=h|{"Content-Range":"bytes "+span},content=content)
        for span in ["0-2/3","0-0/3","0-1/5","bad","0-1/*","-1-0/3"]:
            assert part(1,span,b"on").status_code == 422
        assert part(1,"0-1/3",b"o").status_code == 422
        assert part(1,"2-2/3",b"e").status_code == 409
        assert part(1,"0-1/3",b"xx").status_code == 422
        assert not list((folder/"discs").iterdir())
        assert part(1,"0-1/3",b"on").json()["offsets"] == {"1":2}
        assert part(1,"0-1/3",b"on").status_code == 409
        assert part(1,"2-2/3",b"x").status_code == 422
        assert (folder/"discs/1.bin").read_bytes() == b"on"
        assert c.get(JOB,headers=h).json()["offsets"] == {"1":2}
        assert c.post(JOB+"/start",headers=h).status_code == 409
        assert part(1,"2-2/3",b"e").json()["received"] == [1]
        for n in (3,2):
            obj=DATA[n-1]
            for i in range(0,len(obj),2):
                data=obj[i:i+2]
                assert part(n,f"{i}-{i+len(data)-1}/{len(obj)}",data).status_code == 200
        assert c.post(JOB+"/start",headers=h).status_code == 202
        ready = wait(c,h,"ready")
        assert ready["offsets"] == {}
        assert {p.name for p in folder.iterdir()} == {"download.zip","job.json"}
        result=c.get(JOB+"/download",headers=h)
        assert "no-store" in result.headers["cache-control"] and result.content==READY
        assert c.delete(JOB,headers=h).status_code == 200
        assert c.get(JOB+"/download",headers=h).status_code == 404
        assert not list(tmp_path.iterdir())

def test_partial_disconnect_and_bad_final_digest(tmp_path):
    async def run():
        r=Registry(tmp_path,media=MEDIA,chunk_size=2)
        await r.start()
        _,job=await r.create({}, "FF111111")
        async def send(data):
            yield data
        async def interrupted():
            yield b"r"
            raise ConnectionError()
        async def blocked():
            yield b"w"
            with pytest.raises(JobError) as conflict:
                await r.upload(job,3,"2",send(b"re"),"bytes 2-3/5")
            assert conflict.value.status==409
            yield b"h"
        await r.upload(job,3,"2",send(b"th"),"bytes 0-1/5")
        with pytest.raises(ConnectionError):
            await r.upload(job,3,"2",interrupted(),"bytes 2-3/5")
        assert job.offsets=={3:2} and (job.path/"discs/3.bin").read_bytes()==b"th"
        await r.upload(job,3,"2",blocked(),"bytes 2-3/5")
        with pytest.raises(JobError):
            await r.upload(job,3,"1",send(b"e"),"bytes 4-4/5")
        assert not job.offsets and not job.digests and not list((job.path/"discs").iterdir())
        await r.upload(job,1,"2",send(b"on"),"bytes 0-1/3")
        await r.finish()
        assert not list(tmp_path.iterdir())
    asyncio.run(run())

def test_public_capacity_and_proxy_headers(tmp_path):
    from server.public import Admission
    admission=Admission()
    h={"x-pe-peer":"203.0.113.5"}
    assert admission.owner(h)==admission.owner(h|{"cf-connecting-ip":"198.51.100.20"})
    edge={"x-pe-peer":"104.16.12.4"}
    assert admission.owner(h)==admission.owner(edge|{"cf-connecting-ip":h["x-pe-peer"]})
    for _ in range(6):admission.allow(h,"create")
    with pytest.raises(JobError):admission.allow(h,"create")
    origin="https://thelovenityjade.me"
    with TestClient(create_app(tmp_path,media=MEDIA,public=True,max_active=3),base_url=origin) as c:
        c.headers["Origin"]=origin
        first=start(c)
        start(c)
        assert c.post(JOB,json=CONFIG).status_code==429
        c.headers["x-pe-peer"]="203.0.113.7"
        start(c)
        assert c.post(JOB,json=CONFIG).status_code==503
        assert c.delete(JOB,headers=first).status_code==200
        start(c)
        for p in tmp_path.iterdir():
            assert b"203.0.113.7" not in (p/"job.json").read_bytes()
