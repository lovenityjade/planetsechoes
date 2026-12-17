"""Enemy Skill assignments. Match a species across every copy of its scene."""
from engine.settings import stream
from engine.data import BATTLE_LOBBY
from .combat import enemy_ids
from .native import payload,symbol
from .title import words,jump

OFFSET=0x524e0
ENTRY=0x52680

def mappings(p,scenes):
    rng=stream(p.digest,"study")
    carriers=bytearray(384)
    spells=list(range(72,96))
    if p.o["skill_locations"]:
        room=sorted(enemy_ids(scenes,BATTLE_LOBBY))
        if len(room)!=24:raise ValueError("Training room must cover all Enemy Skills")
        order=spells.copy()
        rng.shuffle(order)
        for kind in range(365):carriers[kind]=rng.choice(order)
        for kind,spell in zip(room,order):carriers[kind]=spell
    if p.o["enemy_skills"]:
        stream(p.digest,"learned").shuffle(spells)
    return bytes(carriers)+bytes(spells)

def apply(raw,p,scenes):
    learning=p.o["enemy_skills"] or p.o["skill_locations"]
    lengths=bytes(("Normal","Short","Skip").index(p.o[k]) for k in ("summon_length","limit_length"))
    knowledge=p.o["maximum_knowledge"] and not p.o["no_limits"]
    lengths+=bytes([knowledge])
    if knowledge:
        # Tifa's stock combo assumes the seven consecutive attacks 21..27.
        # Keep the stock handling of Cait Sith's Slots, use the ordinary
        # selection list for borrowed attacks on all nine party members.
        if raw[0x3f18c:0x3f190]!=words(0x14640008):raise ValueError("Unexpected combo selector")
        raw[0x3f18c:0x3f190]=words(0x10000008)
    if not (learning or any(lengths)):return
    if any(raw[OFFSET:0x52960]):raise ValueError("Unexpected study pad")
    data=(mappings(p,scenes) if learning else bytes(408))+lengths
    raw[OFFSET:OFFSET+len(data)]=data
    code=payload("study")
    raw[ENTRY:ENTRY+len(code)]=code
    if any(lengths):
        if raw[0xa930:0xa938]!=words(0xa2200004,0xa6220006):
            raise ValueError("Unexpected presentation queue")
        raw[0xa930:0xa934]=words(jump(symbol("study","present"),True))
    if not learning:return
    if raw[0xc57c:0xc594]!=words(0x8c630028,0,0x14620004,0x00101040,jump(0x800ab788,True),0):
        raise ValueError("Unexpected Enemy Skill handler")
    raw[0xc57c:0xc594]=words(jump(symbol("study","entry"),True),0,0,0,0,0)

