"""Produce a small allowlisted static website, never a working directory."""
from pathlib import Path
import hashlib
import os
import re
import sys

from . import wasm
from .app import WEB, ASSETS, ROOT
from engine.export import TARGET, source

def export(out:Path, *, browser=False):
    if TARGET.read_text(encoding="utf8")!=source():
        raise ValueError("Stale catalogue")
    if not out.resolve().is_relative_to(ROOT/".tmp"):
        raise ValueError("Stage under .tmp")
    out.mkdir(mode=0o755,parents=True,exist_ok=False)
    assets={}
    for name in sorted(ASSETS):
        src=WEB/name
        if src.resolve()!=src or not src.is_file() or src.stat().st_size>2*1024**2:
            raise ValueError(f"Unexpected asset {src}")
        data=src.read_bytes()
        if src.suffix in (".html",".css",".js"):
            text=data.decode("utf8")
            if "<svg" in text.lower() or "data:image/png;base64,"+"iVBORw0KGgo" in text and name!="tracker.js":
                raise ValueError("Do not embed game graphics")
        assets[name]=data

    if browser:
        if not wasm.installed():
            raise ValueError("Build the WebAssembly runtime with make wasm first")
        for name in sorted(wasm.FILES):
            assets["wasm/"+name]=(wasm.RUNTIME/name).read_bytes()

    # Give the entire module graph a common cache key, including nested imports.
    digest=hashlib.sha256()
    for name,data in assets.items():
        digest.update(name.encode()+b"\0"+hashlib.sha256(data).digest())
    version=digest.hexdigest()[:16]
    reference=re.compile(r'"(\./)?([\w-]+\.(?:js|css))"')
    def versioned(match):
        prefix,name=match.groups()
        if name not in assets:
            raise ValueError(f"Missing static dependency {name}")
        return f'"{prefix or ""}{name}?v={version}"'

    hashes=[]
    for name,data in assets.items():
        target=out/name
        if name in ASSETS and name.endswith((".html",".js")):
            data=reference.sub(versioned,data.decode("utf8")).encode("utf8")
        target.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o644)
        hashes.append(hashlib.sha256(data).hexdigest()+"  "+name)
    return "\n".join(hashes)+"\n"

if __name__=="__main__":
    os.umask(0o022)
    sys.stdout.write(export(Path(sys.argv[1]),browser="--wasm" in sys.argv[2:]))

