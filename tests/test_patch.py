"""Contract shared by the private recipe service and the offline reference writer."""
import hashlib
import io
import json
import os
from pathlib import Path
import zlib

import pytest
from fastapi.testclient import TestClient

from engine.patch import MAX_CONFIG, MAX_PATCH, MIME, compile_patch, replay
from engine.plan import generate
from engine.settings import DIFFICULTIES, LENGTHS, Invalid, canonical, envelope, preset
from psx import merge
from psx.build import build
from psx.disc import sha
from psx.patch import apply_patch
from server.patches import PATH, app

PRIVATE = envelope("Hidden Tournament", dict(race=True, entrances="Decoupled",
                  spoilers="Full", playthrough=True, spheres=True, random_shops=True))


@pytest.mark.parametrize("level", DIFFICULTIES)
@pytest.mark.parametrize("length", LENGTHS)
def test_presets(level, length):
    opts = preset(level, length)
    config = envelope("Seed 1", opts)
    data = compile_patch(config)
    assert data == compile_patch(json.loads(canonical(config)))
    assert len(data) <= MAX_PATCH
    plan, settings = replay(data)
    assert plan == generate("Seed 1", opts)
    assert envelope(plan.seed, settings) == config


def test_service():
    with TestClient(app) as client:
        assert len(app.routes) == 1
        config = envelope("P0", {"mystery":True, "random_goals":True,
                                  "goals":["roster","shards"], "goal_count":1, "required":1})
        r = client.post(PATH, json=config)
        assert r.status_code == 200 and r.headers["content-type"] == MIME
        assert "no-store" in r.headers["cache-control"]
        assert r.content == compile_patch(config)
        assert replay(r.content)[0].seal == generate("P0", config["settings"]).seal
        assert client.post(PATH, content=b"BIN").status_code == 415
        assert client.post(PATH, json=config | {"disc":"bad"}).status_code == 422
        assert client.post(PATH, json=config | {"seed":" "}).status_code == 422
        headers = {"Content-Type":"application/json"}
        for data in (b'{"seed":"A","seed":"B"}', b'[]', b'{"seed":NaN}', b'\xff'):
            assert client.post(PATH, content=data, headers=headers).status_code == 422
        assert client.post(PATH, content=b"x"*(MAX_CONFIG+1), headers=headers).status_code == 413


def test_fail_closed(tmp_path):
    data = compile_patch(envelope("A", {}))
    doc = json.loads(data)
    bad = [data[:-1], data+b"x", b"", b" "* (MAX_PATCH+1)]
    for replacement in ({"version":"old"}, {"writer":"other"}, {"seal":"00000000"},
                        {"plan_sha256":"0"*64}, {"path":"output"}, {"race":True},
                        {"configuration":envelope("B", {})}):
        bad.append(canonical(doc | replacement).encode())
    out = tmp_path/"untouched"
    for payload in bad:
        with pytest.raises(Invalid):
            apply_patch(payload, [], out)
        assert not out.exists()
    with pytest.raises(ValueError):
        apply_patch(data, [], out)
    assert not out.exists()
    out.mkdir()
    with pytest.raises(FileExistsError):
        apply_patch(data, [], out)
    assert out.exists()


def test_race_receipt():
    data = compile_patch(PRIVATE)
    assert set(json.loads(data)) == {"format","writer","version","race","seal","plan_sha256"}
    assert b"Hidden Tournament" not in data
    for invalid in (None, PRIVATE | {"seed":"other"}, envelope("Hidden Tournament",{})):
        with pytest.raises(Invalid):
            replay(data, race_config=invalid)
    p,_ = replay(data, race_config=PRIVATE)
    assert p.spoiler() is None and p.manifest()["discover"]
    assert "rewards" not in p.manifest()


def test_track_order_integrity_and_bounded_reads(tmp_path, monkeypatch):
    chunks = [b"x"*7,b"abc"*9,b"a"*(2**20+13)]
    paths = []
    for i, chunk in enumerate(chunks):
        path = tmp_path/str(i)
        path.write_bytes(chunk)
        paths.append(path)
    class Reader(io.BytesIO):
        def read(self, n=-1):
            assert 0 < n <= 2**20
            return super().read(n)
    monkeypatch.setattr(merge,"SIZES",tuple(map(len,chunks)))
    monkeypatch.setattr(merge,"CRC32",tuple(map(zlib.crc32,chunks)))
    monkeypatch.setattr(merge,"DIGESTS",tuple(hashlib.sha256(x).hexdigest() for x in chunks))
    assert merge.checksums(Reader(chunks[2])) == (merge.CRC32[2],merge.DIGESTS[2])
    assert merge.identify_inputs(paths[::-1]) == paths
    for bad in (paths[:2], paths+[paths[0]]):
        with pytest.raises(ValueError):
            merge.identify_inputs(bad)
    for field in ("DIGESTS","CRC32"):
        with monkeypatch.context() as patch:
            patch.setattr(merge, field, [None]*3)
            with pytest.raises(ValueError,match="integrity"):
                merge.identify_inputs(paths)
    paths[0].write_bytes(b"y"*7)
    with pytest.raises(ValueError,match="integrity"):
        merge.identify_inputs(paths)


@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1", reason="Requires three private US discs")
@pytest.mark.parametrize("config", [envelope("P0 reference",{}), PRIVATE])
def test_reference_parity(tmp_path, config):
    discs = sorted(Path(".tmp/pristine").glob("ff7-?.bin"))
    old,new = tmp_path/"reference",tmp_path/"local"
    reference = build(discs,old,config["seed"],config["settings"])
    with TestClient(app) as client:
        data = client.post(PATH,json=config).content
    race = config["settings"].get("race")
    result = apply_patch(data,discs[::-1],new,race_config=config if race else None)
    assert result == reference
    assert {p.name:sha(p) for p in old.iterdir()} == {p.name:sha(p) for p in new.iterdir()}
    if race:
        assert not {"seed.json","spoiler.json","playthrough.txt","spheres.txt"} & {p.name for p in new.iterdir()}
