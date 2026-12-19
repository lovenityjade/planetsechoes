"""Check the PS3 payload against its inputs without scanning any game directory."""
from hashlib import sha256
import json
import os
from pathlib import Path
import tarfile

BUILD = Path(".tmp/ps3")
PY = "Python-3.14.6"
PREFIX = "USRDIR/py314/"
LIBS = {"encodings", "string", "collections", "re", "json", "importlib",
        "pathlib", "logging", "urllib", "compression", "zipfile"}
APP = ("pe_console", "pe_image", "pe_portraits", "pe_writer", "pe_settings",
       "pe_menu", "pe_app")
NOTICES = ("README.md", "CURL.txt", "MBEDTLS.txt", "PSL1GHT.txt", "ZLIB.txt",
           "NEWLIB.txt", "GCC-RUNTIME.txt", "GPL-3.0.txt")


def notice_files():
    for name in NOTICES:
        path = Path(__file__).with_name("notices") / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing notice {name}")
        yield "USRDIR/notices/" + name, path.read_bytes()


def stage_notices(root):
    (root / "USRDIR/notices").mkdir()
    for name, data in notice_files():
        with (root / name).open("xb") as out:
            out.write(data)


def python_sources():
    archive = BUILD / (PY + ".tar.xz")
    if sha256(archive.read_bytes()).hexdigest() != "143b1dddefaec3bd2e21e3b839b34a2b7fb9842272883c576420d605e9f30c63":
        raise ValueError("Unexpected Python source archive")
    with tarfile.open(archive, "r|xz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            if entry.name == PY + "/LICENSE":
                yield "LICENSE.txt", tar.extractfile(entry).read()
            if not entry.name.startswith(PY + "/Lib/") or not entry.name.endswith(".py"):
                continue
            name = entry.name.removeprefix(PY + "/Lib/")
            if "/" in name and name.split("/")[0] not in LIBS:
                continue
            data = tar.extractfile(entry).read()
            if name == "hashlib.py":
                a = data.index(b"__always_supported =")
                b = data.index(b"algorithms_guaranteed =", a)
                data = data[:a] + b"__always_supported = ('sha224','sha256','sha384','sha512')\n" + data[b:]
            yield name, data


def payload_files():
    from elftools.elf.elffile import ELFFile
    from psx.native import MODULES, OUT, payload
    from PIL import Image
    yield from python_sources()
    for name in Path("ps3/runtime-files.txt").read_text().splitlines():
        yield name, Path(name).read_bytes()
    for name in APP:
        yield name + ".py", Path("ps3", name + ".py").read_bytes()
    for name, source in {
        "en.json": BUILD / "en.json",
        "psx/ff7/LICENSE": Path("psx/ff7/LICENSE"),
        "BARLOW-LICENSE.txt": Path("web/assets/fonts/barlowsemicondensed-OFL.txt"),
        "CHAKRA-LICENSE.txt": Path("web/assets/fonts/chakrapetch-OFL.txt"),
        "ZOPFLI-LICENSE.txt": BUILD.parent / "wasm/zopfli-0.4.3/zopfli/COPYING",
        "PILLOW-LICENSE.txt": BUILD / "pillow-13.0.0/LICENSE",
    }.items():
        yield name, source.read_bytes()
    with Image.open("web/assets/planets-echoes.png") as image:
        canvas = Image.new("RGB", (200, 200))
        mark = image.convert("RGBA").resize((200, 100), Image.Resampling.LANCZOS)
        canvas.paste(mark, (0, 5), mark)
        yield "logo.rgb", canvas.tobytes()
    symbols = {}
    for name in MODULES:
        with (OUT / (name + ".elf")).open("rb") as stream:
            elf = ELFFile(stream)
            data = elf.get_section_by_name(".payload").data()
            if data != payload(name):
                raise ValueError("Native module and ELF differ")
            symbols[name] = {s.name:s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols() if s.name}
            yield "native/" + name + ".code", data
    yield "symbols.json", json.dumps(symbols).encode()


def inventory(root):
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Invalid package root")
    files = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("Unexpected link")
        if path.is_dir():
            continue
        if not path.is_file() or path.stat().st_size > 8000000:
            raise ValueError("Unexpected package entry")
        files[path.relative_to(root).as_posix()] = path
    return files


def packaged_eboot(data):
    # PSL1GHT tools/sfo_pkg/pkg.c rounds EBOOT size minus 0x30 up to
    # a 64-byte boundary and appends only zeros to the reported size.
    return data + bytes((0x30 - len(data)) % 64)


def check(root, installed=None):
    files = inventory(root)
    required = {"PARAM.SFO", "ICON0.PNG", "USRDIR/EBOOT.BIN", "USRDIR/roots.pem"}
    for key, data in notice_files():
        if key not in files or files[key].read_bytes() != data:
            raise ValueError(f"Missing or modified notice {key}")
        required.add(key)
    for name, data in payload_files():
        key = PREFIX + name
        if key in required or key not in files or files[key].read_bytes() != data:
            raise ValueError(f"Missing, repeated or changed runtime module {name}")
        required.add(key)
    if files.keys() != required:
        raise ValueError("Unexpected or missing package files")
    if files["ICON0.PNG"].read_bytes() != (BUILD / "ICON0.PNG").read_bytes():
        raise ValueError("Unexpected icon")
    if b"PECH00003" not in files["PARAM.SFO"].read_bytes():
        raise ValueError("Unexpected title ID")
    bundle = Path(os.environ.get("CA_BUNDLE", "/etc/ssl/certs/ca-bundle.crt"))
    import re
    certs = re.findall(rb"^# ISRG Root X[12]\n(-----BEGIN CERTIFICATE-----\n.*?-----END CERTIFICATE-----\n)", bundle.read_bytes(), re.M | re.S)
    if len(certs) != 2 or b"".join(certs) != files["USRDIR/roots.pem"].read_bytes():
        raise ValueError("Unexpected TLS roots")
    if installed:
        other = inventory(installed)
        if other.keys() != files.keys():
            raise ValueError("Installed file list differs")
        for name, path in files.items():
            actual, expected = other[name].read_bytes(), path.read_bytes()
            if name == "USRDIR/EBOOT.BIN":
                expected = packaged_eboot(expected)
            if actual != expected:
                raise ValueError(f"Installed file differs from candidate: {name}")
    return len(files)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("installed", type=Path, nargs="?")
    parser.add_argument("--stage-notices", action="store_true",
                        help="Add native notices to a fresh packaging directory before checking")
    args = parser.parse_args()
    if args.stage_notices:
        if args.installed:
            parser.error("Installation verification must be read-only")
        stage_notices(args.stage)
    print(check(args.stage, args.installed), "package entries checked")
