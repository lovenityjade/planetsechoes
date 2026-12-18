"""Build a spoiler-free, fixed width binary index for the in-game tracker."""
from collections import defaultdict
import struct
from engine.data import AREAS, HEROES, SUPPORTS, VEHICLES, KEYS, RELICS, SUMMONS, BOSSES
from engine.goals import GOALS
from engine.rooms import fields,ship_rooms,title
from . import state as st
from .ff7.ff7text import encode
from .native import MODULES,payload,symbol
from .layout import SCUS,append_sectors
from .title import jump,words

DATA=MODULES["tracker"][1]
# The overlay must end before the two nine-sector buffers in menu.h.
# One preserves the field's VRAM, the other stages a new atlas page.
CAPACITY=0xe000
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
    items,crew,tracked_bosses=st.tracked(p)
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
        raw=charts.get(("camera",room),b"")
        camera=0xffff if raw is None else block(raw) if raw else 0
        rooms.extend(struct.pack("<I3H4BH",lba,name(desc),room,len(checks)//12,len(grouped[room]),area,a,b,camera))
        for i,c in grouped[room]:
            x,y=markers.get(c.id,(80,56))
            text=TITLES.get(c.kind,c.label)
            checks.extend(struct.pack("<HH4B4s",name(text),flag(st.done(i)),x,y,KINDS.index(c.kind),area,needs(c.needs,4)))
    for ai,(k,r) in enumerate(p.routes.items()):
        a=AREAS[k]
        n0=len(checks)//12
        r0=len(rooms)//16
        x,y=positions.get(k,(80,56))
        local=fields(k,o)
        for room,desc in local:add_room(room,desc,ai)
        access=int(r.shortcut)
        if p.race_routes:access|=(1+list(AREAS).index(k))<<1
        areas.extend(struct.pack("<HH2BHH3Bx6s",name(a.name),name(AREAS[r.origin].name),x,y,r0,n0,
                                 len(local),len(checks)//12-n0,access,needs(r.needs,6)))
    for i in ship_rooms(o):add_room(i,"Highwind" if i==72 else title(i,o),255)
    for k in tokens:
        icon=HEROES.index(k) if k in HEROES else 255
        icons.extend(struct.pack("<4H",name(k),flag(st.OWN[k]),icon,0))
    for ident in tracked_bosses:
        bosses.extend(struct.pack("<2H",name(BOSSES[ident]),flag(st.BOSSES_WON[ident])))
    for k in o["goals"]:
        g=GOALS[k]
        pairs=list(p.targets(k).items())
        if len(pairs)>3:raise ValueError("Native tracker supports three hybrid quotas")
        sources=[st.offset(4,st.COUNTS[a]) for a,_ in pairs]+[0]*(3-len(pairs))
        quotas=[v for _,v in pairs]+[0]*(3-len(pairs))
        contracts.extend(struct.pack("<10H",name(g.name),name(AREAS[g.area].name),flag(st.VALIDATED[k]),name(g.npc),*sources,*quotas))
    mode=sum(1<<i for i,x in enumerate(["map_tracker","minimap","character_tracker","boss_tracker","race","logic"]) if (o[x]=="Glitch" if x=="logic" else o[x]))
    flags=o["party_size"]|sum(int(bool(value))<<i for i,value in enumerate((
        not o["permanent_party"],o["phs_anywhere"],o["frequency"],o["chest_counter"],
        o["ironman"] and not o["no_saving"],o["save_anywhere"],o["reward"]=="Black Materia",
        o["showdown"],o["remember_cursor"],"heart" in o["goals"],
        not o["ironman"] and not o["no_saving"]),2))
    seal=name(p.seal)
    tail=[block(raw) for raw in (areas,rooms,checks,icons,bosses,contracts)]
    struct.pack_into("<16H2I",output,0,len(p.routes),len(rooms)//16,len(checks)//12,len(items),len(crew),
                     len(bosses)//4,len(contracts)//20,mode,*tail,seal,o["required"],world,flags)
    if len(output)>CAPACITY-DATA:raise ValueError("Native tracker metadata does not fit")
    return bytes(output)

def apply(d,p,charts):
    binary=payload("tracker").ljust(DATA,b"\0")+index(p,charts)
    lba,size=append_sectors(d,binary)
    # In slot 9 the code is a pair of init/frame callbacks inside the
    # original menu. Slot 14 remains the standalone diagnostic viewer.
    old=d["MENU/FORMMENU.MNU"]
    for slot in (9,14):
        d.patch(SCUS,0x39760+slot*8,words(lba,size),expect=words(old.lba,old.n*2048))
    for table,func,previous in ((0x493a8,"submenu_init",0x801d0c1c),(0x493fc,"submenu_frame",0x801d0e94)):
        d.patch(SCUS,table-0xf800+9*4,words(symbol("tracker",func)),expect=words(previous))
    d.patch(SCUS,0x492a8-0xf800,encode("Echoes",True,False).ljust(12,b"\0"),
            expect=encode("PHS",True,False).ljust(12,b"\0"))
    d.patch(SCUS,0x155fc,words(jump(0x801d0000,True)),expect=words(jump(0x801d1a6c,True)))
    return len(binary)
