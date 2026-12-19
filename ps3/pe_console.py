"""Bounded track access for the reference writer on a PS3 without mmap."""
import os
from _pecore import codec

track_open = open
track_size = os.path.getsize


class mapped:
    """Cache a page for the many small ISO and sector-header reads.

    Adjacent scratch edits share a dirty range. Drain it before page
    eviction, direct reads, extension, explicit flush or close.
    """
    page_size = 2352 * 32

    def __init__(self, path, scratch):
        self.size = track_size(path)
        self.scratch = scratch
        self.file = track_open(path, 'r+b' if scratch else 'rb')
        self.offset = 0
        self.page = b''
        self.dirty = None

    def _drain(self):
        if self.dirty is None:
            return
        lo, hi = self.dirty
        self.file.seek(self.offset + lo)
        if self.file.write(self.page[lo:hi]) != hi - lo:
            raise OSError("Short track write")
        self.dirty = None

    def __len__(self):
        return self.size

    def _read(self, at, count):
        self._drain()
        self.file.seek(at)
        block = self.file.read(count)
        if len(block) != count:
            raise OSError("Short track read")
        return block

    def __getitem__(self, key):
        single = isinstance(key, int)
        if single:
            start = key if key >= 0 else self.size + key
            if not 0 <= start < self.size:
                raise IndexError(key)
            end = start + 1
        else:
            start, end, step = key.indices(self.size)
            if step != 1:
                raise ValueError("Unsupported track stride")
            if start >= end:
                return b''
        if end - start > self.page_size:
            return self._read(start, end - start)
        if start < self.offset or end > self.offset + len(self.page):
            self.page = self._read(start, min(self.page_size, self.size - start))
            self.offset = start
            if self.scratch:
                self.page = bytearray(self.page)
        i = start - self.offset
        return self.page[i] if single else bytes(self.page[i:i + end - start])

    def __setitem__(self, key, data):
        if not self.scratch:
            raise PermissionError("Original track is read-only")
        start, end, step = key.indices(self.size)
        if step != 1 or end - start != len(data):
            raise ValueError("Write would resize track")
        if not data:
            return
        if start >= self.offset and end <= self.offset + len(self.page):
            lo, hi = start - self.offset, end - self.offset
            self.page[lo:hi] = data
            if self.dirty:
                lo, hi = min(lo, self.dirty[0]), max(hi, self.dirty[1])
            self.dirty = (lo, hi)
            return
        self._drain()
        self.file.seek(start)
        if self.file.write(data) != len(data):
            raise OSError("Short track write")
        lo = max(start, self.offset)
        hi = min(end, self.offset + len(self.page))
        if lo < hi:
            self.page[lo-self.offset:hi-self.offset] = data[lo-start:hi-start]

    def resize(self, size):
        if not self.scratch:
            raise PermissionError("Original track is read-only")
        if size < self.size or size > 359850 * 2352 or size % 2352:
            raise ValueError("Invalid track extension")
        if size != self.size:
            self._drain()
            self.file.seek(size - 1)
            if self.file.write(b'\0') != 1:
                raise OSError("Cannot extend track")
            self.size = size

    def flush(self):
        self._drain()
        self.file.flush()

    def close(self):
        try:
            self._drain()
        finally:
            self.file.close()


class FieldSnapshot:
    """Keep repacked room sources off the PPU heap until their turn to write."""
    def __init__(self, path):
        self.path = path.with_suffix(".fields.part")
        self.offsets = {}

    def __enter__(self):
        self.file = open(self.path, "x+b")
        return self

    def __exit__(self, *args):
        try:
            self.file.close()
        finally:
            os.unlink(self.path)

    def __setitem__(self, key, blob):
        if key in self.offsets:
            raise ValueError("Repeated field in snapshot")
        self.offsets[key] = self.file.tell(), len(blob)
        if self.file.write(blob) != len(blob):
            raise OSError("Short field snapshot write")

    def __getitem__(self, key):
        at, n = self.offsets[key]
        self.file.seek(at)
        data = self.file.read(n)
        if len(data) != n:
            raise OSError("Short field snapshot read")
        return data

    def keys(self):
        return self.offsets.keys()
