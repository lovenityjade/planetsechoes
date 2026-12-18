"""Storage and codec adapter loaded only in the dedicated WebAssembly worker."""
import io
import os
import zipfile
from pathlib import Path

import js


def quantize(canvas, colors):
    """RGB two-level octree with stable equal-frequency ordering.

    libc qsort is unstable on wasm. Resolve equal populations in RGB order
    to reproduce the reference Linux Pillow FASTOCTREE palette and indices.
    """
    import numpy as np
    rgb = np.asarray(canvas).reshape(-1,3).astype(np.int32)
    def keys(shift):
        r,g,b = (rgb >> (8-shift)).T
        return (r << (2*shift)) | (g << shift) | b
    fine, coarse = keys(4), keys(2)
    count = np.bincount(fine,minlength=4096)
    order = np.argsort(-count,kind="stable")
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    slots = rank[fine]
    n = 64
    while True:
        residual = slots >= colors-n
        weights = np.bincount(coarse[residual],minlength=64)
        used = np.count_nonzero(weights)
        if used == n:
            break
        n = used
    fallback = np.empty(64,dtype=np.int32)
    fallback[np.argsort(-weights,kind="stable")] = np.arange(64)
    indices = np.where(residual, fallback[coarse], slots+n)
    divisor = np.maximum(1,np.bincount(indices,minlength=colors))
    palette = np.stack([np.bincount(indices,weights=c,minlength=colors)//divisor for c in rgb.T],axis=1)
    return indices.astype("u1").tobytes(),palette.astype("<u2")


def codec(name, data, cap, offset=0):
    return bytes(js.peCodec(name, memoryview(data), cap, offset).to_py())


def slot(path):
    name = Path(path).name
    if name.startswith("Planets-Echoes-"):
        return 3
    return ("d1.bin","d2.bin","d3.bin").index(name)


def track_size(path):
    return js.peSize(slot(path))


class Stream(io.RawIOBase):
    def __init__(self, index):
        self.index = index
        self.pos = 0

    def readable(self):
        return True

    def writable(self):
        return self.index >= 3

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = (0, self.pos, js.peSize(self.index))[whence] + offset
        if self.pos < 0:
            raise ValueError("Negative offset")
        return self.pos

    def readinto(self, buf):
        n = js.peRead(self.index, self.pos, memoryview(buf))
        self.pos += n
        return n

    def write(self, data):
        n = js.peWrite(self.index, self.pos, memoryview(data))
        self.pos += n
        return n


def track_open(path, mode):
    index = slot(path)
    if mode == "xb" and (index != 3 or js.peSize(index)):
        raise FileExistsError(path)
    return Stream(index)


class mapped:
    """Small write-back cache for ISO directory walks and random sector edits."""
    PAGE = 256 * 1024

    def __init__(self, path, scratch):
        self.file = Stream(slot(path))
        self.length = track_size(path)
        self.writable = scratch
        self.pages = {}
        self.dirty = set()

    def _save(self, start):
        if start in self.dirty:
            self.file.seek(start)
            self.file.write(self.pages[start])
            self.dirty.remove(start)

    def page(self, start):
        if start not in self.pages:
            if len(self.pages) == 32:
                oldest = next(iter(self.pages))
                self._save(oldest)
                del self.pages[oldest]
            self.file.seek(start)
            self.pages[start] = bytearray(self.file.read(min(self.PAGE,self.length-start)))
        return self.pages[start]

    def __getitem__(self, key):
        if isinstance(key,int):
            return self.page(key//self.PAGE*self.PAGE)[key%self.PAGE]
        a,b,_ = key.indices(self.length)
        if b-a >= self.PAGE and not self.writable:
            self.file.seek(a)
            return self.file.read(b-a)
        out = bytearray()
        while a < b:
            start = a//self.PAGE*self.PAGE
            end = min(b,start+self.PAGE)
            out.extend(self.page(start)[a-start:end-start])
            a = end
        return bytes(out)

    def __setitem__(self, key, data):
        a,b,_ = key.indices(self.length)
        if not self.writable or len(data)!=b-a:
            raise ValueError("Invalid write")
        while a < b:
            start = a//self.PAGE*self.PAGE
            end = min(b,start+self.PAGE)
            self.page(start)[a-start:end-start] = data[:end-a]
            self.dirty.add(start)
            data = data[end-a:]
            a = end

    def flush(self):
        for start in list(self.dirty):
            self._save(start)

    def resize(self, length):
        if not self.writable:
            raise PermissionError()
        self.flush()
        self.pages.clear()
        js.peResize(length)
        self.length = length

    def close(self):
        self.flush()
        self.file.close()


class Archive:
    """Unseekable ZIP, with one reference to the complete BIN in scratch storage."""
    track = False

    def write(self, data):
        if self.track:
            self.track_bytes += len(data)
        elif data:
            js.pePart(memoryview(data))
        return len(data)

    def flush(self):
        pass


def run():
    from engine.patch import decode
    from psx.patch import apply_patch
    out = Path("/output")
    recipe = bytes(js.peRecipe.to_py())
    config = decode(bytes(js.peConfig.to_py())) if js.peRace else None
    report = apply_patch(recipe, ["d1.bin","d2.bin","d3.bin"], out,
                         race_config=config, progress=js.peProgress)
    if report["hash"] != js.peSeal:
        raise ValueError("Unexpected seed")
    name = "Planets-Echoes-"+report["hash"]+".bin"
    archive = Archive()
    with zipfile.ZipFile(archive, "w") as z:
        for filename in sorted([name]+[p.name for p in out.iterdir()]):
            meta = zipfile.ZipInfo(filename,(1997,1,31,0,0,0))
            meta.external_attr = 0o600<<16
            with z.open(meta,"w") as dst:
                if filename==name:
                    archive.track = True
                    archive.track_bytes = 0
                    js.peTrack()
                with (Stream(3) if filename==name else (out/filename).open("rb")) as src:
                    while chunk:=src.read(4*1024*1024):
                        dst.write(chunk)
                        if filename==name:
                            js.peProgress("package",.95+.04*src.tell()/js.peSize(3))
                if filename==name:
                    archive.track = False
                    if archive.track_bytes!=js.peSize(3):
                        raise ValueError("Archive size mismatch")
    return report["sha256"]
