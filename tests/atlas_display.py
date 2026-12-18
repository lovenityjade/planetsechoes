"""Verify the field atlas on a running PCSX-ReARMed player disc.

Read snapshots of this test profile only. No save state is ever loaded.
Use the actual world map upload to locate VRAM, since core versions and
architectures pack the libretro state differently.
"""
import ctypes as ct
import struct

from psx.atlas import HEIGHT,WIDTH,SECTORS
from psx.disc import BLOCK

STRIDE=2048
LEFT=768*2
PALETTE=255*STRIDE+LEFT
PAGE=SECTORS*BLOCK
BACKUP=0x1de000
INDEX=0x1d8000

def extract(snapshot,base):
    """Two noncontiguous rectangles in the 1024 x 512 word framebuffer."""
    if not 0<=base<=len(snapshot)-512*STRIDE:raise ValueError("Invalid VRAM offset")
    start=base+LEFT
    pixels=b"".join(snapshot[start+y*STRIDE:start+y*STRIDE+WIDTH] for y in range(HEIGHT))
    return pixels+snapshot[base+PALETTE:base+PALETTE+512]

def locate(snapshot,world):
    if len(world)!=PAGE or len(set(world[-512:]))<2:raise ValueError("Invalid atlas palette")
    # The same palette may occur elsewhere, e.g. the CD read buffer.
    # Require every row of indices, at the correct spacing, as well.
    pos=PALETTE
    while True:
        pos=snapshot.find(world[-512:],pos)
        if pos<0 or pos-PALETTE+512*STRIDE>len(snapshot):break
        if extract(snapshot,pos-PALETTE)==world:return pos-PALETTE
        pos+=1
    raise ValueError("Could not find the displayed world atlas in VRAM")

class AtlasDisplay:
    def __init__(self,walk,disc):
        self.walk=walk
        self.disc=disc
        self.base=None
        self.rooms=set()
        self.core=walk.g.core
        self.core.retro_serialize_size.restype=ct.c_size_t
        self.core.retro_serialize.argtypes=[ct.c_void_p,ct.c_size_t]
        self.core.retro_serialize.restype=ct.c_bool
        size=self.core.retro_serialize_size()
        if not 512*STRIDE<=size<=64*1024*1024:raise ValueError("Unsupported snapshot size")
        self.data=ct.create_string_buffer(size)
        o=walk.plan.o
        if not o["map_tracker"] or not o["minimap"] or o["remember_cursor"]:
            raise ValueError("Menu survey needs both maps and the default cursor")

    def snap(self):
        if not self.core.retro_serialize(self.data,len(self.data)):
            raise RuntimeError("Core refused a read-only snapshot")
        return self.data.raw

    def page(self,lba):
        return b"".join(self.disc.block(lba+i) for i in range(SECTORS))

    def verify(self):
        w=self.walk
        room=w.room()
        assert room not in self.rooms
        w.g.run(40)
        origin=w.entity(w.player())
        checks=w.checked()
        before=self.snap()
        w.steps("Triangle 270 Up Up Circle 150 Circle 150")
        raw=w.g.memory(INDEX,BACKUP-INDEX)
        header=struct.unpack_from("<16H2I",raw)
        world=self.page(header[16])
        row,=[r for r in struct.iter_unpack("<I3H4BH",raw[header[9]:header[9]+16*header[1]]) if r[2]==room]
        local=self.page(row[0])
        assert world!=local and w.g.memory(BACKUP+PAGE,PAGE)==world,room
        during=self.snap()
        if self.base is None:self.base=locate(during,world)
        assert extract(during,self.base)==world,room
        original=extract(before,self.base)
        assert w.g.memory(BACKUP,PAGE)==original,("Backup",room)
        w.steps("Square 125")
        assert w.g.memory(BACKUP+PAGE,PAGE)==local,("Wrong room",room)
        assert extract(self.snap(),self.base)==local,("Wrong VRAM page",room)
        w.g.shot(f"map-{room}")
        w.steps("R2 30")
        if room%2:
            # A cabin is a single list. A normal field also has its area.
            if row[5]!=255:w.steps("Cross 48")
            w.steps("Cross 48 Cross 70 Cross 250 Cross 430")
        else:w.steps("Start 380")
        restored=extract(self.snap(),self.base)
        assert restored==original,("VRAM residue",room,sum(a!=b for a,b in zip(restored,original)))
        assert (w.room(),w.entity(w.player()),w.checked())==(room,origin,checks),room
        assert not w.window() and not w.read(0x9ac26),("Player input locked",room)
        self.rooms.add(room)
        w.event("restored",atlas=row[0],exit="Cross" if room%2 else "Start",checked_bytes=PAGE)
