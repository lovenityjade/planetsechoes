#!/bin/sh
set -eu
export PATH="$PS3DEV/bin:$PS3DEV/ppu/bin:$PATH"
root=$PWD
export D=$root/.tmp/ps3
python -m ps3.parity > "$D/expected.txt"
src="$root/.tmp/wasm/zopfli-0.4.3/zopfli/src/zopfli"
test -f "$src/zopfli.h" || { echo "Prepare the pinned sources with python wasm/prepare.py first"; exit 1; }
sh ps3/imaging.sh
extra=""
libs=""
if [ "${STUDIO:-0}" = 1 ]; then
    python ps3/assets.py
    node ps3/locale.mjs
    extra="-DSTUDIO"
    if [ "${PACKAGE:-0}" = 1 ]; then extra="$extra -DPACKAGE"; fi
    libs="-lrsx -lgcm_sys -lsysutil -lio"
fi
cd "$D/pyppu"
objects="Modules/mathmodule.o Modules/_struct.o Modules/_randommodule.o Modules/sha2module.o Modules/_hacl/Hacl_Hash_SHA2.o Modules/_json.o Modules/binascii.o Modules/zlibmodule.o Modules/_bisectmodule.o Modules/cjkcodecs/multibytecodec.o Modules/cjkcodecs/_codecs_jp.o"
make -k -j3 $objects
ppu-gcc $extra -I"$D" -std=gnu11 -O2 -ffunction-sections -fdata-sections -mcpu=cell \
    -I. -I../Python-3.14.6/Include -I"$PS3DEV/ppu/include" -I"$PS3DEV/portlibs/ppu/include" \
    -DNDEBUG -I"$src" "$root/ps3/pyqa.c" "$D/imaging.o" "$root/ps3/codecs.c" "$root/psx/sector.c" \
    "$root/psx/lz.c" "$root/wasm/codecs.c" "$src"/*.c $objects -L"$PS3DEV/portlibs/ppu/lib" -L"$PS3DEV/ppu/lib" \
    -Wl,--gc-sections libpython3.14.a -lcurl -lmbedtls -lmbedx509 -lmbedcrypto -lz -lnet -lsysmodule $libs -lrt -lsysfs -llv2 -lm -o ../pyqa.elf
cd "$D"
ppu-strip pyqa.elf
sprxlinker pyqa.elf
make_self pyqa.elf pyqa.self >pyself.log
cd "$root"
python - <<'PY'
import os,zipfile
from pathlib import Path
d=Path(os.environ['D'])
lib=d/'Python-3.14.6/Lib'
with zipfile.ZipFile(d/'stdlib.zip','w') as z:
    for path in sorted(lib.rglob('*.py')):
        rel=path.relative_to(lib)
        if len(rel.parts)==1 or rel.parts[0] in {'encodings','string','collections','re','json','importlib','pathlib','logging','urllib','compression','zipfile'}:
            if str(rel) == "hashlib.py":
                # Expose only the SHA-2 family statically linked into the PPU.
                src=path.read_text()
                a=src.index("__always_supported =")
                b=src.index("algorithms_guaranteed =",a)
                z.writestr(str(rel),src[:a]+"__always_supported = ('sha224','sha256','sha384','sha512')\n"+src[b:])
            else:
                z.write(path,str(rel))
    for path in sorted(Path('engine').glob('*.py')):
        z.write(path)
    modules=["pe_console","pe_image","pe_portraits","pe_writer"]
    if os.environ.get("STUDIO")=="1":
        modules.extend(["pe_settings","pe_menu","pe_app"])
        z.write(d/"en.json","en.json")
        z.write("web/assets/fonts/barlowsemicondensed-OFL.txt","BARLOW-LICENSE.txt")
        z.write("web/assets/fonts/chakrapetch-OFL.txt","CHAKRA-LICENSE.txt")
    else:
        modules.extend(["parity","probe"])
    for module in modules:
        z.write(f"ps3/{module}.py",f"{module}.py")
    for path in sorted(Path("psx").rglob("*.py")):
        z.write(path)
    z.write(d.parent/"wasm/zopfli-0.4.3/zopfli/COPYING","ZOPFLI-LICENSE.txt")
    z.write(d/"pillow-13.0.0/LICENSE","PILLOW-LICENSE.txt")
    z.write(d/"logo.rgb","logo.rgb")
    import json
    from psx.native import MODULES, payload, OUT
    from elftools.elf.elffile import ELFFile
    symbols={}
    for name in MODULES:
        z.writestr("native/"+name+".code",payload(name))
        with (OUT/(name+".elf")).open("rb") as f:
            tab=ELFFile(f).get_section_by_name(".symtab")
            symbols[name]={s.name:s["st_value"] for s in tab.iter_symbols() if s.name}
    z.writestr("symbols.json",json.dumps(symbols))
    z.write("psx/ff7/LICENSE","psx/ff7/LICENSE")
    z.write(lib.parent/'LICENSE','LICENSE.txt')
PY
