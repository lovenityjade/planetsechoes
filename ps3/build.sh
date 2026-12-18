#!/bin/sh
set -eu
D=$PWD/.tmp/ps3
P=$PS3DEV/portlibs/ppu
export PATH="$PS3DEV/bin:$PS3DEV/ppu/bin:$PATH"
mkdir -p "$D"
export PYTHONPATH=.
python ps3/assets.py
flags=""
if [ "${CONSOLE:-0}" = 1 ]; then
    python -m ps3.profile
    flags="-DCONSOLE psx/lz.c psx/sector.c"
fi
app=${1:-main}
ppu-gcc $flags -O3 -mcpu=cell -Wall -Wextra -I"$PS3DEV/ppu/include" -I"$D" -I"$P/include" ps3/$app.c -L"$P/lib" -lcurl -ljson-c -lmbedtls -lmbedx509 -lmbedcrypto -lz -lnet -lsysmodule -lrsx -lgcm_sys -lsysutil -lio -llv2 -lm -o "$D/$app.elf"
cd "$D"
ppu-strip "$app.elf"
sprxlinker "$app.elf"
make_self "$app.elf" "$app.self" >self.log

if [ "$app" = main ]; then
    if [ "${CONSOLE:-0}" = 1 ]; then
        id=PECH00002
        mkdir -p private/USRDIR
        cp offline.pek private/USRDIR/
        awk '/^# ISRG Root X[12]$/{p=1;next}p{print}/END CERTIFICATE/{p=0}' "${CA_BUNDLE:-/etc/ssl/certs/ca-bundle.crt}" >private/USRDIR/roots.pem
        test -s private/USRDIR/roots.pem
        cp ICON0.PNG private/
        content="UP0001-${id}_00-0000000000000000"
        make_self_npdrm main.elf private/USRDIR/EBOOT.BIN "$content" >npdrm.log
        sfo --title "Planet's Echoes - Online" --appid "$id" -f "$PS3DEV/bin/sfo.xml" private/PARAM.SFO
        pkg --contentid "$content" private/ Planets-Echoes-Online.pkg >pkg.log
        package_finalize Planets-Echoes-Online.pkg
        exit
    fi
    id=PECH00001
    content="UP0001-${id}_00-0000000000000000"
    mkdir -p release/USRDIR
    cp ICON0.PNG release/
    make_self_npdrm main.elf release/USRDIR/EBOOT.BIN "$content" >npdrm.log
    sfo --title "Planet's Echoes" --appid "$id" -f "$PS3DEV/bin/sfo.xml" release/PARAM.SFO
    pkg --contentid "$content" release/ Planets-Echoes.pkg >pkg.log
    package_finalize Planets-Echoes.pkg
fi
