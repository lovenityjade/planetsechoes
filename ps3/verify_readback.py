"""Compare private console log evidence with a trusted PC output, offline."""
import argparse
from hashlib import sha256
from pathlib import Path
import re


def verify(reference, log):
    match = re.fullmatch(r"Planets-Echoes-([A-F0-9]{8})\.bin", reference.name)
    if not match:
        raise ValueError("Expected a reference BIN with an eight-digit seal")
    seal = match[1]
    sheet = f'FILE "{reference.name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n'
    if reference.with_suffix(".cue").read_bytes() != sheet.encode("ascii"):
        raise ValueError("Invalid reference CUE")
    digest = sha256()
    size = 0
    with reference.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    if not size or size % 2352:
        raise ValueError("Incomplete reference BIN")
    expected = f"{seal} SHA-256 {digest.hexdigest()}"
    build = False
    readback = False
    for line in log.read_text(encoding="utf8").splitlines():
        operation, _, result = line.partition(" ")
        if operation not in ("Built", "Readback") or result.split(" ", 1)[0] != seal:
            continue
        if result != expected:
            raise ValueError("Mismatched or incomplete console digest")
        if operation == "Built":
            build = True
            readback = False
        elif build:
            readback = True
    if not readback:
        raise ValueError("Need a successful build followed by an offline check in the same session")
    return size // 2352


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    sectors = verify(args.reference, args.log)
    print(f"Build and readback match the reference ({sectors} sectors)")
