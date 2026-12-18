"""Offline, read-only Planet's Echoes companion.

Only expose the packaged, static UI and the last complete tracker frame. The file
chosen at launch is never addressable via HTTP. No emulator control port.
"""
import argparse
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
WEB = ROOT.parent / "web"
PORT = 17877
FRAME = re.compile(rb"PE([23])\|([A-F0-9]{390}(?:[A-F0-9]{42})?)\|([A-F0-9]{4})")
ASSETS = {"tracker.html","tracker.js","tracker.css","site.css","site.js","catalog.js","locale.js","disc.js",
          "seed.js","progression.js","trace.js","score.js","mixer.js","assets/planets-echoes.png","assets/fonts/ChakraPetch-SemiBold.ttf",
          "assets/fonts/BarlowSemiCondensed-Medium.ttf","index.html","app.js","music.js","settings.js","transfer.js","runner.js"}

def decode(raw):
    match = FRAME.fullmatch(raw)
    if not match:raise ValueError("Bad frame")
    payload = bytes.fromhex(match[2].decode("ascii"))
    if len(payload)!=(216 if match[1]==b"3" else 195):raise ValueError("Bad frame length")
    checksum = 0
    for n in payload:checksum = (checksum * 33 + n) & 65535
    if checksum != int(match[3],16) or payload[123:125] != b"PE":
        raise ValueError("Checksum or version mismatch")
    return payload

def state(path):
    try:
        with path.open("rb") as source:
            size = source.seek(0,2)
            source.seek(max(0,size-32768))
            tail = source.read(32768)
        stamp = int(path.stat().st_mtime*1000)
        for frame in reversed(list(FRAME.finditer(tail))):
            try:decode(frame[0])
            except ValueError:continue
            return dict(status="ok",frame=frame[0].decode("ascii"),time=stamp)
    except OSError:pass
    return dict(status="waiting")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        hosts=(f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")
        if self.headers.get("Host") not in hosts:return self.send_error(403)
        if self.headers.get("Origin") and self.headers["Origin"] not in ["http://"+h for h in hosts]:
            return self.send_error(403)
        name=self.path.split("?")[0].removeprefix("/")
        if name in ("","ff7pe"):
            self.send_response(302)
            self.send_header("Location","/ff7pe/tracker.html")
            self.end_headers()
            return
        if not name.startswith("ff7pe/"):return self.send_error(404)
        name=name[6:] or "index.html"
        if name=="state":
            body=json.dumps(state(self.server.trace)).encode()
            mime="application/json"
        elif name in ASSETS and (WEB/name).resolve()==WEB/name and (WEB/name).is_file():
            body=(WEB/name).read_bytes()
            mime=mimetypes.guess_type(name)[0] or "application/octet-stream"
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):pass

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--log",type=Path,default=ROOT/"live.log",help="DuckStation TTY log or BizHawk live.log")
    cli.add_argument("--port",type=int,default=PORT)
    args=cli.parse_args()
    path=args.log.resolve()
    if path.exists() and not path.is_file():cli.error("Expected a regular log file")
    with ThreadingHTTPServer(("127.0.0.1",args.port), Handler) as server:
        server.trace=path
        print(f"http://127.0.0.1:{server.server_port}/ff7pe/tracker.html",flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass

if __name__=="__main__":main()

