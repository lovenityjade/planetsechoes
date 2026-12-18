"""Bounded track access for the reference writer on a PS3 without mmap."""
import os
from _pecore import codec

track_open = open
track_size = os.path.getsize


class mapped:
    """Cache a page for the many small ISO and sector-header reads.

    Scratch writes go straight to the file and invalidate overlapping pages.
    Large sequential reads bypass the cache entirely.
    """
    page_size = 2352 * 32

    def __init__(self, path, scratch):
        self.size = track_size(path)
        self.scratch = scratch
        self.file = track_open(path, 'r+b' if scratch else 'rb')
        self.offset = 0
        self.page = b''

    def __len__(self):
        return self.size

    def _read(self, at, count):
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
            self.offset = start
            self.page = self._read(start, min(self.page_size, self.size - start))
        i = start - self.offset
        return self.page[i] if single else self.page[i:i + end - start]

    def __setitem__(self, key, data):
        if not self.scratch:
            raise PermissionError("Original track is read-only")
        start, end, step = key.indices(self.size)
        if step != 1 or end - start != len(data):
            raise ValueError("Write would resize track")
        if end > self.offset and start < self.offset + len(self.page):
            self.page = b''
        self.file.seek(start)
        if self.file.write(data) != len(data):
            raise OSError("Short track write")

    def resize(self, size):
        if not self.scratch:
            raise PermissionError("Original track is read-only")
        if size < self.size or size > 359850 * 2352 or size % 2352:
            raise ValueError("Invalid track extension")
        if size != self.size:
            self.file.seek(size - 1)
            if self.file.write(b'\0') != 1:
                raise OSError("Cannot extend track")
            self.size = size

    def flush(self):
        self.file.flush()

    def close(self):
        self.file.close()
