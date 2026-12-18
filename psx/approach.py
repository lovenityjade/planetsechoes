"""Direct, local Highwind approaches at the landmarks in the US WM0 script."""
import struct
from .atlas import ANCHORS,world_coordinates
from .ff7.ff7text import encode
from .native import MODULES,payload
from .title import jump,words
from engine.data import AREAS

SCRIPT=0x800d05ec
GATE=0x800bf1a0
END=0x800d75a0
# The original south gate, port or village anchors the cluster. Additional
# approaches are placed on distinct sides of the same landmark.
OFFSETS={"slums":(-3400,0),"church":(3600,-2700),"market":(0,1200),
         "reactor":(-3100,-4500),"tower":(0,-3200),"highway":(3400,1250),
         "raid":(0,-6800),"underwater":(-3500,2600),"prison":(0,4000),
         "gi":(3800,-2000),"basement":(3500,0),"pagoda":(-2700,-3000),
         "dachao":(2700,-3000),"altar":(0,-4200),"maze":(0,4800)}

def coordinates(d):
    positions=world_coordinates(d)
    return {k:(positions[i][0]+OFFSETS.get(k,(0,0))[0],
               positions[i][1]+OFFSETS.get(k,(0,0))[1]) for k,i in ANCHORS.items()}

def data(d,p,t):
    addr,capacity=MODULES["approach"]
    config=bytearray(4+16*(len(p.routes)+1))
    config[0]=len(p.routes)
    room,u,v,tri,face=t.points[72]
    struct.pack_into("<4H2h2H",config,4+16*len(p.routes),0,0,0,face,u,v,tri,room)
    world=coordinates(d)
    for i,route in enumerate(p.routes.values()):
        x,z=world[route.origin]
        room,u,v,tri,face=t.points[AREAS[route.target].entry]
        struct.pack_into("<4H2h2H",config,4+16*i,round(x/8),round(z/8),len(config),face,u,v,tri,room)
        # Always the local name. Even in a shuffled race, approach labels
        # cannot reveal which destination will open behind the entrance.
        config.extend(encode("☐  "+AREAS[route.origin].name,True,False))
    if len(config)+capacity>END-addr:raise ValueError("Highwind approaches exceed WM0 event space")
    return payload("approach").ljust(capacity,b"\0")+config

def install(overlay):
    # The other world overlays (submarine, glacier) have different scripts.
    # Only call into the unused end of WM0 when on the overworld.
    gate=GATE-0x800a0000
    code=words(0x3c02000e,0x8c425634,0,0x14400003,0,
               jump(MODULES["approach"][0]),0,jump(0x800b85d4),0)
    if any(overlay[gate:gate+len(code)]):raise ValueError("Unexpected US world dispatch space")
    if overlay[0x4ae4:0x4aec]!=words(jump(0x800b85d4,True),0):raise ValueError("Unexpected world dialog update")
    overlay[0x4ae4:0x4ae8]=words(jump(GATE,True))
    overlay[gate:gate+len(code)]=code

def inject(buf,base,length,block):
    # The retail world chases must not fire the old story battles. The
    # WEAPON encounters are now ordinary, seeded guardian checks. Leave
    # every exported entry callable with an immediate script return.
    ev=dict(struct.iter_unpack("<HH",buf[base:base+0x400]))
    # Actor 3's update calls function 0x14 whenever it approaches the
    # northern barrier before story step 1580 (0x218 = 0x204 + 0x14).
    # It pushes the player away and opens Cid's old message in a loop.
    # Skip that story block only, keeping the preceding distance update.
    # The standalone EV has an extra four words at the head of the event.
    barrier=ev[0x4300]-82
    where=base+0x400+2*barrier
    if (barrier-ev[0x4302] not in (10,14) or
        struct.unpack_from("<7H",buf,where-2)!=(0x30d,0x100,0x11c,0,0x110,1580,0x60) or
        struct.unpack_from("<4H",buf,where+34)!=(0x100,0x110,3,0x218)):
        raise ValueError("Unexpected US Highwind barrier")
    struct.pack_into("<H",buf,where,0x203)
    lo,hi=ev[0x4b02],ev[0x4002]
    retired={i-lo for key,i in ev.items() if lo<=i<hi}
    if hi-lo!=0x5e1 or retired!={0,0x25d,0x3ac,0x43e,0x52d,0x5b5}:
        raise ValueError("Unexpected WM0 chase scripts")
    pos=base+0x400+2*lo
    buf[pos:pos+2*(hi-lo)]=bytes(2*(hi-lo))
    for i in retired:struct.pack_into("<H",buf,pos+2*i,0x203)
    at=base+MODULES["approach"][0]-SCRIPT
    if at+len(block)>base+length-32 or any(buf[at:at+len(block)]):
        raise ValueError("Occupied WM0 script space")
    buf[at:at+len(block)]=block
