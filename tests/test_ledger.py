import struct

import pytest
from engine.plan import generate
from engine.data import AREAS
from engine.rooms import fields,ship_rooms
from psx.ledger import index,DATA,CAPACITY
from psx.atlas import ANCHORS
from psx.state import abi

@pytest.mark.parametrize("options",[
    {},{"dungeon_layout":"Compact"},{"map_tracker":False,"character_tracker":False,"boss_tracker":False,"minimap":False},
    {"race":True,"goals":["shards","checks","hybrid"],"required":2,"sapphire":True,"turks":True,
     "sephiroth":True,"avalanche":True,"logic":"Glitch","keycards":"Separate"},
    {"exclude":["islands","dachao","gi"],"minigames":"None","entrances":"Decoupled"}
])
def test_ledger(options):
    p=generate("Atlas",options)
    raw=index(p,{})
    assert len(raw)+DATA<=CAPACITY
    n,r,c,items,crew,bosses,goals,mode,a0,r0,c0,t0,b0,g0,seal,required,world,_=struct.unpack_from("<16H2I",raw)
    assert set(ANCHORS)==set(AREAS)
    assert n==len(p.routes) and c==len(p.checks) and r==len(ship_rooms(p.o))+sum(len(fields(k,p.o)) for k in p.routes)
    assert (mode&1)==p.o["map_tracker"]
    assert sorted({a0,r0,c0,t0,b0,g0})==[a0,r0,c0,t0,b0,g0]
    assert not any(i%4 for i in (a0,r0,c0,t0,b0,g0))
    assert items+crew<=96 and crew<=12
    assert required==p.o["required"] and goals==len(p.o["goals"])
    assert len(raw)==g0+goals*20
    api=abi(p)
    for ai,key in enumerate(p.routes):
        start,first,nr,nc=struct.unpack_from("<HHBB",raw,a0+20*ai+6)
        assert (nr,nc)==(len(fields(key,p.o)),sum(c.area==key for c in p.checks))
        for j,(ident,_) in enumerate(fields(key,p.o)):
            assert struct.unpack_from("<H",raw,r0+16*(start+j)+6)[0]==ident
    found=set()
    for i in range(r):
        lba,room_title,room,first,count,area,x,y,_=struct.unpack_from("<I3H4BH",raw,r0+16*i)
        if area==255:assert room in ship_rooms(p.o) and count==0
        rows=[v for v in p.checks if v.room==room]
        assert count==len(rows)
        for j,check in enumerate(rows):
            name,flag,px,py,kind,area_idx,needs=struct.unpack_from("<2H4B4s",raw,c0+12*(first+j))
            assert area_idx==area and name<c0 and list(p.routes)[area]==check.area
            offset,bit=api["locations"][check.id]
            assert flag==8*offset+bit
            assert flag not in found
            found.add(flag)
    assert len(found)==c

def test_largest_ledger_leaves_both_vram_buffers_intact():
    from engine.goals import GOALS
    from psx.atlas import SECTORS
    from psx.native import MODULES
    p=generate("Full map",dict(goals=[k for k in GOALS if k!="heart"],required=20,
        keycards="Separate",battle_square=True,fort_rewards=True,entrances="Decoupled",
        safe=True,piano=True,dig=True,password=True,rocket_code=True,
        avalanche=True,turks=True,sephiroth=True,character_gating=True))
    cameras={("camera",room):None for room in range(787)}
    size=DATA+len(index(p,cameras))
    # Even a full sector read of the final page must remain below the backup.
    assert (size+2047)//2048*2048<=CAPACITY
    assert MODULES["tracker"][0]+CAPACITY+2*SECTORS*2048==0x801e7000

def test_race_discovery_hides_the_permutation_until_arrival():
    from psx.state import arrival,offset,done
    options={"race":True,"entrances":"Decoupled","plando":{"entrances":{"kalm":"rocket"}}}
    p=generate("Map race",options)
    m=p.manifest()
    assert m["discover"] and p.routes["rocket"].origin=="kalm"
    assert [r["origin"] for r in m["routes"]]==list(AREAS)
    assert all(r["target"]==r["origin"] and r["back"] is None for r in m["routes"])
    assert not p.spoiler()
    assert generate("No shuffle",{"race":True}).race_routes is False
    raw=index(p,{})
    offset_table=struct.unpack_from("<H",raw,16)[0]
    for i,k in enumerate(p.routes):
        assert (raw[offset_table+20*i+12]>>1)==list(AREAS).index(k)+1
    reserve={offset(*arrival(k)) for k in AREAS}
    assert reserve==set(range(0xeac,0xec1))|set(range(0xe90,0xea4))
    assert all(offset(*done(i)[:2]) not in reserve for i in range(352))
