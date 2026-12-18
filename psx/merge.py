"""Rebuild a single NTSC-U track, retaining original XA streams and Disc 3 endgame."""
from contextlib import ExitStack
from pathlib import Path
import struct
import hashlib
import zlib
import sys
if sys.platform == "ps3":
    from pe_console import codec
else:
    import numpy as np

CHUNK = 256 if sys.platform == "ps3" else 4096
from .disc import BLOCK, RAW, LIMIT, Disc, fix, new_sector, track_open, track_size
from .audit import SIZES

DIGESTS=(
    '385d416b651f8ab2a9dee78718e6dd7ae5d83af37507395b990c4d7923d9e5bd',
    '1b9c745af8f68bf58dcbb464c3bb0c16bfa87b72d99bfa6b39615fa052ce681a',
    '9afd82845c2b0388335c4bee04d78e946ae683c473a5f5c567cd944e11190414')
# IDs preserved for the opening, the bike and the Forgotten Capital. Disc 3
# IDs 20..29 stay in place for the original ending module.
CLIPS={
    'BIKEGET':(1,30,30), 'OPENINGE':(1,53,53), 'EARITHDD':(1,50,50),
    'FUNERAL':(1,51,51),'HWINDFLY':(2,32,32), 'HWINDJET':(2,54,33), 'RCKTOFF':(2,41,41),
    **{f'WEAPON{i}':(2,26+i,34+i) for i in range(6)}
}
# Ropeway and elevator transitions are replaced by free travel.
RECYCLE=[(129516,136664,['WEAPON0','WEAPON4']), (149654,156314,['WEAPON1','HWINDJET'])]
MOVIE_TABLE='MINT/MOVIE_ID.BIN'

CRC32=(0x1459cbef,0xa997a8cc,0x1c27b277)

def checksums(source, progress=None):
    """Read each byte once for both checksums, including XA headers and parity."""
    digest=hashlib.sha256()
    crc=0
    done=0
    while block:=source.read(1024*1024):
        crc=zlib.crc32(block,crc)
        digest.update(block)
        if progress:
            done+=len(block)
            progress(done)
    return crc,digest.hexdigest()

def identify_inputs(paths, progress=None):
    result={}
    for p in paths:
        size=track_size(p)
        if size not in SIZES:raise ValueError('Use original NTSC-U MODE2/2352 tracks')
        n=SIZES.index(size)
        if n in result:raise ValueError('Duplicate disc')
        with track_open(p,"rb") as source:
            update=(lambda done: progress((len(result)+done/size)/3)) if progress else None
            if checksums(source,update)!=(CRC32[n],DIGESTS[n]):
                raise ValueError(f'Disc {n+1} integrity mismatch')
        result[n]=p
    if len(result)!=3:raise ValueError('Three distinct discs required')
    return [result[i] for i in range(3)]

def both(n):
    return struct.pack('<I',n)+struct.pack('>I',n)

