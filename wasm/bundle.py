"""Build a self-hosted WASM distribution in .tmp, without access to discs."""
import hashlib,json,shutil,zipfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from psx.native import MODULES,payload,OUT

root=Path(".tmp/wasm")
out=root/"runtime"
pkg=root/"package"
for notice in ("PYODIDE-LICENSE.txt","PYTHON-LICENSE.txt"):
    shutil.copyfile(root/notice,out/notice)
for name in ("pyodide.mjs","pyodide.asm.mjs","pyodide.asm.wasm","python_stdlib.zip","pyodide-lock.json"):
    shutil.copyfile(pkg/name,out/name)
lock=json.loads((pkg/"pyodide-lock.json").read_bytes())
for key in ("numpy","pillow"):
    p=lock["packages"][key]
    src=root/"vendor"/p["file_name"]
    if hashlib.sha256(src.read_bytes()).hexdigest()!=p["sha256"]:
        raise ValueError(key)
    shutil.copyfile(src,out/src.name)
shutil.copyfile("wasm/worker.js",out/"worker.js")
shutil.copyfile(root/"zopfli-0.4.3/zopfli/COPYING",out/"ZOPFLI-LICENSE.txt")
with zipfile.ZipFile(out/"engine.zip","w",zipfile.ZIP_DEFLATED) as z:
    for base in ("engine","psx","psx/ff7"):
        for f in sorted(Path(base).glob("*.py")):
            z.write(f)
    z.write("psx/ff7/LICENSE")
    z.write("web/assets/planets-echoes.png")
    z.write("wasm/pe_browser.py","pe_browser.py")
    symbols={}
    for name in MODULES:
        z.writestr(".tmp/native/"+name+".code",payload(name))
        with (OUT/(name+".elf")).open("rb") as f:
            tab=ELFFile(f).get_section_by_name(".symtab")
            symbols[name]={s.name:s["st_value"] for s in tab.iter_symbols() if s.name}
    z.writestr("symbols.json",json.dumps(symbols))
print("WASM runtime bytes",sum(f.stat().st_size for f in out.iterdir()))
