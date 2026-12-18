"""Browser tests. All play data, downloads and browser profiles stay private."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import threading
import time
import zipfile

import pytest
from playwright.sync_api import sync_playwright
import uvicorn

from engine.data import VERSION
from engine.export import TARGET, source
from engine.plan import generate
from engine.settings import parse_flags, flags, envelope, preset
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
                p.set_default_timeout(int(os.getenv("PE_WEB_TIMEOUT","7"))*1000)
                p.on("pageerror",lambda e:errors.append(str(e)))
                p.add_init_script("delete window.showSaveFilePicker")
                p.goto(url+"?lang=fr")
                p.locator("#alpha-continue").click()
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
        entrances="All",bossmizer=True,character_gating=True)),*profiles("Jade",True,True)]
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
def test_beginner_summary_and_old_settings(tab):
    p,_=tab
    p.locator('[data-level="0"]').click()
    p.locator('[data-duration="0"]').click()
    readout=p.locator("#readout")
    assert "Hybrid +5 · 100 % PV" in readout.inner_text()
    assert "Instant" in readout.inner_text()
    legacy=preset("Débutant","Sprint")|dict(scaling="Location",scale_bias=0,boss_hp=50,dungeon_layout="Compact",random_shops=False)
    assert "Original" in readout.inner_text()
    old=envelope("Highwind 1",legacy)
    del old["settings"]["dungeon_layout"]
    p.set_input_files("#import-file",{"name":"original.json","mimeType":"application/json",
        "buffer":json.dumps(old).encode()})
    p.locator("#hash",has_text="803DEE65").wait_for()
    assert "Location · 50 % PV" in readout.inner_text()
    assert "Compact" in readout.inner_text()

@browser
def test_compare_edited_preset_and_import(tab):
    p,_=tab
    count=p.locator("#edited-count")
    assert count.inner_text()=="0"
    assert p.locator("#comparison").inner_text()=="Moyen · Standard"
    assert not p.locator("#changes").is_visible()
    p.locator('[data-section="Confort"]').click()
    p.locator("#field-auto_sort button").click()
    assert count.inner_text()=="1"
    assert p.locator("#field-auto_sort.changed").count()==1
    p.locator("#changes").click()
    assert "Auto Sort Inventory" in p.locator(".diff-row").inner_text()
    p.locator(".diff-row button").click()
    assert count.inner_text()=="0"
    assert p.locator("[data-section].modified").count()==0
    settings=preset("Facile","Épopée")
    settings["auto_sort"]=True
    doc=envelope("Jade",settings)
    p.set_input_files("#import-file",{"name":"b.json","mimeType":"application/json",
                                      "buffer":json.dumps(doc).encode()})
    p.get_by_text("Facile · Épopée",exact=True).first.wait_for()
    assert p.locator("#comparison").inner_text()=="Facile · Épopée"
    assert count.inner_text()=="1"
    p.locator("#validation.good").wait_for()
    assert p.locator("#hash").inner_text()==generate("Jade",settings).seal

@browser
def test_autosave_and_rescue_guide(tab):
    p,_=tab
    def settings(name):p.locator(f'[data-section="{name}"]').click()
    def auto(on,locked=False):
        settings("Confort")
        button=p.locator("#field-auto_save button")
        assert button.get_attribute("aria-checked")==str(on).lower()
        assert button.is_disabled()==locked
    auto(True)
    for key in ("ironman","no_saving"):
        settings("Défis")
        p.locator("#field-"+key+" button").click()
        auto(False,True)
        settings("Défis")
        p.locator("#field-"+key+" button").click()
        auto(True)
    p.locator("#field-auto_save button").click()
    auto(False)
    p.locator("#validation.good").wait_for()
    p.locator('[data-page="guide"]').click()
    article=p.locator("#guide").inner_text()
    assert "Triangle → Echoes → Rescue" in article and "carte 1, fichier 15" in article
    assert "Carré → Crew quarters" not in article
    assert "Exploration → Donjons" in article and "Decoupled" in article
    assert "Requires Highwind" in article and "quatrième véhicule" in article
    assert "Se repérer à bord" in article and "Triangle → Echoes → Map" in article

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
    p.locator("#pick-goals").click()
    assert p.locator("[data-pick]").count()==25
    p.locator('[data-pick="heart"]').click()
    p.locator("#modal .goal-actions .primary").click()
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
    assert "null" not in p.locator("#dialog-inner").inner_text()
    with p.expect_response(lambda r:r.url.endswith("/job/disc/1") and r.status==200):
        p.get_by_text("Envoyer et générer",exact=True).click()
    assert p.locator("html.psx").count()==1
    p.locator("progress").wait_for()
    assert p.locator(".runner canvas").evaluate("n=>n.getAnimations().length") == 1
    assert p.locator(".milestones li").count()==4
    assert p.locator(".private-link input").get_attribute("type")=="password"
    p.get_by_text("Afficher",exact=True).click()
    assert p.locator(".private-link input").get_attribute("type")=="text"
    assert p.locator(".private-link input").input_value()==p.url
    p.get_by_text("Masquer",exact=True).click()
    assert p.locator(".private-link input").get_attribute("type")=="password"
    p.locator(".pause-transfer").click()
    p.locator(".discs").wait_for()
    assert "Reprise à" in p.locator(".discs").inner_text()
    p.reload()
    p.locator(".discs").wait_for()
    assert "Reprise à" in p.locator(".discs").inner_text()
    assert p.locator("#modal .primary").is_disabled()
    p.locator("#modal input[type=file]").set_input_files([f".tmp/pristine/ff7-{n}.bin" for n in [1,2,3]])
    p.get_by_text("Reprendre et générer",exact=True).click()
    p.get_by_text("J’accepte",exact=True).click()
    with p.expect_request("**/job/disc/1") as req:
        p.get_by_text("Reprendre et générer",exact=True).click()
    assert not req.value.headers["content-range"].startswith("bytes 0-")
    # Wall time includes deliberate cooling pauses on private build machines.
    budget=int(os.getenv("PE_BUILD_TIMEOUT","180"))
    p.get_by_text("Télécharger le ZIP",exact=True).wait_for(timeout=budget*1000)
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

@browser
def test_hosted_generator_and_outage(tab):
    p,local=tab
    # Use a virtual HTTPS origin with our own loopback responses. No player
    # data or requests leave this fixture.
    host="https://planetsechoes.com/"
    available=True
    def intercept(route):
        request=route.request
        path=request.url.removeprefix(host)
        if path.startswith("api/") and not available:
            route.fulfill(status=503)
        else:
            assert path.split("?")[0] not in ["api/v2/job", "api/v2/job/start"]
            content=p.request.fetch(local+path,method=request.method,data=request.post_data_buffer,
                headers={"content-type":"application/json"} if request.post_data_buffer else {})
            route.fulfill(response=content)
    p.route(host+"**",intercept)
    p.goto(host+"?lang=en")
    p.locator("#alpha-continue").click()
    p.locator("#validation.good").wait_for()
    assert p.locator("#create").inner_text()=="Generate disc"
    p.locator("#create").click()
    p.get_by_text("I accept",exact=True).click()
    assert p.locator(".disc-row").count()==3
    assert p.get_by_text("Upload and generate",exact=True).is_disabled()
    available=False
    p.reload()
    p.locator("#validation.good").wait_for()
    assert p.locator("#create").inner_text()=="Reconnect generator"
    assert p.locator("#export").inner_text()=="Export"
    available=True
    p.locator("#create").click()
    p.get_by_text("Generate disc",exact=True).wait_for()

@browser
def test_mobile_build_dock(tab):
    p,url=tab
    for lang in ["fr","en"]:
        p.goto(url+"?lang="+lang)
        p.locator("#validation.good").wait_for()
        for width in (320,390,740):
            p.set_viewport_size({"width":width,"height":640})
            p.evaluate("window.scrollTo(0,0)")
            assert p.locator("#summary-hash").inner_text()==p.locator("#hash").inner_text()
            box=p.locator("#create").bounding_box()
            assert 0<=box["y"]<640 and box["y"]+box["height"]<=640
            assert box["x"]>=0 and box["x"]+box["width"]<=width
            p.locator("#seed-overview").click()
            assert 0<=p.locator("#seed").bounding_box()["y"]<400
            p.locator("#create").click()
            assert p.locator("#modal .terms").is_visible()
            p.locator("#close").click()
        p.locator('#seed').fill("")
        p.locator("#validation.bad").wait_for()
        assert p.locator("#create").is_disabled()
        p.locator("#seed-overview").click()
        assert p.locator("#validation").bounding_box()["y"]<500
        p.locator("#seed").fill("Phone test")
        p.locator("#validation.good").wait_for()
        p.locator('[data-page="guide"]').click()
        assert not p.locator(".launch").is_visible()
        p.locator('[data-page="generator"]').click()
        p.set_viewport_size({"width":1200,"height":840})
        assert not p.locator("#seed-overview").is_visible()


@browser
def test_tracker_manual_and_shared_points(tab):
    p,url=tab
    p.goto(url+"tracker.html")
    p.locator("#tokens .token").first.wait_for()
    p.locator('[data-tab="crew"]').click()
    assert p.locator(".token.held").count()==1
    p.locator('[data-tab="items"]').click()
    p.locator('[data-key="Sector 5 Key"]').click()
    assert p.locator("#reset-sim").is_enabled()
    p.locator("#reset-sim").click()
    assert p.locator("#reset-sim").is_disabled()
    p.locator('[data-tab="goals"]').click()
    assert p.locator(".report").count()==3
    for w in (360,820,1366):
        p.set_viewport_size({"width":w,"height":860})
        assert p.evaluate("document.documentElement.scrollWidth<=window.innerWidth")

@browser
def test_tracker_pending_room_selection_and_filters(tab):
    p,url=tab
    p.goto(url+"tracker.html?lang=en")
    p.locator("#areas").select_option("ship")
    rooms=p.locator("#rooms")
    assert set(rooms.locator("option").all_text_contents())=={
        "Highwind","Crew quarters","Outer deck","Operations","Chocobo hold"}
    rooms.select_option("76")
    assert p.locator("#location").inner_text()=="Chocobo hold"
    assert p.locator("#next-room").is_hidden()
    p.locator("#areas").select_option("tower")
    rooms.select_option("228")
    assert p.locator("#point-panel .check-row").count()==0
    assert not p.locator(".area-rooms .chosen .mark").count()
    next_room=p.locator("#next-room")
    assert next_room.inner_text()=="Next unfinished room"
    next_room.click()
    assert rooms.input_value()!="228"
    assert p.locator("#point-panel .check-row").count()>0
    first=rooms.input_value()
    for button in p.locator("#point-panel .check-row").all():button.click()
    rooms.select_option("228")
    next_room.click()
    assert rooms.input_value() not in ("228",first)
    p.locator("#search").fill("xyzzzz-no-match")
    assert next_room.is_disabled()
    p.locator("#search").fill("")
    assert next_room.is_enabled()
    for w in (360,820,1366):
        p.set_viewport_size({"width":w,"height":860})
        assert p.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    p.locator("#globe").click()
    assert next_room.is_hidden()

@browser
@pytest.mark.skipif(os.getenv("PE_DUCK")!="1" or os.getenv("PE_RETAIL")!="1",reason="requires private emulator")
def test_duckstation_bridge(tab,tmp_path):
    from duck import launch
    from duck_walk import DuckPad
    from overland import Walk
    from engine.settings import parse_envelope
    from psx.build import build
    from psx.disc import Disc
    from tracker.bridge import Handler,ThreadingHTTPServer
    p,url=tab
    folder=tmp_path/"game"
    report=build(list(Path(".tmp/pristine").glob("ff7-?.bin")),folder,"Jade",{
        "opening":False,"targets":{"shards":1},"monster_box":0,
        "plando":{"items":{"kalm.ground.335":"Planet Shard","kalm.chest.330":"Ultima Weapon"}}})
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as bridge:
        # Never use a previous log, memory card or F1 state as live evidence.
        slug="bridge-qa-"+secrets.token_hex(6)
        bridge.trace=Path(".tmp/duck")/slug/"run.log"
        thread=threading.Thread(target=bridge.serve_forever,daemon=True)
        thread.start()
        try:
            p.goto(f"http://127.0.0.1:{bridge.server_port}/ff7pe/tracker.html?lang=fr")
            p.locator("#alpha-continue").click()
            p.set_input_files("#source",[folder/"maps.json",folder/"tracker.json"])
            p.locator(".map-stage img").wait_for(timeout=14000)
            assert p.locator("#id").inner_text()==report["hash"]
            p.locator('.point[data-count="7"]').first.click()
            assert p.locator("#point-panel .group-btn").count()==7
            p.locator("#in").click()
            assert p.locator("#zoom").inner_text()=="1.5×"
            plan=generate(*parse_envelope(json.loads((folder/"seed.json").read_text())))
            speed=1.15
            with Disc(".tmp/pristine/ff7-3.bin") as disc, launch(
                    next(folder.glob("*.cue")),slug=slug,speed=speed) as step:
                p.locator("#connect").click()
                p.get_by_text("Compagnon local",exact=True).click()
                core=DuckPad(step,bridge.trace.parent,speed)
                w=Walk(core,plan,disc)
                w.start()
                w.steps("120 Triangle 330 Up Up Circle 260 @echoes")
                w.steps("Down "*7+"Circle 60 @link Start 450 @pilot")
                # The offline companion enforces a CSP without unsafe-eval.
                # Use element locators so tests run with the player's policy.
                p.locator("#status",has_text="Compagnon local").wait_for(timeout=15000)
                p.locator("#local").click()
                assert p.locator("#location").inner_text()=="Highwind"
                w.pilot()
                w.fly("kalm")
                p.locator("#location",has_text="Kalm").wait_for(timeout=15000)
                assert p.locator("#collected").inner_text()=="0 / 270"
                w.actor(10)
                w.g.shot("shard")
                assert w.checked()==1
                w.press()
                p.locator("#collected",has_text="1 / 270").wait_for(timeout=15000)
                assert p.locator('[data-id="kalm.ground.335"]').get_attribute('aria-pressed')=="true"
                q=p.locator("[data-area=church]")
                assert q.get_attribute("data-status")=="locked"
                p.locator('[data-key="Sector 5 Key"]').click()
                assert q.get_attribute("data-status")=="available"
                p.locator("#reset-sim").click()
                assert q.get_attribute("data-status")=="locked"
                p.locator('[data-tab="goals"]').click()
                assert "1 / 1" in p.locator(".target").inner_text()
        finally:
            bridge.shutdown()
            thread.join(5)


@browser
@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="requires user-provided NTSC-U disc")
def test_local_disc_audio_requires_consent(tab):
    p,url=tab
    p.add_init_script("""window.traces=[];
        window.AudioContext=class extends AudioContext{
          constructor(opts){super(opts);window.traces.push(this);}
        };
        const attach=AudioNode.prototype.connect;
        AudioNode.prototype.connect=function(dest,...args){
          if(this instanceof AudioWorkletNode && dest instanceof AudioDestinationNode){
            const meter=this.context.createAnalyser();
            attach.call(this,meter);
            window.peak=()=>{const a=new Float32Array(meter.fftSize);
                meter.getFloatTimeDomainData(a);return Math.max(...a.map(Math.abs));};
          }
          return attach.call(this,dest,...args);
        };""")
    p.reload()
    p.set_input_files("#skin-file",".tmp/pristine/ff7-2.bin")
    p.locator("html.psx").wait_for(state="attached")
    assert p.evaluate("window.traces.length")==0
    p.locator("#music").click()
    p.get_by_text("J’accepte",exact=True).click()
    def observed(expression):
        deadline=time.monotonic()+8
        while not p.evaluate(expression):
            assert time.monotonic()<deadline, expression
            p.wait_for_timeout(50)
    observed("window.peak && window.peak() > .001")
    p.locator("#music").click()
    observed("window.traces[0].state==='suspended'")
    p.locator("#music").click()
    observed("window.traces[0].state==='running'&&window.peak() > .001")
    for n in (1,2,3):
        p.locator("#skin-file").evaluate("(x)=>x.onchange=null")
        p.set_input_files("#skin-file",f".tmp/pristine/ff7-{n}.bin")
        meta=p.evaluate("""async()=>{
            const a=await import('./score.js');
            const sc=await a.readScore(document.querySelector('#skin-file').files[0]);
            const {Mixer}=await import('./mixer.js');
            const mix=new Mixer(sc,44100);
            const l=new Float32Array(44100),r=new Float32Array(44100);
            mix.render(l,r);
            return [sc.channels.length,sc.patches.size,Math.round(sc.duration),Math.max(...l)]
        }""")
        assert meta[:3]==[16,14,372] and 0.001<meta[-1]<1


@browser
def test_public_route_verification_without_a_server(tab):
    """Run the public workflow, including rejected plans and mystery draws."""
    from engine.settings import Invalid
    from engine.data import AREAS
    p,url=tab
    p.route("**/ff7pe/api/**",lambda route:route.fulfill(status=404))
    p.goto(url)
    p.wait_for_selector("#validation.good")
    assert "local" in p.locator("#validation").inner_text()
    assert not p.locator("#create").is_disabled()
    cases=[
        {"plando":{"items":{"temple.ground.600":"Keystone"}}},
        {"plando":{"items":{"kalm.ground.335":"Restore"}},"banned_materia":["Restore"]},
        {"plando":{"items":{"kalm.ground.335":"Ultima Weapon"}}},
        {"plando":{"bosses":{"reactor.boss.324":"Rufus","reactor.boss.364":"Rufus"}}},
        {"character_shops":True,"restricted_characters":["Vincent"],"plando":{"characters":{"kalm.shop.0":"Vincent"}}},
        {"goals":["shards"],"targets":{"shards":60},"include":["kalm","cosmo"]},
        {"exclude":["weapons"],"goals":["bosses"],"targets":{"bosses":39}},
        {"goals":["weapons","jenova"],"all_weapons":True,"bossmizer":True,"required":2},
        {"goals":["checks"],"targets":{"checks":500}},
        {"goals":["summons"],"no_summons":True},
        {"goals":["materia"],"no_materia":True},
        {"goals":["hybrid"],"hybrid_roster":9,"excluded_characters":["Cid"]},
        {"goals":["roster"],"targets":{"roster":9},"excluded_characters":["Barret"]},
        {"goals":["roster"],"recruitment":"Locations","duplicates":"Recruit copies"},
        {"goals":["rumors"],"targets":{"rumors":41},"exclude":["farm"]},
        {"goals":["heart"],"reward":"Black Materia","showdown":True,"zack_prayer":True,"exclude":["church"]},
        {"random_goals":True,"goals":["heart","visits"],"goal_count":1},
        {"pacifist":True,"goals":["chests"],"targets":{"chests":81}},
        {"pacifist":True,"goals":["checks"],"targets":{"checks":269}},
        {"safe":True,"exclude":["nibel"]},
        {"goals":["keys"],"keycards":"Separate","targets":{"keys":20}},
        {"goals":["visits"],"targets":{"visits":2},"turks":True,"sephiroth":True,
         "exclude":[a for a in list(AREAS) if AREAS[a].shop is not None and a not in ("kalm","farm")]},
        {"mystery":True,"weights":{"character_gating":{"true":1},"permadeath":{"true":1}}},
        {"mystery":True,"weights":{"goals":{"shards":1}}},
        {"recruitment":"Chests","avalanche":True,"character_gating":True,"key_shops":True,
         "restricted_characters":["Barret","Tifa","Yuffie"],"duplicates":"Recruit copies"},
    ]
    jobs=[]
    for i,opts in enumerate(cases):
        for race in [True,False]:
            jobs.append([f"QA {i}",opts|{"race":race}])
    for i in range(64):
        jobs.append([f"Aléatoire {i}",dict(race=bool(i%2),progressive_vehicles=True,
            random_goals=True,goal_count=3,required=2,goals=["visits","bosses","roster","shards","hybrid"],
            targets={"roster":9,"visits":41,"shards":26},excluded_characters=["Barret"],
            mystery=True,random_start=True,entrances="Decoupled",keycards="Separate",
            plando={"bosses":{"reactor.boss.324":"Rufus"}})])
    preview=p.evaluate("""async jobs=>{
        const {simulate}=await import("./seed.js");
        const outcomes=[];
        for(const [seed,o] of jobs){
            try{
                const r=await simulate(seed,o);
                if(r.race&&Object.keys(r).some(k=>!["hash","icons","race","version","configuration"].includes(k))) throw Error("race leak");
                outcomes.push(r.hash);
            }catch(e){outcomes.push("!"+e.message);}
        }
        return outcomes;
    }""",jobs)
    for (seed,opts),outcome in zip(jobs,preview,strict=True):
        try:plan=generate(seed,opts)
        except Invalid:
            assert outcome.startswith("!") and "race leak" not in outcome,(seed,opts,outcome)
        else:assert plan.seal==outcome,(seed,opts,outcome)
    assert any(x.startswith("!") for x in preview) and any(not x.startswith("!") for x in preview)

@browser
def test_race_map_reveals_only_seen_routes_and_hides_guest(tab):
    from psx.state import abi,arrival,offset
    from engine.data import AREAS
    from tracker.bridge import decode
    p,url=tab
    plan=generate("Race",dict(race=True,entrances="Decoupled",sephiroth=True,
        plando={"entrances":{"kalm":"rocket","farm":"nibel"}}))
    m=plan.manifest()|{"abi":abi(plan)}
    def frame(areas,team,extended=True):
        buf=bytearray(4096)
        buf[0x4f8:0x4fb]=bytes(team)
        buf[0xd74:0xd7a]=b"PE"+bytes.fromhex(plan.seal)
        for k in areas:
            b,mask=m["abi"]["areas"][k]
            buf[b]|=1<<mask
            buf[offset(*arrival(k))]=list(AREAS).index(plan.routes[k].origin)+1
        ranges=[(0x4f8,3),(0xbe4,8),(0xd04,118),(0xe64,64),(0xd8c,2)]
        if extended:ranges.append((0xeac,21))
        data=b"".join(buf[a:a+l] for a,l in ranges)
        crc=0
        for v in data:crc=(crc*33+v)&65535
        line=f"PE{3 if extended else 2}|{data.hex().upper()}|{crc:04X}"
        assert decode(line.encode())==data
        return line
    def attach(content):
        p.set_input_files("#static-log",{"name":"tty.log","mimeType":"text/plain","buffer":content.encode()})
    p.goto(url+"tracker.html")
    p.locator(".group-btn").first.wait_for()
    p.set_input_files("#source",{"name":"tracker.json","mimeType":"application/json","buffer":json.dumps(m).encode()})
    p.locator("#id").get_by_text(plan.seal).wait_for()
    assert p.locator("#locations [data-area^='?']").count()==41
    assert p.locator("#locations [data-area='rocket']").count()==0
    p.locator("[data-area='?kalm']").click()
    assert p.locator("#next-room").is_hidden()
    assert "0/7" not in p.locator("#locations").inner_text()
    attach(frame(["rocket"],[10,0,7]))
    p.locator("#locations [data-area='rocket']").wait_for()
    assert p.locator("#locations [data-area^='?']").count()==40
    assert p.locator("#team").inner_text()=="Cloud • Vincent"
    p.locator("[data-area='rocket']").click()
    assert "Entrée · Kalm" in p.locator("#locations").inner_text()
    attach(frame(AREAS,[10,255,255]))
    p.locator("#locations [data-area='nibel']").wait_for()
    assert p.locator("#team").inner_text()==""
    assert p.locator("#locations [data-area^='?']").count()==0
    p.locator("#disconnect").click()
    assert p.locator("#locations [data-area^='?']").count()==41

@browser
def test_alpha_remembers_continue_before_the_next_frame(tab):
    p,url=tab
    p.locator("#report-bug").click()
    # A new document may replace this one before a dialog's close event runs.
    seen=p.evaluate("""key=>{
        sessionStorage.removeItem(key);
        document.getElementById("alpha-continue").click();
        return sessionStorage.getItem(key);
    }""","pe.alpha."+VERSION)
    assert seen=="seen"
    p.goto(url+"tracker.html")
    p.locator("#tokens .token").first.wait_for()
    assert p.locator("#alpha").is_hidden()
    p.locator("#report-bug").click()
    p.keyboard.press("Escape")
    assert p.locator("#alpha").is_hidden()

@browser
def test_known_issues(tab):
    p,url=tab
    doc=(Path(__file__).resolve().parents[1]/"KNOWN_ISSUES.md").read_text()
    p.set_viewport_size({"width":375,"height":780})
    for page,lang,caption in (("","fr","Problèmes connus"),("tracker.html","en","Known Issues")):
        p.evaluate("sessionStorage.clear()")
        p.goto(url+page+"?lang="+lang)
        p.locator("#alpha button",has_text=caption).click()
        panel=p.locator("#known-issues[open]")
        assert panel.locator("h2").inner_text()==caption
        assert panel.locator("h3").count()==4
        assert panel.evaluate("d=>d.scrollWidth<=d.clientWidth")
        entries=panel.locator("p:has(strong)").all_text_contents()
        assert len(entries)>=11
        for entry in entries:
            assert entry in doc.replace("**","")
        p.keyboard.press("Escape")
        p.locator("#alpha-continue").click()
        p.locator("#show-issues").click()
        panel.locator(".title-row button").click()
        assert not panel.count()

@browser
def test_english_default_and_tracker_tutorial(tab):
    p,url=tab
    p.set_viewport_size({"width":375,"height":780})
    p.evaluate("localStorage.removeItem('pe.language')")
    for lang,title,live in (("en","Web tracker guide","Follow a local log"),
                            ("fr-CA","Guide du tracker web","Suivre un journal local")):
        p.goto(url)
        p.locator("#validation.good").wait_for()
        assert p.locator("html").get_attribute("lang")==lang
        assert p.locator(".tools .language-switch a").first.inner_text()=="EN"
        p.locator('[data-page="guide"]').click()
        p.locator("#guide button",has_text=title).click()
        assert p.locator("#guide .tracker-steps li").count()==6
        assert live in p.locator("#guide .tracker-steps").inner_text()
        p.locator(".tracker-guide + * a").last.click()
        p.locator("#token-tabs button").first.wait_for()
        assert p.locator("#instructions").inner_text()==title
        p.locator("#instructions").click()
        assert live in p.locator("#modal .tracker-steps").inner_text()
        assert p.locator("#modal").evaluate("m=>m.scrollWidth<=m.clientWidth")
        p.keyboard.press("Escape")
        if lang=="en":
            p.locator(".topnav .language-switch [lang=fr]").click()
            p.locator('html[lang="fr-CA"] #connect').wait_for()

@browser
def test_public_alpha_and_language(tab):
    p,url=tab
    p.route("**/ff7pe/api/**",lambda route:route.fulfill(status=404))
    p.evaluate("sessionStorage.clear()")
    p.goto(url)
    p.locator("#alpha[open]").wait_for()
    assert "Alpha publique" in p.locator("#alpha").inner_text()
    assert "l’aide de l’IA" in p.locator("#alpha .development-note").inner_text()
    for page in ("","tracker.html"):
        html=p.request.get(url+page).text()
        for code in ("fr","en"):
            assert f'href="?lang={code}"' in html
    assert p.locator("#alpha .language-switch a[aria-current]").inner_text()=="FR"
    assert p.locator("#alpha a[target]").first.get_attribute("href").endswith("issues/new?template=bug_report.yml")
    assert p.locator("#alpha a").last.get_attribute("href")=="https://discord.gg/wew3qaqPbB"
    p.locator("#validation.good").wait_for()
    before=p.locator("#hash").inner_text()
    p.locator("#alpha .language-switch [lang=en]").click()
    p.locator("html[lang=en] #alpha[open]").wait_for()
    assert "Public alpha" in p.locator("#alpha").inner_text()
    assert "AI assistance" in p.locator("#alpha .development-note").inner_text()
    p.locator("#alpha-continue").click()
    assert p.locator(".shell > .development-note").is_visible()
    p.locator("#validation.good").wait_for()
    assert p.locator("#hash").inner_text()==before
    assert p.locator("#create").inner_text()=="Export tournament"
    assert "out of" in p.locator(".mission-lead").inner_text()
    assert p.locator("#music").get_attribute("aria-pressed")=="false"
    p.locator('[data-section="Victoire"]').click()
    assert "Required reports" in p.locator("#sheet").inner_text()
    p.locator('[data-goal="shards"] summary').click()
    assert "Bring the shards" in p.locator("#sheet").inner_text()
    p.locator('[data-page="guide"]').click()
    guide=p.locator("#guide").inner_text()
    assert "If you get stuck" in guide and "Exploration → Dungeons" in guide
    assert "Finding your way aboard" in guide and "Decoupled" in guide
    assert "Requires Highwind" in guide and "fourth vehicle" in guide
    p.goto(url+"tracker.html")
    p.locator("html[lang=en] #token-tabs button").first.wait_for()
    assert not p.locator("#alpha").is_visible()
    p.locator("#report-bug").click()
    assert "Report a bug" in p.locator("#alpha").inner_text()
    p.keyboard.press("Escape")
    p.locator(".topnav .language-switch [lang=fr]").click()
    p.locator('html[lang="fr-CA"] #connect').wait_for()
    assert p.locator("#connect").inner_text()=="Relier l’émulateur"

@browser
def test_english_catalogue(tab):
    p,url=tab
    p.goto(url+"?lang=en")
    p.locator("#validation.good").wait_for()
    stats=p.evaluate("""async () => {
        const {C}=await import('./catalog.js');
        return [Object.values(C.fields).filter(f=>f.help && !/[éèàê]/.test(f.help)).length,
                Object.values(C.goals).filter(g=>g.name===g.fr && g.desc).length];
    }""")
    assert stats==[196,25]

@browser
@pytest.mark.parametrize("lang,width",[("en",1366),("fr",360)])
def test_objective_flow(tab,lang,width):
    p,url=tab
    p.set_viewport_size({"width":width,"height":820})
    p.goto(url+"?lang="+lang)
    p.locator('[data-section="Victoire"]').click()
    assert p.locator("[data-goal]").count()==3
    assert "2" in p.locator(".route-summary").inner_text()
    p.locator(".route-summary summary").click()
    assert "Bugenhagen" in p.locator(".route-summary").inner_text()
    p.locator("#field-random_goals button").click()
    draw=p.locator("#field-goal_count input")
    assert draw.get_attribute("max")=="3"
    draw.fill("1")
    draw.blur()
    required=p.locator("#field-required input")
    assert required.input_value()=="1" and required.get_attribute("max")=="1"
    p.locator("#pick-goals").click()
    p.locator('#modal input[type=search]').fill("Bugenhagen")
    assert p.locator("[data-pick]:visible").count()==2
    p.locator('#modal input[type=search]').fill("heart")
    p.locator('[data-pick="heart"]').click()
    p.locator("#modal .goal-actions .primary").click()
    assert p.locator("[data-goal]").count()==1
    assert not p.locator("#field-required").count()
    assert "Sephiroth" in p.locator(".route-summary").inner_text()
    p.locator("#pick-goals").click()
    p.locator('[data-pick="shards"]').click()
    p.locator("#modal .goal-actions .primary").click()
    assert not required.count()
    assert not p.locator("#field-goal_count").count()
    p.locator("#field-reward select").select_option("Black Materia")
    assert "Sephiroth" in p.locator(".route-summary").inner_text()
    p.locator("#field-showdown button").click()
    p.locator("#field-reward select").select_option("Victory")
    assert not p.locator("#field-showdown").count()
    p.locator("#validation.good").wait_for()
    p.locator("#pick-goals").click()
    p.locator('[data-pick="shards"]').click()
    assert p.locator("#modal .goal-actions .primary").is_disabled()
    p.keyboard.press("Escape")
    assert p.locator("[data-goal]").count()==1

@browser
def test_visible_numeric_limits(tab):
    p,url=tab
    p.locator('[data-section="Victoire"]').click()
    shards=p.locator('[data-goal="shards"] input')
    assert shards.get_attribute("max")=="60"
    assert "1 – 60" in p.locator('[data-goal="shards"] .range').inner_text()
    before=p.locator("#hash").inner_text()
    shards.fill("400")
    assert shards.input_value()=="60"
    shards.blur()
    p.wait_for_selector("#validation.good")
    assert before!=p.locator("#hash").inner_text()
    assert p.locator("#field-required input").get_attribute("max")=="3"
    p.locator("#pick-goals").click()
    p.locator('[data-pick="checks"]').click()
    p.locator("#modal .goal-actions .primary").click()
    assert int(p.locator('[data-goal="checks"] input').get_attribute("max"))<500
    p.locator('[data-section="Butin"]').click()
    monster=p.locator("#field-monster_box input")
    monster.fill("75")
    monster.blur()
    assert p.locator("#field-boss_box input").get_attribute("max")=="25"
    p.locator("#field-inventory button").click()
    p.locator("#modal .editor-row select").select_option("Restore")
    assert p.locator("#modal .range").inner_text()=="1 – 5"
    p.locator("#modal .editor-row input").fill("99")
    assert p.locator("#modal .editor-row input").input_value()=="5"
    p.keyboard.press("Escape")
    p.locator('[data-section="Équipe"]').click()
    assert p.locator("#field-start_count input").get_attribute("max")=="3"
    assert p.evaluate("""async ()=>{
        const m=await import("./seed.js");
        const {C}=await import("./catalog.js");
        const rejects=cfg=>{try{m.tournament("test",cfg);return false;}catch{return true;}};
        return Object.entries(C.fields).every(([k,f])=>f.kind!=="number"||
          [f.min-1,f.max+1,1.5].every(v=>rejects({[k]:v}))) &&
          Object.entries(C.goals).every(([k,g])=>rejects({targets:{[k]:g.maximum+1}})) &&
          rejects({weights:{exp:{"1005":1}}}) && rejects({inventory:{Potion:100}});
    }""")


def test_import_limits():
    from engine.catalog import FIELDS
    from engine.goals import GOALS
    from engine.settings import Invalid, parse_envelope
    doc=envelope("test",{})
    for key,field in FIELDS.items():
        if field["kind"]=="number":
            for bad in (field["min"]-1,field["max"]+1,1.5):
                with pytest.raises(Invalid):
                    parse_envelope({**doc,"settings":{key:bad}})
    for name,goal in GOALS.items():
        with pytest.raises(Invalid):
            parse_envelope({**doc,"settings":{"targets":{name:goal.maximum+1}}})
