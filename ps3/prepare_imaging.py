"""Download the same Pillow release as the reference, only for compilation."""
from pathlib import Path
import hashlib
import tarfile
import urllib.request

base = Path(".tmp/ps3")
base.mkdir(parents=True, exist_ok=True)
archive = base / "pillow.tar.gz"
url = "https://files.pythonhosted.org/packages/ce/a4/9cc30690a394a8305e8be4c9036aa16d0dfddadd09079860b582f562496d/pillow-13.0.0.tar.gz"
if not archive.exists():
    with urllib.request.urlopen(url, timeout=90) as response:
        archive.write_bytes(response.read())
if hashlib.sha256(archive.read_bytes()).hexdigest() != "cdcd1ba258178f7356d74170c9a81ba4eab6a5d55748bc402a5a2a6fe6be3510":
    raise ValueError("Invalid Pillow source archive")
with tarfile.open(archive) as tar:
    tar.extractall(base, members=(m for m in tar if "/src/libImaging/" in m.name or m.name.endswith("/LICENSE")), filter="data")
# The public WebAssembly writer uses Pillow 12.2, which always filters
# horizontally first. Pillow 13 reverses the passes on tall fields, changing
# intermediate 8-bit rounding and the palette of 16 reference maps.
resample = base / "pillow-13.0.0/src/libImaging/Resample.c"
source = resample.read_text()
start = source.index("    // If height is being scaled down")
end = source.index("    if ((need_horizontal", start)
resample.write_text(source[:start] + "    int horizontal_first = 1;\n" + source[end:])
# Pre-render the project logo on black. The original sword comes from the
# local, checksum-verified menu texture at runtime.
from PIL import Image
with Image.open("web/assets/planets-echoes.png") as logo:
    canvas = Image.new("RGB", (200, 200))
    mark = logo.convert("RGBA").resize((200, 100), Image.Resampling.LANCZOS)
    canvas.paste(mark, (0, 5), mark)
    (base / "logo.rgb").write_bytes(canvas.tobytes())
