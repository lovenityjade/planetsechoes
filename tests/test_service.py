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
                data = wait(c,h,"ready",timeout=180)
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

