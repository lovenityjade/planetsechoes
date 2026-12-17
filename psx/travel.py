"""Join the airship, the real world map and the shuffled field network."""
import struct
from .vm import bit,setb,setw,jump
from .state import OPTION
from .layout import Overlay,WORLD
from .compress import compress,unpack

def board():
    # The game checks both the vehicle and the airborne flag. The first take-off
    # branch supplies actual world mesh coordinates rather than stale save data.
    return b"".join([setw(2,0,1570),bit(13,133,3),bit(13,133,6),setb(1,127,48),
                     setb(13,253,3),bit(13,91,7,False),jump(45,0,0,0,0)])

def words(*v):return struct.pack("<%dH"%len(v),*v)

def edit_script(buf,base,length,options):
    old=words(0x110,16,0x110,4,0x308,0x100,0x110,51,0x110,3979,0x309)
    pos=buf.find(old,base,base+length)
    if pos<0:raise ValueError("Missing launch script")
    # Kalm approach from the normal WM2 exit. Skip the automatic Crater cutscene.
    buf[pos:pos+len(old)]=words(0x110,24,0x110,13,0x308,0x100,0x110,5078,0x110,6432,0x309)
    start=base+0x400
    where=base+6
    root=struct.unpack_from("<H",buf,where)[0]
    if root!=26 or buf[start+52:start+58]!=words(0x100,0x11c,0):
        raise ValueError("Unknown world system event")
    # Re-evaluate encounters on every return from field/battle. Bank 0 exposes
    # all of the field banks as a single bit array.
    _,idx,n=OPTION["encounters"]
    value=words(0x114,(256+idx)*8+n) if options["frequency"] else words(0x110,0)
    on=words(0x100,0x110,1,0x32b)
    lo=start
    while True:
        at=buf.find(on,lo,base+length)
        if at<0:break
        buf[at+2:at+6]=value
        lo=at+8
    hook=words(0x100)+value+words(0x32b,0x200,root)
    address=(length-0x400-32)//2
    at=start+2*address
    if any(buf[at:at+len(hook)]):raise ValueError("No free world event space")
    struct.pack_into("<H",buf,where,address)
    buf[at:at+len(hook)]=hook

def speed(dst,options):
    from .title import words as mips
    # The world controller multiplies the time step by 30 (on foot),
    # 60 (mount) or 120 (Highwind). Leave turning and altitude alone.
    def patch(pos,before,after):
        if dst[pos:pos+4*len(before)]!=mips(*before):
            raise ValueError(f"Unexpected world movement code at {pos:#x}")
        dst[pos:pos+4*len(before)]=mips(*after)
    n=int(options["highwind_speed"][0])
    if n!=1:
        patch(0x2314,[0,0x00031100,0x00431023,0x080288df,0x000288c0],
                     [0x34020000|120*n,0x00430019,0,0x080288df,0x00008812])
    if options["fast_world"]:
        patch(0x2378,[0x00028840],[0x00028880])
        patch(0x2340,[0x00028880],[0x000288c0])

def apply(layout,terrain,plan,progress=lambda fraction:None):
    d=layout.d
    src=d.read("WORLD/FIELD.TBL")
    dst=terrain.world_table(plan.routes)
    overlay=Overlay(d,WORLD)
    speed(overlay.data,plan.o)
    at=overlay.data.index(src)
    overlay.data[at:at+len(src)]=dst
    d.replace("WORLD/FIELD.TBL",dst)
    overlay.write()
    data=bytearray(d.read("WORLD/WM0.EV"))
    edit_script(data,0,len(data),plan.o)
    d.replace("WORLD/WM0.EV",data)
    files=[f"WORLD/WM{i}{suffix}.TXZ" for i in "0123456789A" for suffix in ("","S")]
    for i,name in enumerate(files):
        raw=unpack(d.read(name))
        a,b=struct.unpack_from("<II",raw,20)
        edit_script(raw,a+4,b-a-4,plan.o)
        d.replace(name,compress(raw))
        progress((i+1)/len(files))

