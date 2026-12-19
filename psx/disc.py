"""Read ISO 9660 extents and modify XA Form 1 sectors of a private scratch BIN."""
from __future__ import annotations

import sys
if sys.platform == "ps3":
    from pe_console import mapped, track_open, track_size, codec
elif sys.platform != "emscripten":
    import ctypes as ct
    import mmap
else:
    from pe_browser import mapped, track_open, track_size, codec
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import struct

RAW=2352
BLOCK=2048
LIMIT=359850  # 80-minute CD, 150 sectors reserved at start
if sys.platform not in ("emscripten","ps3"):
    LIB=Path(__file__).resolve().parents[1]/'.tmp/libsector.so'
SYNC=bytes([0]+[255]*10+[0])

if sys.platform not in ("emscripten","ps3"):
    track_open=open
    track_size=os.path.getsize
    def mapped(path, scratch):
        with open(path,'r+b' if scratch else 'rb') as f:
            return mmap.mmap(f.fileno(),0,access=mmap.ACCESS_WRITE if scratch else mmap.ACCESS_READ)

def sha(path,algorithm='sha256'):
    with track_open(path,'rb') as f:return hashlib.file_digest(f,algorithm).hexdigest()

@lru_cache(maxsize=1)
def engine():
    lib=ct.CDLL(str(LIB))
    lib.pe_fix.argtypes=[ct.c_void_p]
    lib.pe_fix.restype=None
    lib.pe_scan.argtypes=[ct.c_void_p,ct.c_int,ct.c_int,ct.POINTER(ct.c_int),ct.c_int]
    lib.pe_init()
    return lib

