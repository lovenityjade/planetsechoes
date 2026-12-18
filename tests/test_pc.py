"""Browser patch service, storage capability gate and input boundaries."""
import os
import pytest
from fastapi.testclient import TestClient

from engine.settings import envelope
from engine.patch import compile_patch
from server import wasm
from server.app import create_app,API,PREFIX
from test_web import tab, browser


def test_pc_recipe(tmp_path):
    with TestClient(create_app(tmp_path/"jobs")) as client:
        for race in (False,True):
            data=envelope("pc test",dict(race=race))
            reply=client.post(API+"/patch",json=data)
            assert reply.status_code==200
            assert reply.content==compile_patch(data)
            if race:
                assert b"pc test" not in reply.content
        assert client.post(API+"/patch",content=b"bad").status_code==415
        assert client.post(API+"/patch",json={"discs":[]}).status_code==422
        assert client.get(PREFIX+"/wasm/result.zip").status_code==404
        assert client.get(PREFIX+"/wasm/../jobs").status_code==404


@browser
@pytest.mark.skipif(not wasm.installed(),reason="make wasm first")
def test_pc_browser_gate(tab):
    p,url=tab
    for lang,width in (("en",1440),("fr",390)):
        p.set_viewport_size({"width":width,"height":800})
        p.goto(url+"?lang="+lang)
        p.wait_for_selector("#validation.good")
        build=p.locator("#pc-build")
        build.focus()
        build.press("Enter")
        p.locator("#modal .primary").click()
        assert "Firefox" in p.locator("#dialog-inner").inner_text()
        assert not p.locator("#pc-files").count()
        p.keyboard.press("Escape")
        p.evaluate("window.showSaveFilePicker=()=>{}")
        build.click()
        assert "Chromium" in p.locator("#dialog-inner").inner_text()
        assert p.locator("#pc-start").is_disabled()
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if os.environ.get("PE_PC_SCREEN"):
            p.screenshot(path=f".tmp/wasm/ui-{lang}.png")
        p.keyboard.press("Escape")


@browser
@pytest.mark.skipif(not wasm.installed(),reason="make wasm first")
def test_pc_corrupt_track(tab,tmp_path):
    # Sparse dummy tracks pass the inexpensive header check only.
    from psx.audit import SIZES
    p,url=tab
    tracks=[]
    for i,size in enumerate(SIZES):
        path=tmp_path/f"{i}.bin"
        with path.open("xb") as f:
            f.truncate(size)
            f.seek(23*2352+24)
            f.write(f"BOOT = cdrom:\\SCUS_941.6{3+i};1".encode())
        tracks.append(path)
    writes=[]
    p.on("request",lambda r:writes.append(r.url) if r.method=="POST" else None)
    p.evaluate("window.showSaveFilePicker=()=>{}")
    p.locator("#pc-build").click()
    p.locator("#modal .primary").click()
    p.set_input_files("#pc-files",tracks)
    p.locator("#pc-start").click()
    p.locator("#dialog-inner",has_text="CRC32").wait_for(timeout=90000)
    assert not p.locator("#pc-save").count()
    assert writes==[url+"api/v2/patch"]
    assert not p.evaluate("""async()=> {
        const root=await navigator.storage.getDirectory();
        for await (const name of root.keys()) if(name==="pe-local-v1")return true;
        return false;
    }""")
