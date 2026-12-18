"""Private end-to-end smoke test using three user-owned tracks and a reference build."""
import hashlib, json, socket, threading, time, zipfile, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
import uvicorn
from engine.settings import envelope
from server.app import create_app

def compare_maps(x,y):
    import base64, io
    from PIL import Image
    def pixels(m):
        with Image.open(io.BytesIO(base64.b64decode(m.pop("image").split(",")[1]))) as img:
            return img.size,img.convert("RGBA").tobytes()
    for key,m in x["maps"].items():
        assert pixels(m)==pixels(y["maps"][key]),key
    assert x==y


root = Path(".tmp/wasm")
race = "--race" in sys.argv
base = root/"pilref" / ("race" if race else "base")
seal = "54A96487" if race else "FDF8DACF"
cfg = envelope("P0 private", dict(race=True, entrances="Decoupled", spoilers="Full", random_shops=True)) if race else envelope("P0 reference", {})
app = create_app(root/"jobs")
server = uvicorn.Server(uvicorn.Config(app,access_log=False,log_level="warning"))
with socket.socket() as sock, sync_playwright() as pw:
    sock.bind(("127.0.0.1",0))
    url = f"http://127.0.0.1:{sock.getsockname()[1]}/ff7pe/"
    thread = threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
    thread.start()
    with pw.chromium.launch_persistent_context(str((root/"profile").resolve()),accept_downloads=True) as browser:
        p = browser.new_page()
        p.set_default_timeout(9000)
        p.on("pageerror",lambda e:print("JS",str(e)[:500]))
        p.on("console",lambda m:print(m.text[-450:]) if m.type=="error" else None)
        p.add_init_script("""window.showSaveFilePicker=async()=>window.dest=await
            (await navigator.storage.getDirectory()).getFileHandle("test.zip",{create:true})""")
        writes = []
        p.on("request",lambda r:writes.append((r.url,len(r.post_data_buffer or b""))) if r.method=="POST" else None)
        p.goto(url+("?lang=fr" if race else "?lang=en"))
        p.locator("#alpha-continue").click()
        p.wait_for_selector("#validation.good")
        p.set_input_files("#import-file",{"name":"seed.json","mimeType":"application/json","buffer":json.dumps(cfg).encode()})
        try:
            p.locator("#hash",has_text=seal).wait_for()
            p.locator("#pc-build").click()
            p.locator("#modal .primary").click()
            p.set_input_files("#pc-files",sorted(Path(".tmp/pristine").glob("ff7-?.bin"),reverse=True))
            p.locator("#pc-start").click()
            start=time.monotonic()
            while not p.locator("#pc-save").count():
                p.wait_for_timeout(1500)
                print(round(time.monotonic()-start),p.locator("#dialog-inner").inner_text()[:90])
                assert time.monotonic()-start<300 and p.locator("progress,#pc-save").count()
            p.locator("#pc-save").click()
            p.locator("#pc-save").wait_for(state="detached",timeout=120000)
            print(writes)
            assert writes[-1][0]==url+"api/v2/patch" and all(n<65536 for _,n in writes)
            with p.expect_download() as d:
                p.evaluate("""async()=>{const a=document.createElement('a');
                a.href=URL.createObjectURL(await window.dest.getFile());a.download='qa.zip';a.click()}""")
            d.value.save_as(root/"result.zip")
            p.evaluate("async()=>await (await navigator.storage.getDirectory()).removeEntry('test.zip')")
            with zipfile.ZipFile(root/"result.zip") as z:
                assert set(z.namelist())=={f.name for f in base.iterdir()}
                for name in z.namelist():
                    with z.open(name) as a,(base/name).open('rb') as b:
                        print(name)
                        if name=="maps.json":
                            compare_maps(json.load(a),json.load(b))
                        else:
                            assert hashlib.file_digest(a,"sha256").digest()==hashlib.file_digest(b,"sha256").digest(),name
        finally:
            print(p.locator("#hash").inner_text(),p.locator("#dialog-inner").inner_text()[:500])
            server.should_exit=True
            thread.join(10)
