"""Stage a self-contained generator from a tested build, with no player data."""
from hashlib import sha256
from importlib.metadata import distribution
from pathlib import Path
import json
import os
import shutil
import sys

from psx.native import MODULES, payload
from .jobs import ROOT, CHUNK_BYTES, DEFAULT_MEDIA

RUNTIME = """
annotated-doc annotated-types anyio click fastapi h11 idna numpy opentelemetry-api
pillow pydantic pydantic-core pyelftools starlette typing-extensions typing-inspection
uvicorn zopfli
""".split()

def verification_table(directory):
    # Compute only one-way chunk checksums on the private build machine. No
    # original bytes are ever copied to, or required in, the service release.
    chunks = []
    for n, (size, checksum) in enumerate(DEFAULT_MEDIA, 1):
        track = directory/f"ff7-{n}.bin"
        if track.stat().st_size != size:
            raise ValueError(f"Unexpected size for disc {n}")
        digest = sha256()
        parts = []
        with track.open("rb") as source:
            while block := source.read(CHUNK_BYTES):
                digest.update(block)
                parts.append(sha256(block).hexdigest())
        if digest.hexdigest() != checksum:
            raise ValueError(f"Unexpected SHA-256 for disc {n}")
        chunks.append(parts)
    return chunks

def export(out):
    out = out.resolve()
    if out.parent != ROOT/".tmp":
        raise ValueError("Use a fresh directory directly under .tmp")
    out.mkdir(mode=0o700)
    def copy(src, name):
        if src.is_symlink() or not src.is_file() or src.resolve()!=src:
            raise ValueError(f"Unexpected file {src}")
        dst = out/name
        if not dst.resolve().is_relative_to(out) or dst.exists():
            raise ValueError(f"Invalid release path {name}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src,dst)

    for module in ("engine", "psx", "server"):
        for src in sorted((ROOT/module).rglob("*.py")):
            copy(src,src.relative_to(ROOT))
    logo = Path("web/assets/planets-echoes.png")
    copy(ROOT/logo,logo)
    for name in MODULES:
        payload(name)
        for ext in (".code",".elf"):
            obj = ROOT/".tmp/native"/(name+ext)
            copy(obj,obj.relative_to(ROOT))
    copy(ROOT/".tmp/libsector.so",".tmp/libsector.so")
    for name in RUNTIME:
        dist = distribution(name)
        for rel in dist.files:
            if rel.is_absolute() or ".." in rel.parts or "__pycache__" in rel.parts:
                continue
            if rel.suffix in (".pyc", ".pyo") or "tests" in rel.parts:
                continue
            source = Path(dist.locate_file(rel))
            if not source.resolve().is_relative_to(ROOT/".tmp/venv"):
                raise ValueError("Build from the project virtualenv")
            # Fedora virtualenvs symlink lib64 to lib. Allow the venv alias,
            # but reject symlinked files and anything outside that environment.
            copy(source.parent.resolve()/source.name,Path(".tmp/deps")/rel)
    table = verification_table(ROOT/".tmp/pristine")
    (out/".tmp/chunks.json").write_text(json.dumps(table),encoding="ascii")
    for path in sorted(out.rglob("*")):
        if path.is_file():
            print(sha256(path.read_bytes()).hexdigest(),"",str(path.relative_to(out)))

if __name__ == "__main__":
    os.umask(0o077)
    export(Path(sys.argv[1]))
