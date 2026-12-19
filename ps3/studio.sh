#!/bin/sh
# Create a fresh, private release candidate with no prebuilt game layout.
set -eu
export PATH="$PS3DEV/bin:$PS3DEV/ppu/bin:$PATH"
export STUDIO=1 PACKAGE=1
sh ps3/pyqa.sh
cd .tmp/ps3
id=PECH00003
content="UP0001-${id}_00-0000000000000000"
dir=$(mktemp -d studio.XXXXXXXX)
mkdir -p "$dir/USRDIR/py314"
unzip -q stdlib.zip -d "$dir/USRDIR/py314"
awk '/^# ISRG Root X[12]$/{p=1;next}p{print}/END CERTIFICATE/{p=0}' "${CA_BUNDLE:-/etc/ssl/certs/ca-bundle.crt}" >"$dir/USRDIR/roots.pem"
test "$(grep -c 'BEGIN CERTIFICATE' "$dir/USRDIR/roots.pem")" = 2
cp ICON0.PNG "$dir/"
make_self_npdrm pyqa.elf "$dir/USRDIR/EBOOT.BIN" "$content" >studio-self.log
sfo --title "Planet's Echoes" --appid "$id" -f "$PS3DEV/bin/sfo.xml" "$dir/PARAM.SFO"
(cd ../.. && python -m ps3.package_check --stage-notices ".tmp/ps3/$dir")
out="$dir.pkg"
pkg --contentid "$content" "$dir/" "$out" >studio-pkg.log
package_finalize "$out"
sha256sum "$out"
