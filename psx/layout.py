"""Installation of enlarged field files and compressed overlays on one XA track."""
import struct,sys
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
        self.expanded=False
        self.copies={}
        self.pending={}
        self.growth={}
        self.model_banks={}
        self.shared=0
        self.total=0
        if self.names[72]!="FSHIP_25" or self.names[116]!="MD1STIN":raise ValueError("Unexpected region table")

    def __getitem__(self,number):
        if number not in self.fields:
            source=self.copies.get(number,number)
            self.fields[number]=Field(self.d,self.names[source])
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
        if self.expanded:
            # No later script or costume may accidentally read a rewritten
            # source bank. Commit the field area as one operation after all
            # graphics and model references have been resolved.
            self.pending[number,part]=bytes(data)
            if len(data)>old.size:self.growth[old.name]=len(data)-old.size
            self.total+=1
            return len(data)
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

    def pack(self,locations,progress=None):
        """Repack only the US field area on a new scratch track.

        Keep the boot, ending and Highwind. World slots 0..64 remain byte
        identical. Retired story files point to the DUMMY field so the ISO
        never exposes part of a new room as an unrelated file. The in-game
        directory separately redirects out-of-logic IDs to the bridge.
        """
        if not self.expanded:return
        if not self.d.scratch or hasattr(self.d,"field_space"):
            raise ValueError("Expected a fresh private field area")
        d=self.d
        parts=("DAT","MIM","BSX")
        room_ids=[116,72,74,768,*locations]
        if len(set(room_ids))!=len(room_ids) or min(room_ids)<65 or max(room_ids)>=787:
            raise ValueError("Unexpected room IDs in pack")
        files={(i,p):d["FIELD/"+self.names[i]+"."+p] for i in range(787) for p in parts}
        # Fail closed on a different layout, a gap, an overlapping extent or
        # a non-field file in the middle. Include the last sector of ZTRUCK.
        start=self.index[6*65]
        end=start
        for i in range(65,787):
            for j,part in enumerate(parts):
                e=files[i,part]
                pos=i*6+2*j
                if (e.lba,e.size)!=self.index[pos:pos+2] or e.lba!=end:raise ValueError("Unexpected field extent")
                end+=e.n
        names={e.name for e in files.values()}
        if (start,end)!=(55266,126841) or any(e.name not in names and e.lba<end and e.lba+e.n>start
                                             for e in d.files.values()) or any(start<=n<end for n in d.dirs):
            raise ValueError("Unsafe field archive boundaries")
        # Snapshot all active files before writing anything. Multiple
        # independent rooms may share a source background or lift.
        if sys.platform=="ps3":
            from pe_console import FieldSnapshot
            with FieldSnapshot(d.path) as blobs:
                self._write_rooms(blobs,room_ids,files,parts,start,end,progress)
        else:
            self._write_rooms({},room_ids,files,parts,start,end,progress)

    def _write_rooms(self,blobs,room_ids,files,parts,start,end,progress=None):
        d=self.d
        used=0
        if progress:progress(0)
        for n,i in enumerate(room_ids,1):
            source=self.copies.get(i,i)
            for part in parts:
                key=i,part
                raw=self.pending.get(key)
                if raw is None:raw=d.read(files[source,part].name)
                if not raw:raise ValueError(f"Empty field component {key}")
                blobs[key]=raw
                used+=(len(raw)+BLOCK-1)//BLOCK
            if progress:progress(.25*n/len(room_ids))
        if self.pending.keys()-blobs.keys():raise ValueError("Field omitted from disc")
        if used>end-start:raise ValueError("Original rooms exceed private field space")
        def point(i,j,lba,size):
            old=files[i,parts[j]]
            d.change(old.record+2,both(lba)+both(size))
            d.files[old.name]=Extent(old.name,lba,size,old.record)
            struct.pack_into("<II",self.overlay.data,0x3a5b8+i*24+j*8,lba,size)
        for i in set(range(65,787))-set(room_ids):
            for j,part in enumerate(parts):
                dummy=files[0,part]
                point(i,j,dummy.lba,dummy.size)
        cursor=start
        for i in room_ids:
            for j,part in enumerate(parts):
                data=blobs[i,part]
                point(i,j,cursor,len(data))
                cursor=write_blocks(d,cursor,data)
                if d.read(files[i,part].name)!=data:raise ValueError(f"Room {i} readback failed")
            self[i].name=self.names[i]
            if progress:progress(.25+.75*(cursor-start)/used)
        if cursor!=start+used:raise ValueError("Field allocation mismatch")
        self.pending.clear()
        d.field_space=cursor,end

    def finish(self):
        if self.pending:raise ValueError("Uncommitted field area")
        self.overlay.write()
        return {"files":self.total,"expanded":len(self.growth),"shared_sectors":self.shared,
                "sectors":self.d.count,"margin":LIMIT-self.d.count}


def write_blocks(d,lba,data):
    """Replace Form 1 data on private sectors, retaining the physical XA header."""
    for offset in range(0,len(data),BLOCK):
        d.change(lba*RAW+24,data[offset:offset+BLOCK].ljust(BLOCK,b"\0"))
        lba+=1
    return lba

def append_sectors(d,data):
    """Reserve guest data in the repacked area before growing the track."""
    if not d.scratch or not data:raise ValueError("Expected scratch track and nonempty payload")
    blocks=(len(data)+BLOCK-1)//BLOCK
    if hasattr(d,"field_space"):
        cursor,end=d.field_space
        if cursor+blocks<=end:
            d.field_space=write_blocks(d,cursor,data),end
            return cursor,blocks*BLOCK
    if d.count+blocks>LIMIT:raise ValueError("This seed would exceed one CD")
    lba=d.count
    d.count+=blocks
    d.mm.resize(d.count*RAW)
    for j in range(blocks):
        pos=(lba+j)*RAW
        d.mm[pos:pos+RAW]=new_sector(lba+j,data[BLOCK*j:BLOCK*(j+1)])
    d.change(16*RAW+24+80,both(d.count))
    return lba,blocks*BLOCK
