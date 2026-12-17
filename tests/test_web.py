"""Browser tests. All play data, downloads and browser profiles stay private."""
import hashlib
import json
import os
from pathlib import Path
import socket
import threading
import time
import zipfile

import pytest
from playwright.sync_api import sync_playwright
import uvicorn

from engine.export import TARGET, source
from engine.plan import generate
from engine.settings import parse_flags, flags
from psx.qualify import tests as profiles
from server.app import create_app

def test_synchronized_catalogue():
    assert TARGET.read_text(encoding="utf-8")==source()

browser = pytest.mark.skipif(os.getenv("PE_WEB")!="1",reason="requires local Chromium")

@pytest.fixture
def tab(tmp_path):
    service=uvicorn.Server(uvicorn.Config(create_app(tmp_path/"jobs"),access_log=False,log_level="warning"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        url=f"http://127.0.0.1:{sock.getsockname()[1]}/ff7pe/"
        thread=threading.Thread(target=service.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        errors=[]
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                p=browser.new_page(viewport={"width":1440,"height":960},accept_downloads=True)
                p.set_default_timeout(7000)
                p.on("pageerror",lambda e:errors.append(str(e)))
                p.add_init_script("delete window.showSaveFilePicker")
                p.goto(url)
                p.wait_for_selector("#validation.good")
                yield p,url
                browser.close()
            assert not errors
        finally:
            service.should_exit=True
            thread.join(10)

@browser
def test_preview_matches_python(tab):
    p,url=tab
    configs=[("default",{}),("custom",dict(random_start=True,keycards="Separate",random_goals=True,
        goal_count=3,goals=["shards","roster","bosses","checks"],start="Random",start_count=3,
        entrances="All",bossmizer=True,character_gating=True)),*profiles("Jade",True)]
    for name,options in configs:
        expected=json.loads(json.dumps(generate("Jade",options).manifest()))
        preview,code=p.evaluate("""async ([opts,flags])=>{
            const m=await import("./seed.js");
            const config=await m.parseFlags(flags);
            return [await m.simulate("Jade",opts),await m.makeFlags(config)]
        }""",[options,flags(options)])
        assert parse_flags(code)==parse_flags(flags(options)),name
        assert expected["hash"]==preview["hash"],name
        if expected["race"]:assert "tracker" not in preview
        else:assert preview["tracker"]==expected,name

@browser
def test_sections_and_storage(tab, tmp_path):
    p,url=tab
    p.locator('[data-level="3"]').click()
    p.locator('[data-duration="2"]').click()
    p.locator("#seed").fill("Jade 2027")
    p.locator("#validation.good").wait_for()
    seal=p.locator("#hash").inner_text()
    p.locator("#save").click()
    p.locator("#modal .primary").click()
    with p.expect_download() as event:p.locator("#export").click()
    filename=tmp_path/"replay.json"
    event.value.save_as(filename)
    doc=json.loads(filename.read_bytes())
    assert generate(doc["seed"],doc["settings"]).seal==seal
    p.locator("#reroll").click()
    p.set_input_files("#import-file",filename)
    p.locator("#validation.good").wait_for()
    assert p.locator("#hash").inner_text()==seal
    p.locator('[data-page="library"]').click()
    assert p.locator(".library-entry").count()==1
    p.locator(".library-entry .primary").click()
    for width in (1440,1024,768,390,340):
        p.set_viewport_size(dict(width=width,height=900))
        for section in p.locator("[data-section]").all():
            section.click()
            assert p.evaluate("""()=>document.documentElement.scrollWidth<=document.documentElement.offsetWidth+1 &&
                ![...document.querySelectorAll('#sheet button,#sheet .field,.pages,#sections .section-link')]
                    .some(n=>n.scrollWidth>n.clientWidth+2)"""), (width,section.inner_text())
    p.locator('[data-section="Victoire"]').click()
    assert p.locator("[data-goal]").count()==25
    p.locator('[data-goal="heart"] button').click()
    assert p.locator(".selected.goal").count()==1
    p.locator('[data-section="Défis"]').click()
    p.locator("#field-permadeath button").click()
    p.locator('[data-section="Équipe"]').click()
    p.locator("#field-character_gating button").click()
    p.locator("#validation.bad").wait_for()
    assert p.locator("#create").is_disabled()

@browser
@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="requires three private inputs")
def test_player_flow(tab,tmp_path):
    p,url=tab
    p.locator('[data-level="0"]').click()
    p.locator('[data-duration="0"]').click()
    p.locator("#seed").fill("TORNEO Jade 7")
    p.locator("#validation.good").wait_for()
    seal=p.locator("#hash").inner_text()
    p.locator("#create").click()
    p.get_by_text("J’accepte",exact=True).click()
    p.locator("#modal input[type=file]").set_input_files([f".tmp/pristine/ff7-{n}.bin" for n in [3,2,1]])
    p.get_by_text("Envoyer et générer",exact=True).click()
    assert p.locator("html.psx").count()==1
    p.locator("progress").wait_for()
    p.get_by_text("Télécharger le ZIP",exact=True).wait_for(timeout=180000)
    assert seal in p.locator("#modal-title").inner_text()
    href=p.url
    p.reload()
    p.locator("#modal .primary").wait_for()
    assert p.url==href
    with p.expect_download(timeout=90000) as event:
        p.get_by_text("Télécharger le ZIP",exact=True).click()
    archive=tmp_path/"result.zip"
    event.value.save_as(archive)
    with zipfile.ZipFile(archive) as z:
        name,=[k for k in z.namelist() if k.endswith(".bin")]
        doc=json.loads(z.read("disc.json"))
        assert doc["hash"]==seal
        with z.open(name) as f:
            assert hashlib.file_digest(f,"sha256").hexdigest()==doc["sha256"]
    archive.unlink()
    p.get_by_text("Supprimer maintenant",exact=True).click()
    p.get_by_text("Tout effacer",exact=True).click()
    p.wait_for_url(url)
    assert not any((tmp_path/"jobs").iterdir())

