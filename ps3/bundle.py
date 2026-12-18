"""Assemble a private test archive from the audited RPCS3 installation."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo
import sys

from .package_check import check

ROOT = Path(__file__).resolve().parent
REV = "04j"
NAME = "Planets-Echoes-Preview-" + REV
EXPECTED = "37c130b5842e92bc50f9c7d43d9c3b6b3170a37493479efde826c7ca19995614"
NOTICES = ("README.md", "CURL.txt", "MBEDTLS.txt", "PSL1GHT.txt", "ZLIB.txt")


def bundle(stage, installed):
    pkg = stage.with_name(stage.name + ".pkg").read_bytes()
    if sha256(pkg).hexdigest() != EXPECTED:
        raise ValueError("Package does not match the tested preview")
    print(check(stage, installed), "package entries checked")
    guide = (ROOT / "PLAY.md").read_text(encoding="utf-8")
    repo = "https://github.com/lovenityjade/planetsechoes/blob/main/"
    guide = guide.replace("](VALIDATION.md)", f"]({repo}ps3/VALIDATION.md)")
    guide = guide.replace("](../KNOWN_ISSUES.md)", f"]({repo}KNOWN_ISSUES.md)")
    files = {NAME + ".pkg": pkg, "PLAY.md": guide.encode()}
    for name in NOTICES:
        files["notices/" + name] = (ROOT / "notices" / name).read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items()
    ).encode()
    out = BytesIO()
    with ZipFile(out, "w") as archive:
        for name, data in files.items():
            archive.writestr(ZipInfo(name), data)
    with ZipFile(out) as archive:
        if archive.namelist() != list(files) or any(
            archive.read(name) != data for name, data in files.items()
        ):
            raise ValueError("Archive verification failed")
    return out.getvalue()


if __name__ == "__main__":
    stage, installed = map(Path, sys.argv[1:])
    data = bundle(stage, installed)
    target = stage.parent / (NAME + ".zip")
    with target.open("xb") as stream:
        stream.write(data)
    if target.read_bytes() != data:
        raise ValueError("Archive readback failed")
    print(sha256(data).hexdigest(), target.name)
