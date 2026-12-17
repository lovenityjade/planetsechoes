"""Installation of enlarged field files and compressed overlays on one XA track."""
import struct
from .disc import Disc, Extent, RAW, BLOCK, LIMIT, new_sector
from .merge import both
from .archive import pack,unpack
from .compress import compress
from .fields import Field

FIELD="FIELD/FIELD.BIN"
WORLD="WORLD/WORLD.BIN"
SCUS="SCUS_941.63"
YAMADA="INIT/YAMADA.BIN"
OVERLAYS={FIELD:(SCUS,0x39524),WORLD:(SCUS,0x3952c),
          "BATTLE/BATTLE.X":(YAMADA,40),"BATTLE/BATINI.X":(YAMADA,48),
          "BATTLE/BATRES.X":(YAMADA,64)}

class Overlay:
    def __init__(self,d,name):
        self.d=d
        self.name=name
        raw=d.read(name)
        self.raw=raw
        self.header=raw[:8]
        self.data=unpack(raw[8:])
        if len(self.data)!=struct.unpack_from("<I",raw)[0]:raise ValueError(f"Unexpected {name} header")

    def write(self):
        extent=self.d[self.name]
        header=struct.pack("<I",len(self.data))+self.header[4:]
        for squeeze in (False,True):
            raw=header+pack(self.data,squeeze)
            if len(raw)<=extent.size:break
        if unpack(raw[8:])!=self.data:raise ValueError("Bad overlay encoding")
        if len(raw)>extent.size:
            if self.name not in OVERLAYS:raise ValueError(f"{self.name} exceeds overlay budget")
            index,address=OVERLAYS[self.name]
            install(self.d,extent,raw)
            current=self.d[self.name]
            self.d.patch(index,address,struct.pack("<II",current.lba,current.size),
                         expect=struct.pack("<II",extent.lba,extent.size))
        else:self.d.replace(self.name,raw)
        return len(raw)

def install(d:Disc,extent:Extent,data:bytes):
    """Relocate overflow only. Extend the PVD and the ISO directory using both-endian sizes."""
    if len(data)<=extent.size:
        d.replace(extent.name,data)
        return extent
    if not d.scratch:raise PermissionError("Read-only media")
    blocks=(len(data)+BLOCK-1)//BLOCK
    lba=extent.lba
    if blocks>extent.n:
        if d.count+blocks>LIMIT:raise ValueError("This seed would exceed one CD")
        lba=d.count
        d.count+=blocks
        d.mm.resize(d.count*RAW)
        for j in range(blocks):
            pos=(lba+j)*RAW
            d.mm[pos:pos+RAW]=new_sector(lba+j,data[BLOCK*j:BLOCK*(j+1)])
        d.change(16*RAW+24+80,both(d.count))
    else:
        for j in range(blocks):
            d.change((lba+j)*RAW+24,data[BLOCK*j:BLOCK*(j+1)].ljust(BLOCK,b"\0"))
    d.change(extent.record+2,both(lba)+both(len(data)))
    new=Extent(extent.name,lba,len(data),extent.record)
    d.files[extent.name]=new
    if d.read(extent.name)!=data:raise ValueError("Expansion verification failed")
    return new

class Layout:
    def __init__(self,d):
        self.d=d
        self.overlay=Overlay(d,FIELD)
        self.index=struct.unpack_from("<4722I",self.overlay.data,0x3a5b8)
        names={e.lba:k[7:-4] for k,e in d.files.items() if k.startswith("/FIELD/") and k.endswith(".DAT")}
        self.names={i:names[lba] for i,lba in enumerate(self.index[::6]) if lba in names}
        self.fields={}
        self.growth={}
        self.model_banks={}
        self.shared=0
        self.total=0
        if self.names[72]!="FSHIP_25" or self.names[116]!="MD1STIN":raise ValueError("Unexpected region table")

    def __getitem__(self,number):
        if number not in self.fields:self.fields[number]=Field(self.d,self.names[number])
        return self.fields[number]

    def install(self,number,part="DAT",data=None):
        slot=("DAT","MIM","BSX").index(part)
        name=self.names[number]
        if data is None:
            if part!="DAT":raise ValueError("Missing field data")
            if getattr(self,"costume_parts",None):
                meta=bytearray(self[number].map.sections[6])
                for i in range(4,len(meta),8):
                    bcx=meta[i+7]
                    if bcx in self.costume_parts:meta[i+2]=self.costume_parts[bcx]
                self[number].map.sections[6]=meta
            data=self[number].binary()
        old=self.d["FIELD/"+name+"."+part]
        offset=0x3a5b8+number*24+slot*8
        values=struct.unpack_from("<II",self.overlay.data,offset)
        if values!=(old.lba,old.size):raise ValueError(f"Field index mismatch for {name}.{part} at {values}")
        # Several rooms use identical actors, scale, clips and textures.
        # Share a fully written immutable BSX when an expansion would be
        # necessary, keeping room scripts and geometry at separate addresses.
        previous=self.model_banks.get(data) if part=="BSX" else None
        if previous and len(data)>old.n*BLOCK:
            new=Extent(old.name,previous.lba,len(data),old.record)
            self.d.change(old.record+2,both(new.lba)+both(new.size))
            self.d.files[old.name]=new
            if self.d.read(new.name)!=data:raise ValueError("Shared model bank mismatch")
            self.shared+=new.n
        else:
            new=install(self.d,old,data)
            if part=="BSX":self.model_banks[data]=new
        if old!=new:
            self.growth[new.name]=new.size-old.size
            struct.pack_into("<II",self.overlay.data,offset,new.lba,new.size)
        self.total+=1
        return len(data)

    def finish(self):
        self.overlay.write()
        return {"files":self.total,"expanded":len(self.growth),"shared_sectors":self.shared,
                "sectors":self.d.count,"margin":LIMIT-self.d.count}


def append_sectors(d,data):
    """Reserve private CD sectors addressed by the guest module, outside ISO files."""
    if not d.scratch or not data:raise ValueError("Expected scratch track and nonempty payload")
    blocks=(len(data)+BLOCK-1)//BLOCK
    if d.count+blocks>LIMIT:raise ValueError("This seed would exceed one CD")
    lba=d.count
    d.count+=blocks
    d.mm.resize(d.count*RAW)
    for j in range(blocks):
        pos=(lba+j)*RAW
        d.mm[pos:pos+RAW]=new_sector(lba+j,data[BLOCK*j:BLOCK*(j+1)])
    d.change(16*RAW+24+80,both(d.count))
    return lba,blocks*BLOCK
