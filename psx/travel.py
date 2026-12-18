"""Join the airship, the real world map and the shuffled field network."""
import struct
from .vm import bit,setb,setw,jump
from .state import OPTION
from .layout import Overlay,WORLD
from .compress import compress,unpack
from engine.data import BATTLE_LOBBY
from engine.settings import stream

OVERWORLD_TABLE=0x1d9e8
OVERWORLD_HOOK=0x17e5c

def random_battles(raw,p,scenes):
    """Edit all 16 regions × four surface types in the US world overlay.

    The low ten bits select the formation. Preserve the six-bit weights
    including the back, pincer and side rolls. A chocobo lure still needs
    the original rating and capture script, so its four slots remain intact.
    """
    from .title import words as mips,jump as branch
    from .combat import enemy_ids
    o=p.o
    if raw[OVERWORLD_TABLE:OVERWORLD_TABLE+4]!=bytes.fromhex('01202640'):
        raise ValueError("Unexpected US world encounter table")
    # Yuffie joins via recruitment. Do not send the team to the retired
    # Mystery Ninja event. At this point s1 addresses the selected table.
    # Use a padding byte for the local level, clearing any stale dungeon
    # value when encounters keep their original levels.
    old=mips(0x3c01800c,0x242172f4,0x00330821,0x90230000,0)
    if raw[OVERWORLD_HOOK:OVERWORLD_HOOK+len(old)]!=old:
        raise ValueError("Unexpected world recruitment check")
    raw[OVERWORLD_HOOK:OVERWORLD_HOOK+len(old)]=mips(
        0x9223001e,0x3c02800a,0xa043d463,branch(0x800b7f3c),0xa043d469)
    levels={(s,i):enemy[32] for s,i,enemy in scenes.enemies()}
    frequency=o["frequency"]
    for row in range(64):
        at=OVERWORLD_TABLE+32*row
        if raw[at] not in (0,1) or any(raw[at+30:at+32]):
            raise ValueError("Unexpected world terrain entry")
        if not raw[at]:continue
        if not frequency:
            raw[at]=0
            continue
        raw[at+1]=min(255,max(1,round(raw[at+1]*100/frequency)))
        if not (o["enemizer"] or o["tonberries"]):continue
        rng=stream(p.digest,"world-encounters/"+str(row))
        total=weight=0
        for slot in range(10):
            loc=at+2+2*slot
            n=struct.unpack_from("<H",raw,loc)[0]
            if not n>>10:continue
            if slot<6:
                original=n&1023
                lv=max(levels[original//4,i] for i in enemy_ids(scenes,[original]))
                weight+=n>>10
                total+=(n>>10)*lv
            chosen=738 if o["tonberries"] else rng.choice(BATTLE_LOBBY)
            struct.pack_into("<H",raw,loc,n&0xfc00|chosen)
        if not weight:raise ValueError("World terrain without ordinary encounters")
        raw[at+30]=round(total/weight)

def board():
    # The game checks both the vehicle and the airborne flag. The first take-off
    # branch supplies actual world mesh coordinates rather than stale save data.
    return b"".join([setw(2,0,1570),bit(13,133,3),bit(*OPTION["airborne"]),setb(1,127,48),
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
    from .archive import Scenes
    d=layout.d
    src=d.read("WORLD/FIELD.TBL")
    if len(src)!=128*12 or any(src[-12:]):raise ValueError("Occupied US alternative world exit")
    dst=terrain.world_table(plan.routes)
    overlay=Overlay(d,WORLD)
    from . import chart,approach
    chart.apply(d,overlay.data,plan)
    ports=approach.data(d,plan,terrain)
    approach.install(overlay.data)
    speed(overlay.data,plan.o)
    random_battles(overlay.data,plan,Scenes(d.read("BATTLE/SCENE.BIN")))
    at=overlay.data.index(src)
    overlay.data[at:at+len(src)]=dst
    d.replace("WORLD/FIELD.TBL",dst)
    overlay.write()
    data=bytearray(d.read("WORLD/WM0.EV"))
    edit_script(data,0,len(data),plan.o)
    approach.inject(data,0,len(data),ports)
    d.replace("WORLD/WM0.EV",data)
    files=[f"WORLD/WM{i}{suffix}.TXZ" for i in "0123456789A" for suffix in ("","S")]
    for i,name in enumerate(files):
        raw=unpack(d.read(name))
        a,b=struct.unpack_from("<II",raw,20)
        edit_script(raw,a+4,b-a-4,plan.o)
        approach.inject(raw,a+4,b-a-4,ports)
        d.replace(name,compress(raw))
        progress((i+1)/len(files))

