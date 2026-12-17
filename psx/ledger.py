"""Build a spoiler-free, fixed width binary index for the in-game tracker."""
from collections import defaultdict
import struct
from engine.data import AREAS, HEROES, SUPPORTS, VEHICLES, KEYS, RELICS, SUMMONS, BOSSES
from engine.goals import GOALS
from . import state as st
from .ff7.ff7text import encode
from .native import payload
from .layout import SCUS,append_sectors
from .title import jump,words

DATA=0x9000
CAPACITY=0x12000
KINDS=("ground","chest","boss","npc","shop","recruit","puzzle","game","arena")
TITLES={"ground":"Pickup","chest":"Chest","npc":"Mission","recruit":"Traveler","shop":"Special stock"}

def flag(key):
    bank,index,n=key
    return st.offset(bank,index)*8+n

def index(p,charts):
    o=p.o
    grouped=defaultdict(list)
    for i,c in enumerate(p.checks):
        if not c.hidden:grouped[c.room].append((i,c))
    crew=[h for h in HEROES if h not in o["excluded_characters"]]
    if o["avalanche"]:crew.extend(SUPPORTS)
    required={k for r in p.routes.values() for k in r.needs}|{k for c in p.checks for k in c.needs}
    relevant=required|set(o["inventory"])|{r.name for r in p.rewards.values()}
    if o["progressive_vehicles"]:relevant.update(VEHICLES)
    if o["reward"]=="Black Materia":relevant.add("Black Materia")
    items=[k for k in (*KEYS,*VEHICLES,*RELICS,*SUMMONS) if k in relevant]
    tokens=items+crew
    output=bytearray(40)
    strings={}
    def name(s):
        if s not in strings:
            strings[s]=len(output)
            output.extend(encode(s,True,False))
        return strings[s]
    def block(data):
        output.extend(bytes(-len(output)%4))
        off=len(output)
        output.extend(data)
        return off
    def needs(keys,n):
        if len(keys)>n:raise ValueError("Too many conditions for native tracker")
        return bytes(tokens.index(x) for x in keys).ljust(n,b"\xff")
    areas=bytearray()
    rooms=bytearray()
    checks=bytearray()
    icons=bytearray()
    bosses=bytearray()
    contracts=bytearray()
    world,positions=charts.get("world",(0,{}))
    def add_room(room,desc,area):
        lba,markers=charts.get(room,(0,{}))
        a,b=markers.get("@entry",(80,56))
        camera=block(charts["camera",room]) if ("camera",room) in charts else 0
        rooms.extend(struct.pack("<I3H4BH",lba,name(desc),room,len(checks)//12,len(grouped[room]),area,a,b,camera))
        for i,c in grouped[room]:
            x,y=markers.get(c.id,(80,56))
            text=TITLES.get(c.kind,c.label)
            checks.extend(struct.pack("<HH4B4s",name(text),flag(st.done(i)),x,y,KINDS.index(c.kind),len(rooms)//16-1,needs(c.needs,4)))
    for ai,(k,r) in enumerate(p.routes.items()):
        a=AREAS[k]
        n0=len(checks)//12
        r0=len(rooms)//16
        x,y=positions.get(k,(80,56))
        for room,desc in a.rooms:add_room(room,desc,ai)
        areas.extend(struct.pack("<HH4BHBB6s",name(a.name),name(AREAS[r.origin].name),x,y,r0,len(a.rooms),
                                 n0,len(checks)//12-n0,int(r.shortcut),needs(r.needs,6)))
    for i,desc in [(72,"Highwind"),(74,"Crew quarters")]:add_room(i,desc,255)
    for k in tokens:
        icon=HEROES.index(k) if k in HEROES else 255
        icons.extend(struct.pack("<4H",name(k),flag(st.OWN[k]),icon,0))
    for ident in BOSSES:
        if ident in p.bosses.values():
            bosses.extend(struct.pack("<2H",name(BOSSES[ident]),flag(st.BOSSES_WON[ident])))
    for k in o["goals"]:
        g=GOALS[k]
        pairs=list(p.targets(k).items())
        if len(pairs)>3:raise ValueError("Native tracker supports three hybrid quotas")
        sources=[st.offset(4,st.COUNTS[a]) for a,_ in pairs]+[0]*(3-len(pairs))
        quotas=[v for _,v in pairs]+[0]*(3-len(pairs))
        contracts.extend(struct.pack("<10H",name(g.name),name(AREAS[g.area].name),flag(st.VALIDATED[k]),name(g.npc),*sources,*quotas))
    mode=sum(1<<i for i,x in enumerate(["map_tracker","minimap","character_tracker","boss_tracker","race","logic"]) if (o[x]=="Glitch" if x=="logic" else o[x]))
    seal=name(p.seal)
    tail=[block(raw) for raw in (areas,rooms,checks,icons,bosses,contracts)]
    struct.pack_into("<16H2I",output,0,len(p.routes),len(rooms)//16,len(checks)//12,len(items),len(crew),
                     len(bosses)//4,len(contracts)//20,mode,*tail,seal,o["required"],world,0)
    if len(output)>CAPACITY-DATA:raise ValueError("Native tracker metadata does not fit")
    return bytes(output)

def apply(d,p,charts):
    binary=payload("tracker").ljust(DATA,b"\0")+index(p,charts)
    lba,size=append_sectors(d,binary)
    # Index 9 still points to FORMMENU for the main menu. Index 14 is the
    # forced party prompt, retired from all generated fields.
    table=0x39760+14*8
    old=d["MENU/FORMMENU.MNU"]
    d.patch(SCUS,table,words(lba,size),expect=words(old.lba,old.n*2048))
    d.patch(SCUS,0x155fc,words(jump(0x801d0000,True)),expect=words(jump(0x801d1a6c,True)))
    return len(binary)
