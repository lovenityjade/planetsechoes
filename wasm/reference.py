"""Generate private, version-matched Linux references without the browser adapter."""
from pathlib import Path
import zlib
import PIL
from engine.settings import envelope
from psx.build import build

if PIL.__version__ != "12.2.0" or zlib.ZLIB_RUNTIME_VERSION != "1.3.1":
    raise SystemExit("Use Pillow 12.2.0 and standard zlib 1.3.1 for the browser comparison")
for name,cfg in (
    ("base",envelope("P0 reference",{})),
    ("race",envelope("P0 private",dict(race=True,entrances="Decoupled",spoilers="Full",random_shops=True)))
):
    folder=Path(".tmp/wasm/pilref")/name
    print(build(sorted(Path(".tmp/pristine").glob("ff7-?.bin")),folder,cfg["seed"],cfg["settings"])["sha256"])