def check_sectors(path,progress=None,*,digest=None):
    """Scan the whole track, including inactive sectors. Return (LBA, issue) pairs."""
    result=[]
    count=track_size(path)//RAW
    with track_open(path,'rb') as f:
        if sys.platform in ("emscripten","ps3"):
            chunk=256 if sys.platform=="ps3" else 4096
            for start in range(0,count,chunk):
                data=f.read(chunk*RAW)
                if len(data)!=min(chunk,count-start)*RAW:raise OSError("Short sector scan")
                if digest is not None:digest.update(data)
                errors=codec("pe_scan",data,chunk*4,start)
                result.extend(divmod(x,4) for x, in struct.iter_unpack("<i",errors))
                if progress:progress((start+len(data)//RAW)/count)
            return result
        errors=(ct.c_int*4096)()
        for start in range(0,count,4096):
            data=f.read(4096*RAW)
            if len(data)!=min(4096,count-start)*RAW:raise OSError("Short sector scan")
            if digest is not None:digest.update(data)
            n=engine().pe_scan(data,start,len(data)//RAW,errors,4096)
            result.extend(divmod(x,4) for x in errors[:n])
            if progress:progress((start+len(data)//RAW)/count)
    return result

def fix(buf):
    if len(buf)!=RAW:raise ValueError('wrong sector size')
    if sys.platform in ("emscripten","ps3"):
        buf[:]=codec("pe_fix",buf,RAW)
        return
    engine().pe_fix(ct.byref(ct.c_char.from_buffer(buf)))

def new_sector(lba,data):
    def bcd(n):return 16*(n//10)+n%10
    addr=lba+150
    if len(data)>BLOCK or not 0<=lba<LIMIT:raise ValueError('sector out of bounds')
    s=bytearray(SYNC+bytes([bcd(addr//4500),bcd(addr//75%60),bcd(addr%75),2])+b'\0\0\x08\0'*2)
    s+=data.ljust(RAW-24,b'\0')
    fix(s)
    return s

@dataclass(frozen=True)
class Extent:
    name:str
    lba:int
    size:int
    record:int
    @property
    def n(self):return (self.size+BLOCK-1)//BLOCK

class Disc:
    def __init__(self,path,*,scratch=False):
        self.path=Path(path)
        self.scratch=scratch
        self.count=track_size(self.path)//RAW
        self.dirty=set()
        if track_size(self.path)%RAW or self.count<20 or self.count>LIMIT:
            raise ValueError('Expected a MODE2/2352 data track within the 80 min CD budget')
        self.mm=mapped(self.path,scratch)
        try:
            pvd=self.block(16)
            if pvd[:7]!=b'\x01CD001\x01' or int.from_bytes(pvd[128:130],'little')!=BLOCK:
                raise ValueError('Invalid primary volume descriptor')
            self.volume=pvd[40:72].decode('ascii').strip()
            self.files={}
            self.dirs=set()
            self.walk('',*struct.unpack_from('<I4xI',pvd,158))
        except BaseException:
            self.mm.close()
            raise

    def __enter__(self):return self
    def __exit__(self,*args):self.mm.close()

    def block(self,lba):
        if lba<0 or lba>=self.count:raise ValueError(f'Sector {lba} outside track')
        i=lba*RAW
        if self.mm[i:i+12]!=SYNC or self.mm[i+15]!=2 or self.mm[i+18]&32:raise ValueError(f'Not Form 1 at {lba}')
        return self.mm[i+24:i+24+BLOCK]

    def walk(self,prefix,lba,size):
        if lba in self.dirs or size>1024*1024 or prefix.count('/')>10:
            raise ValueError('Invalid ISO directory')
        self.dirs.add(lba)
        for index in range((size+BLOCK-1)//BLOCK):
            block=self.block(lba+index)
            pos=0
            while pos<BLOCK and block[pos]:
                length=block[pos]
                if length<34 or pos+length>BLOCK:raise ValueError('Invalid directory entry')
                rec=block[pos:pos+length]
                start,n=struct.unpack_from('<I4xI',rec,2)
                raw=rec[33:33+rec[32]]
                if raw not in (b'\0',b'\1'):
                    name=prefix+'/'+raw.split(b';')[0].decode('ascii').upper()
                    if rec[25]&2:self.walk(name,start,n)
                    else:self.files[name]=Extent(name,start,n,(lba+index)*RAW+24+pos)
                pos+=length

    def __getitem__(self,path):
        return self.files['/'+path.strip('/').upper()]

    def read(self,name):
        f=self[name]
        if f.lba+f.n>self.count:raise ValueError('Invalid file extent')
        return b''.join(self.block(i) for i in range(f.lba,f.lba+f.n))[:f.size]

    def change(self,offset,data):
        if not self.scratch:raise PermissionError('Read-only reference')
        lba,pos=divmod(offset,RAW)
        if pos<24 or pos+len(data)>2072:raise ValueError('Not a single Form 1 data edit')
        self.block(lba)
        if self.mm[offset:offset+len(data)]!=data:
            self.mm[offset:offset+len(data)]=data
            self.dirty.add(lba)

    def patch(self,name,offset,data,expect=None):
        f=self[name]
        if offset<0 or offset+len(data)>f.size:raise ValueError('Patch would move extent')
        if expect is not None and self.read(name)[offset:offset+len(expect)]!=expect:
            raise ValueError(f'Unexpected bytes in {name} at {offset:#x}')
        while data:
            block,pos=divmod(offset,BLOCK)
            part=data[:BLOCK-pos]
            self.change((f.lba+block)*RAW+24+pos,part)
            data=data[len(part):]
            offset+=len(part)

    def replace(self,name,data,*,pad=0):
        f=self[name]
        if len(data)>f.size:raise ValueError(f'{name} exceeds original size by {len(data)-f.size}')
        self.patch(name,0,data.ljust(f.size,bytes([pad])))

    def finish(self):
        for i in self.dirty:
            start=i*RAW
            sector=bytearray(self.mm[start:start+RAW])
            fix(sector)
            self.mm[start:start+RAW]=sector
        self.mm.flush()
        n=len(self.dirty)
        self.dirty.clear()
        return n

