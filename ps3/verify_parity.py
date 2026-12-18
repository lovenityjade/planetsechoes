"""Fail closed on a partial, duplicate or different console QA result."""
from hashlib import sha256
from pathlib import Path
import sys


def verify(test_dir, result_dir):
    status = (result_dir / "python.log").read_text().splitlines()
    if not status or status[-1] != "Result 0":
        raise ValueError("PPU did not finish the seed test successfully")
    expected = (test_dir / "expected.txt").read_bytes()
    received = (result_dir / "compile.log").read_bytes()
    rows = expected.splitlines()
    labels = [row.split()[0].decode("ascii") for row in rows]
    if labels != ["reference", *(f"preset-{i}{j}" for i in range(5) for j in range(4)), "race"]:
        raise ValueError("Incomplete reference fixture")
    if any(len(row.split()) != 3 or len(row.split()[2]) != 64 for row in rows):
        raise ValueError("Invalid reference digest")
    if expected != received:
        got = received.splitlines()
        matches = [i for i,row in enumerate(rows) if i < len(got) and got[i] == row]
        raise ValueError(f"Only {len(matches)} of {len(rows)} matching rows or unexpected data")
    return len(rows), sha256(expected).hexdigest()


if __name__ == "__main__":
    count, digest = verify(*(Path(arg) for arg in sys.argv[1:]))
    print(f"{count} identical recipe fingerprints, result SHA-256 {digest}")
