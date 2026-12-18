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
python - "$dir" <<'PY'
from pathlib import Path
import sys
root=Path(sys.argv[1])
required={"PARAM.SFO","ICON0.PNG","USRDIR/EBOOT.BIN","USRDIR/roots.pem"}
lib=root/"USRDIR/py314"
for p in root.rglob("*"):
    if p.is_symlink():
        raise ValueError(p)
    if p.is_dir():
        continue
    rel=p.relative_to(root).as_posix()
    if rel in required:
        required.remove(rel)
    elif not p.is_relative_to(lib) or (
        p.suffix not in {".py",".code",".txt"} and
        p.name not in {"en.json","symbols.json","logo.rgb","LICENSE"}):
        raise ValueError(p)
    elif p.name in {"probe.py","parity.py"} or p.stat().st_size>2000000:
        raise ValueError(p)
if required:
    raise ValueError(required)
PY
out="$dir.pkg"
pkg --contentid "$content" "$dir/" "$out" >studio-pkg.log
package_finalize "$out"
sha256sum "$out"
