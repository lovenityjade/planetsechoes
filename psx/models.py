"""Assemble small PSX model banks from the original BSX resources in a player's dump.

Indices, not model bytes, live here. Skeleton and animation references have
different origins on PSX, so rebuild both tables instead of concatenating files.
"""
from dataclasses import dataclass
import struct
from .compress import compress,unpack
from .ladder import extra_clips

# IDs in the BCX model bank differ from the battle and party order.
PARTY_BCX=(0,2,3,1,4,6,7,8,5)
# Slot 438 contains all nine stock field models with only their built-in animations.
BASE_MODELS=438
CHEST=(340,3)
POTION=(351,3)
ORB=(351,4)

def u32(buf,pos):return struct.unpack_from("<I",buf,pos)[0]
def put(buf,pos,value):struct.pack_into("<I",buf,pos,value)

@dataclass
class Model:
    meta:bytes
    header:bytes
    body:bytes
    pointers:dict
    texture:bytes

class Source:
    def __init__(self,layout,room):
        self.room=room
        self.info=bytes(layout[room].map.sections[6])
        data=unpack(layout.d.read("FIELD/"+layout.names[room]+".BSX"))
        self.data=data
        self.start=u32(data,4)
        self.amount=u32(data,self.start+4)
        self.texture=self.start+u32(data,self.start+8)
        self.buffer=u32(data,self.start+12)
        if len(data)!=u32(data,0) or len(self.info)!=4+self.amount*8:
            raise ValueError(f"Model count mismatch in {room}")
        self.models=[]
        offsets={self.start}
        for i in range(self.amount):
            p=self.start+16+48*i
            header=data[p:p+48]
            bones,parts,anims=header[23],header[35],header[47]
            body_at=p+u32(header,4)
            body=data[body_at:body_at+4*bones+32*parts+16*anims]
            refs={}
            for j in range(parts):
                k=bones*4+32*j+24
                refs[k]=u32(body,k)&0x7fffffff
            for j in range(anims):
                k=bones*4+parts*32+16*j+12
                refs[k]=u32(body,k)&0x7fffffff
            offsets.update(refs.values())
            if any(not 8<=n<self.start for n in refs.values()):raise ValueError(f"Bad mesh offset in {room}")
            textured=any(body[bones*4+32*j+3] for j in range(parts))
            model=Model(self.info[4+i*8:12+i*8],header,body,refs,bytes(data[self.texture:]) if textured else b"")
            self.models.append(model)
        positions=sorted(offsets)
        self.ends=dict(zip(positions,positions[1:]))

class Cast:
    def __init__(self,layout):
        self.layout=layout
        self.sources={}
        self.cache={}
        self.clips=None
    def source(self,room):
        if room not in self.sources:self.sources[room]=Source(self.layout,room)
        return self.sources[room]

    def compose(self,refs,scale,*,cabin=False,ladders=False):
        key=(tuple(refs),scale,cabin,ladders)
        if ladders and self.clips is None:self.clips=extra_clips(self)
        if key in self.cache:return self.cache[key]
        if len(refs)>16:raise ValueError("Too many visible field objects")
        blobs=bytearray(8)
        headers=bytearray()
        bones=bytearray()
        meta=bytearray(struct.pack("<HH",4+8*len(refs),len(refs)))
        textures=None
        moved={}
        for i,(room,ident) in enumerate(refs):
            source=self.source(room)
            model=source.models[ident]
            if model.texture and len(model.texture)>20:
                if textures is not None and textures!=model.texture:raise ValueError(f"Conflicting texture sheets on {refs}")
                textures=model.texture
            h=bytearray(model.header)
            body=bytearray(model.body)
            meta.extend(model.meta)
            if ladders and i in self.clips:
                clip,payload=self.clips[i]
                if (room,ident)!=(BASE_MODELS,i) or body or h[47] or model.meta[1]!=clip[2] or model.meta[3]!=3:
                    raise ValueError("Unexpected ladder recipient")
                h[42:44]=bytes((3,3))  # first and last extra animation
                h[47]=1
                meta[-5]=4
                body.extend(clip)
                body.extend(struct.pack("<I",0x80000000+len(blobs)))
                blobs.extend(payload)
            # The gondola and altar are framed at close range. Keep the aisle visible.
            tiny=cabin and (room,ident)==CHEST
            struct.pack_into("<H",h,2,scale//2 if tiny else scale)
            put(h,4,48*(len(refs)-i)+len(bones))
            for field,old in model.pointers.items():
                if (room,old) not in moved:
                    moved[room,old]=len(blobs)
                    blobs.extend(source.data[old:source.ends[old]])
                put(body,field,0x80000000+moved[room,old])
            headers.extend(h)
            bones.extend(body)
        if textures is None:textures=struct.pack("<II",20,0)+bytes(12)
        start=len(blobs)
        # Use the same GPU allocation class as the nine-hero field plus two NPCs.
        blobs.extend(struct.pack("<4I",0x80000000+start,len(refs),16+len(headers)+len(bones),294736))
        blobs.extend(headers)
        blobs.extend(bones)
        blobs.extend(textures)
        put(blobs,0,len(blobs))
        put(blobs,4,start)
        result=(bytes(meta),compress(blobs))
        self.cache[key]=result
        return result

    def assign(self,room,refs,*,ladders=False):
        # A later field may reuse this room's original guest. In particular,
        # the secret silver bird can appear after the farm in any permutation.
        # Cache the untouched roster before replacing its DAT and BSX.
        if room in SHARED_ACTORS:self.source(room)
        guest=hasattr(self.layout,"hidden_actor")
        if guest:refs=refs+[self.layout.hidden_actor]
        field=self.layout[room]
        info,bsx=self.compose(refs,field.ev.scale,cabin=room in (489,648),ladders=ladders)
        field.map.sections[6]=info
        field.ev.numModels=len(refs)
        field.ev.actorNames=["Control"]+[f"PE{i}" for i in range(len(refs))]
        if guest:field.actor(len(refs),bytes((0xa1,len(refs)-1,0xa0,10)))
        self.layout.install(room,"BSX",bsx)


CONTACTS={
    "cosmo":(541,8),"kalm":(335,7),"farm":(345,3),"mine":(450,10),"fort":(356,9),
    "junon":(429,7),"underwater":(405,8),"slums":(154,6),"reactor":(117,2),
    "church":(189,5),"market":(210,4),"highway":(117,4),"corel":(450,10),"prison":(511,8),
    "saucer":(502,13),"gongaga":(335,7),"gi":(546,9),"nibel":(284,10),"rocket":(558,9),
    "pagoda":(586,13),"temple":(600,9),"bone":(617,4),"cliff":(686,8),
    "crater":(744,1),"weapons":(72,8),"maze":(700,8),"mideel":(712,9),
}
SHARED_ACTORS={room for room,_ in [*CONTACTS.values(),CHEST,ORB,POTION]} | {72,335,345,343,438,497,511,515,601,617,786,282}

def party_models():
    return [(BASE_MODELS,j) for j in range(9)]

