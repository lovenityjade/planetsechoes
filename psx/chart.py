"""Put live check states on the large retail Select map only."""
import struct
from collections import defaultdict
from engine.data import AREAS
from . import state as st
from .atlas import ANCHORS,world_positions
from .ledger import flag
from .native import MODULES,payload
from .title import jump,words
from .ff7.ff7text import encode

MESSAGES=0x1e5f0
INDEX=0x1f1e0
TABLE=0x1f5f0
HOOK=0x1c9a0

def index(p,positions):
    """One aggregate per geographical point, retaining per-check locks."""
    clusters=defaultdict(list)
    checks=defaultdict(list)
    for i,c in enumerate(p.checks):
        if not c.hidden:checks[c.area].append((i,c))
    for k,r in p.routes.items():
        if not checks[k]:continue
        x,y=positions[ANCHORS[r.origin]]
        if not 0<=x<216 or not 0<=y<168:raise ValueError("Off-map tracker position")
        clusters[x,y].append((k,r))
    data=[len(clusters)]
    for (x,y),routes in clusters.items():
        data.extend([x+y*256,len(routes)])
        for k,r in routes:
            entry=1+list(AREAS).index(k) if p.race_routes else 0
            if entry>63 or len(r.needs)>7 or len(checks[k])>63:raise ValueError("World marker overflow")
            data.append(entry<<10|int(r.shortcut)<<9|len(r.needs)<<6|len(checks[k]))
            data.extend(flag(st.OWN[v]) for v in r.needs)
            for i,c in checks[k]:
                kind=3 if c.kind in ("boss","arena") else 4 if c.kind=="shop" else 1
                if i>=512 or len(c.needs)>15:raise ValueError("World marker check overflow")
                data.append(len(c.needs)<<12|kind<<9|i)
                data.extend(flag(st.OWN[v]) for v in c.needs)
    raw=struct.pack(f"<{len(data)}H",*data)
    if len(raw)>TABLE-INDEX:raise ValueError("World marker data overlaps field table")
    return raw

def apply(d,raw,p):
    if not p.o["map_tracker"]:return
    before=bytes.fromhex("0000a38c 24104700 24186600 25186200 0000a3ac")
    if raw[HOOK:HOOK+20]!=before:raise ValueError("Unexpected US large map primitive")
    # Keep the area names, mount and stable prompts intact. Retire late-game
    # story and tutorial lines, retaining valid text for every old message ID.
    count,first=struct.unpack_from("<HH",raw,MESSAGES)
    start=struct.unpack_from("<H",raw,MESSAGES+100)[0]
    if (count,first,start)!=(62,126,1612):raise ValueError("Unexpected US world message bank")
    code_addr,space=MODULES["chart"]
    loc=code_addr-0x800a0000
    if loc+space>INDEX:raise ValueError("Invalid world marker layout")
    entries={}
    end=MESSAGES+start
    lines={49:"Wait a minute.",50:"Wait a minute.",51:"Wait a minute.",
           52:"Place a landmark with [OK].",60:"{CID}\nFight on the ground!"}
    for i in range(49,count):
        line=lines.get(i,"")
        if line not in entries:
            msg=encode(line,True,False)
            entries[line]=end-MESSAGES
            raw[end:end+len(msg)]=msg
            end+=len(msg)
        struct.pack_into("<H",raw,MESSAGES+2*i+2,entries[line])
    if end>loc:raise ValueError("World messages overlap map code")
    raw[loc:loc+space]=payload("chart").ljust(space,b"\0")
    raw[INDEX:TABLE]=index(p,world_positions(d)).ljust(TABLE-INDEX,b"\0")
    # Replace the OT head update only. The map FT4 is already linked, and
    # the original function restores its stack and saved registers on return.
    raw[HOOK:HOOK+20]=words(0x00402021,jump(code_addr,True),0,0,0)