def move_stream(dst,source,extent,target):
    # The MSF address is excluded from both Mode 2 ECC and EDC calculations.
    if target+extent.n>LIMIT:raise ValueError('Movie budget exceeded')
    dst.seek(target*RAW)
    for i in range(0,extent.n,CHUNK):
        n=min(extent.n-i,CHUNK)
        start=(extent.lba+i)*RAW
        raw=source.mm[start:start+RAW*n]
        if sys.platform=="ps3":
            if len(raw)!=RAW*n:raise OSError("Short movie read")
            dst.write(codec("pe_move",raw,len(raw),target+i))
            continue
        data=np.frombuffer(raw,dtype=np.uint8).reshape(n,RAW).copy()
        t=np.arange(target+i+150,target+i+n+150)
        for offset,value in enumerate((t//4500,t//75%60,t%75)):
            data[:,12+offset]=value//10*16+value%10
        dst.write(data.tobytes())

def record(disc,extent):
    i=extent.record
    return bytearray(disc.mm[i:i+disc.mm[i]])

def directory(prefix,records):
    blocks=[bytearray(prefix)]
    for name,entry in sorted(records.items()):
        if len(blocks[-1])+len(entry)>BLOCK:blocks.append(bytearray())
        blocks[-1].extend(entry)
    if len(blocks)!=2:raise ValueError('Movie directory exceeds original space')
    return [page.ljust(BLOCK,b'\0') for page in blocks]

def merge(paths,target,progress=lambda value:None):
    """paths must be in disc order, after a full identify_inputs or upload verification."""
    with ExitStack() as stack:
        discs=[stack.enter_context(Disc(x)) for x in paths]
        first,second,base=discs
        # D3 includes the endgame assets. US executables and field loader match byte for byte.
        for name in ('FIELD/FIELD.BIN','FIELD/ENDING.X','BATTLE/BATTLE.X','MENU/SAVEMENU.MNU'):
            if first.read(name)!=base.read(name):raise ValueError(f'Unexpected revision in {name}')
        if first.read('SCUS_941.63')!=base.read('SCUS_941.65'):raise ValueError('Executables differ')
        tables=[d.read(MOVIE_TABLE) for d in discs]
        if [len(t) for t in tables]!=[1080,1220,600]:raise ValueError('Unknown movie table')
        table=bytearray(tables[2]).ljust(1080,b'\0')
        dirs={}
        for name,extent in base.files.items():
            if not name.startswith('/MOVIE/'):continue
            if any(lo<=extent.lba<hi for lo,hi,_ in RECYCLE):continue
            dirs[name]=record(base,extent)
        for i in (*range(2,6),*range(11,19),*range(30,54)):
            table[i*20:i*20+20]=table[19*20:20*20]
        prefix=base.block(127670)[:96]
        target=Path(target)
        with track_open(target,'xb') as dst:
            for i in range(0,base.count,CHUNK):
                dst.write(base.mm[i*RAW:(i+CHUNK)*RAW])
                progress(.72*min(i+CHUNK,base.count)/base.count)
            def place(key,at):
                volume,original,out=CLIPS[key]
                src=discs[volume-1]
                rec=bytearray(tables[volume-1][original*20:original*20+20])
                lba=struct.unpack_from('<I',rec)[0]
                extent=next(e for n,e in src.files.items() if e.lba==lba and n.startswith('/MOVIE/'+key+'.'))
                move_stream(dst,src,extent,at)
                entry=record(src,extent)
                entry[2:10]=both(at)
                dirs[extent.name]=entry
                struct.pack_into('<I',rec,0,at)
                table[out*20:out*20+20]=rec
                return at+extent.n
            used=set()
            for lo,hi,clips in RECYCLE:
                where=lo
                for key in clips:
                    where=place(key,where)
                    used.add(key)
                if where>hi:raise ValueError('Movie collision')
                dst.seek(where*RAW)
                for i in range(where,hi):dst.write(new_sector(i,b''))
            end=base.count
            for key in CLIPS:
                if key not in used:end=place(key,end)
                progress(.72+.25*(end-base.count)/(LIMIT-base.count))
        with Disc(target,scratch=True) as track:
            if track.count!=end:raise ValueError('Track truncated')
            # The root directory and path tables are from disc three, keep /SNOVA.
            track.change(track['SCUS_941.65'].record+33,b'SCUS_941.63')
            track.patch('SYSTEM.CNF',0,first.read('SYSTEM.CNF'))
            for name,replacement in [(MOVIE_TABLE,table),('MINT/DISKINFO.CNF',first.read('MINT/DISKINFO.CNF'))]:
                old=track[name]
                if len(replacement)>BLOCK or old.n!=1:raise ValueError('Mint data too long')
                track.change(old.lba*RAW+24,replacement.ljust(BLOCK,b'\0'))
                track.change(old.record+10,both(len(replacement)))
            track.change(16*RAW+24+80,both(end))
            for i,page in enumerate(directory(prefix,dirs)):
                track.change((127670+i)*RAW+24,page)
            track.finish()
        with Disc(target) as track:
            if track.read(MOVIE_TABLE)!=table or track.read('SCUS_941.63')!=first.read('SCUS_941.63'):
                raise ValueError('Output index error')
            for key,(volume,original,out) in CLIPS.items():
                n=next(k for k in dirs if k.startswith('/MOVIE/'+key+'.'))
                if track[n].lba!=struct.unpack_from('<I',table,20*out)[0]:raise ValueError('Movie pointer mismatch')
        progress(1)
        return end

