"""Private, seed-independent console cache. No networking or platform APIs."""
import hashlib
import os
from pathlib import Path
import stat
import sys

from .audit import SIZES

BASE_HASH = "c5c695b1b115facabb72a53937e35fe2b45ccfcd8cc9405b2c37d1b4ac617819"
BASE_BYTES = 840828240
CHUNK = 1024 * 1024


def fingerprint(paths):
    """Metadata detects ordinary replacement. Only the pinned digest trusts data."""
    rows = []
    for path in paths:
        p = Path(path)
        s = p.stat()
        if not stat.S_ISREG(s.st_mode):
            raise ValueError("Original is not a regular file")
        rows.append((s.st_size, p.name, s.st_mtime_ns))
    rows.sort()
    if tuple(row[0] for row in rows) != tuple(sorted(SIZES)):
        raise ValueError("Expected one original of each size")
    return hashlib.sha256(repr((BASE_HASH, rows)).encode()).hexdigest()


def copy_verified(source, target, progress):
    """Never use the cache as writable game data. Verify as we stream the copy."""
    digest = hashlib.sha256()
    with source.open("rb") as src, target.open("xb") as dst:
        done = 0
        while done < BASE_BYTES:
            block = src.read(min(CHUNK, BASE_BYTES - done))
            if not block:
                return False
            if dst.write(block) != len(block):
                raise OSError("Short base copy")
            digest.update(block)
            done += len(block)
            progress(done / BASE_BYTES)
        return not src.read(1) and digest.hexdigest() == BASE_HASH


class BaseCache:
    """One reserved directory per installation. A partial copy has no valid stamp."""

    def __init__(self, work, sources):
        self.sources = tuple(sources)
        self.stamp = fingerprint(self.sources)
        self.folder = Path(work) / "base-v1"
        self.base = self.folder / "merged.dat"
        self.ready = self.folder / "verified"
        self.partial = self.folder / "merged.part"

    def check_sources(self):
        if self.stamp != fingerprint(self.sources):
            raise ValueError("Originals changed during generation")

    def safe(self):
        # Console HDDs don't support symlinks. On hosts, never follow a
        # directory or file link when deciding which cache entries to replace.
        if sys.platform != "ps3" and self.folder.is_symlink():
            return False
        if not self.folder.exists():
            return True
        allowed = {self.base, self.partial, self.ready}
        return self.folder.is_dir() and all(
            p in allowed and (sys.platform == "ps3" or not p.is_symlink()) and p.is_file()
            for p in self.folder.iterdir())

    def hit(self):
        if not self.safe() or not self.ready.is_file() or not self.base.is_file():
            return False
        with self.ready.open("rb") as f:
            return f.read(65) == self.stamp.encode() and self.base.stat().st_size == BASE_BYTES

    def restore(self, track, progress):
        if copy_verified(self.base, track, progress):
            self.check_sources()
            return True
        track.unlink()
        return False

    def prepare(self, track, progress):
        # Only this app's dedicated cache paths are replaced. No settings,
        # race receipts, saves or filenames are stored in the stamp.
        if not self.safe():
            raise FileExistsError("Unknown cache files")
        if not self.folder.exists():
            self.folder.mkdir(mode=0o700)
        for path in (self.ready, self.partial, self.base):
            if path.exists():
                path.unlink()
        try:
            if not copy_verified(track, self.partial, progress):
                raise ValueError("Unexpected merge result")
            self.check_sources()
            os.rename(self.partial, self.base)
            with self.ready.open("xb") as f:
                if f.write(self.stamp.encode()) != 64:
                    raise OSError("Short cache stamp")
        finally:
            if self.partial.exists():
                self.partial.unlink()
