"""Extract climbing clips from the player's own US field animation banks."""
import struct
from .compress import unpack

CLIP=struct.Struct("<H4B3H")
# BCX order. Cloud, Tifa and Cid each have a ladder-only bank in Bone Village.
VILLAGE={0:(617,0),3:(617,1),5:(617,2)}
# Barret, Yuffie and Vincent have Cid's joint hierarchy after the accessory
# joints following the head. The two non-humanoid rigs keep their own gait.
FITTED={2:"BALLET",6:"YUFI",8:"VINCENT"}
CLIMBERS=frozenset((*VILLAGE,*FITTED,1))

def field_clip(source,model,extra):
    actor=source.models[model]
    header=actor.body[extra*16:extra*16+12]
    address=actor.pointers[extra*16+12]
    data=source.data[address:source.ends[address]]
    frames,bones,shifts,static,rotations,move,fixed,angles=CLIP.unpack(header)
    if (bones!=actor.meta[1] or move!=4+bones*8 or fixed!=move+frames*shifts*2
            or angles!=fixed+static*2 or angles+rotations*frames>len(data)):
        raise ValueError("Invalid ladder animation")
    return header,data

def pose(disc,name):
    bank=unpack(disc.read("FIELD/"+name+".BCX"))
    base=struct.unpack_from("<I",bank,4)[0]
    n=bank[base+2]
    table=base+36
    parents=tuple(bank[table+4*i+2] for i in range(n))
    start=table+struct.unpack_from("<H",bank,base+26)[0]
    _,bones,dynamic,static,_,_,offset,_=CLIP.unpack_from(bank,start)
    if bones!=n or dynamic or not static:raise ValueError("Invalid idle pose for "+name)
    ptr=struct.unpack_from("<I",bank,start+12)[0]&0x7fffffff
    height=struct.unpack_from("<h",bank,ptr+offset)[0]
    return parents,height,bank[ptr+4:ptr+4+8*n]

def fit(clip,parents,height,rest,source_parents):
    """Keep all animated joints and insert only static hair or cape joints."""
    header,data=clip
    frames,bones,dynamic,static,rotations,move,fixed,angles=CLIP.unpack(header)
    extra=len(parents)-bones
    kept=(*range(4),*range(4+extra,len(parents)))
    expected=tuple(p if p<4 or p==255 else p+extra for p in source_parents)
    if extra<0 or tuple(parents[i] for i in kept)!=expected or dynamic!=1 or data[4]!=0x20:
        raise ValueError("Incompatible ladder skeleton")
    accessories=rest[32:32+extra*8]
    for i in range(0,len(accessories),8):
        if accessories[i] or accessories[i+4:i+8]!=b"\xff\xff\xff\x00":
            raise ValueError("Animated joint in accessory pose")
    # Move the vertical root track to the recipient's idle height. Its
    # final frame sits at the original character's resting height.
    root=struct.unpack_from("<"+str(frames)+"h",data,move)
    out=bytearray(data)
    for i,y in enumerate(root):struct.pack_into("<h",out,move+2*i,height+y-root[-1])
    out[36:36]=accessories
    size=len(accessories)
    return CLIP.pack(frames,len(parents),dynamic,static,rotations,
                     move+size,fixed+size,angles+size),bytes(out)

def extra_clips(cast):
    # Aerith uses her own animation 6 in the Temple of the Ancients.
    clips={1:field_clip(cast.source(601),2,3)}
    cid=field_clip(cast.source(617),2,0)
    disc=cast.layout.d
    hierarchy=pose(disc,"CID")[0]
    for slot,name in FITTED.items():
        clips[slot]=fit(cid,*pose(disc,name),hierarchy)
    return clips
