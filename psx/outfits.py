"""Fit the three outfits in the player's mansion scene to the playable actors."""
import struct
from .compress import compress,unpack
from .layout import install
from .models import Source,u32,put

COSTUMES={"CLOUD":(4,0),"EARITH":(6,1),"TIFA":(5,3)}

def costume(bcx,source,model):
    meta=u32(bcx,4)
    header=bytearray(bcx[meta:meta+36])
    nb,np=model.header[23],model.header[35]
    if header[2]!=nb or header[4]!=3 or model.header[47]<3:raise ValueError("Unexpected playable skeleton")
    header[3]=np
    # Only the first three animations belong to a free-roaming actor.
    motion=4*nb+32*np
    table=bytearray(model.body[:motion+48])
    data=bytearray(8)
    for field,old in model.pointers.items():
        if field>=len(table):continue
        put(table,field,0x80000000+len(data))
        data.extend(source.data[old:source.ends[old]])
    struct.pack_into("<HHI",header,24,4*nb,motion,0x80000000+len(data)+36)
    put(data,4,len(data))
    data.extend(header)
    data.extend(table)
    put(data,0,len(data))
    if len(data)>0x4000:raise ValueError("Costume exceeds the field character buffer")
    return compress(data)

def field(layout):
    scene=Source(layout,209)
    battle(layout,scene)
    layout.costume_parts={}
    for hero,(idx,bcx) in COSTUMES.items():
        old=layout.d[f"FIELD/{hero}.BCX"]
        pos=0x3f08c+bcx*8
        if struct.unpack_from("<II",layout.overlay.data,pos)!=(old.lba,old.size):
            raise ValueError("Unexpected BCX index")
        data=costume(unpack(layout.d.read(old.name)),scene,scene.models[idx])
        new=install(layout.d,old,data)
        struct.pack_into("<II",layout.overlay.data,pos,new.lba,new.size)
        layout.costume_parts[bcx+1]=scene.models[idx].header[35]


from .mesh import Mesh,Skeleton

def tint(target):
    def apply(r,g,b):
        shade=min(235,85+max(r,g,b)*3//5)
        return tuple(min(255,v*shade//190) for v in target)
    return apply

def garment(part,scene,model,index,scale,offset=(0,0,0),*,swap=False):
    """Transfer one solid piece of the mansion costume onto a battle joint."""
    base=model.header[23]*4+index*32
    h=model.body[base:base+32]
    if sum(h[4:8]):raise ValueError("Costume contains field-only face textures")
    q=u32(h,24)&0x7fffffff
    data=scene.data
    p,_,end=struct.unpack_from("<3H",h,14)
    p+=q
    first=len(part.vertices)
    lighting=[]
    for x,y,z,_ in struct.iter_unpack("<4h",data[q+4:q+4+8*h[2]]):
        lighting.append(min(236,max(108,174+(y-x-z//3)//3)))
        if swap:x,y=y,-x
        part.vertices.append(tuple((v*s)//100+k for v,s,k in zip((x,y,z),scale,offset)))
    for kind,count in enumerate(h[8:12]):
        n=3+kind%2
        for _ in range(count):
            indices=list(data[p:p+n])
            p+=4
            colors=[]
            for i in indices:
                colors.append(tuple(min(255,c*lighting[i]//220) for c in data[p:p+3]))
                if kind>=2:p+=4
            if kind<2:p+=4
            part.polygon([i+first for i in indices],colors)
    if p!=q+end:raise ValueError("Mansion mesh bounds mismatch")

def dress(skeleton,scene,name):
    model=scene.models[COSTUMES[name][0]]
    parts=skeleton.parts
    def fit(bone,source,scale,offset=(0,0,0),**kw):
        if bone not in parts:raise ValueError("Missing joint")
        parts[bone]=Mesh()
        garment(parts[bone],scene,model,source,scale,offset,**kw)
    if name=="CLOUD":
        fit(1,0,(90,88,116),(0,0,8))
        fit(2,1,(88,76,113))
        for bone,index in [(6,4),(11,7)]:
            fit(bone,index,(89,87,178))
            fit(bone+1,index+1,(82,77,91))
        for bone,index in [(15,10),(20,13)]:
            fit(bone,index,(101,94,162))
            fit(bone+1,index+1,(95,87,121))
            parts[bone+2].recolor(tint((107,66,44)))
            parts[bone+3].recolor(tint((92,57,33)))
        # Preserve Cloud's animated face texture, attach both braids to the
        # head joint, and fit the silhouette under the ribbon.
        head=parts[3]
        head.vertices=[(x*4//5,y*4//5,-105+(z+105)//2) if z<-105 else (x,y,z)
                       for x,y,z in head.vertices]
        garment(head,scene,model,3,(54,47,70),(0,6,-5))
    if name=="EARITH":
        fit(1,0,(90,88,110))
        fit(2,1,(83,76,95))
        for bone,index in [(11,5),(16,8)]:
            fit(bone,index,(71,73,145))
            fit(bone+1,index+1,(64,61,87))
        for bone in (20,21,25,26,28,29):
            parts[bone].recolor(tint((184,14,28)))
        for bone in (22,23,30,31):parts[bone].recolor(tint((150,27,33)))
    if name=="TIFA":
        fit(1,1,(85,80,91))
        fit(9,0,(92,90,96),swap=True)
        for bone,index in [(26,4),(31,7)]:
            fit(bone,index,(68,69,164))
            fit(bone+1,index+1,(57,63,84))
        for bone in (11,18):parts[bone].recolor(tint((83,38,208)))
        for bone in (15,16,22,23):parts[bone].recolor(tint((89,41,236)))

def battle(layout,scene):
    for name in (*COSTUMES,"HICLOUD"):
        path=f"ENEMY6/{name}.LZS"
        original=layout.d.read(path)
        skeleton=Skeleton(original)
        dress(skeleton,scene,"CLOUD" if name=="HICLOUD" else name)
        result=skeleton.encode()
        if len(result)>len(original):raise ValueError(f"{name} outfit exceeds original disc space")
        layout.d.replace(path,result)



def flashback(cast):
    """Use a local BSX actor. The engine's global BCX cache only has nine slots."""
    cast.layout.hidden_actor=(282,3)
    model=cast.source(282).models[3]
    keep=4*model.header[23]+32*model.header[35]+3*16
    model.meta=model.meta[:3]+b"\x03"+model.meta[4:]
    model.header=model.header[:47]+b"\x03"
    model.body=model.body[:keep]
    model.pointers={i:k for i,k in model.pointers.items() if i<keep}

