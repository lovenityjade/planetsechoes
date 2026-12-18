#!/bin/sh
set -eu
D=$PWD/.tmp/ps3
P=$PS3DEV/portlibs/ppu
export PATH="$PS3DEV/bin:$PS3DEV/ppu/bin:$PATH"
mkdir -p "$D"
PYTHONPATH=. python ps3/assets.py
app=${1:-main}
ppu-gcc -O3 -mcpu=cell -Wall -Wextra -I"$PS3DEV/ppu/include" -I"$D" -I"$P/include" ps3/$app.c -L"$P/lib" -lmbedcrypto -lz -lrsx -lgcm_sys -lsysutil -lio -llv2 -lm -o "$D/$app.elf"
cd "$D"
ppu-strip "$app.elf"
sprxlinker "$app.elf"
make_self "$app.elf" "$app.self" >self.log

if [ "$app" = main ]; then
    id=PECH00001
    content="UP0001-${id}_00-0000000000000000"
    mkdir -p release/USRDIR
    cp ICON0.PNG release/
    make_self_npdrm main.elf release/USRDIR/EBOOT.BIN "$content" >npdrm.log
    sfo --title "Planet's Echoes" --appid "$id" -f "$PS3DEV/bin/sfo.xml" release/PARAM.SFO
    pkg --contentid "$content" release/ Planets-Echoes.pkg >pkg.log
    package_finalize Planets-Echoes.pkg
fi
