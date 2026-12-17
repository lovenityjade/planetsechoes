"""Install the guest scaling module and calculate the unshuffled strength per arena."""
import struct
from .layout import Overlay
from .native import payload,symbol
from .title import jump,words
from .archive import Scenes
from .combat import enemy_ids
from engine.data import BOSSES

BATTLE="BATTLE/BATTLE.X"
PAD=0x31530
CONFIG=0x324f0
OPTIONS=("one_hp","frogs","showdown","boss_sense","permadeath","fast_battle")

def references(scenes):
    tables={}
    for s,n,enemy in scenes.enemies():
        tables[s,n]=(enemy[32],struct.unpack_from("<I",enemy,164)[0])
    results={}
    for n in (*BOSSES,924):
        enemies=[tables[n//4,i] for i in enemy_ids(scenes,[n]) if (n//4,i) in tables]
        if not enemies:raise ValueError(f"Empty boss formation {n}")
        results[n]=max(enemies,key=lambda a:a[1])
    return results

def hook(raw,pos,was,to):
    if raw[pos:pos+4]!=words(jump(was,True)):raise ValueError(f"Unexpected battle hook at {pos:#x}")
    raw[pos:pos+4]=words(jump(to,True))

def apply(d,p):
    overlay=Overlay(d,BATTLE)
    raw=overlay.data
    if any(raw[PAD:PAD+4096]) or raw[PAD+4096:PAD+4104]!=words(0x03e00008,0):raise ValueError("Unexpected US battle pad")
    raw[PAD:PAD+8]=words(0x03e00008,0)
    code=payload("battle")
    raw[PAD+16:PAD+16+len(code)]=code
    o=p.o
    scale=["Location","Player","Hybrid","Vanilla"].index(o["scaling"])
    struct.pack_into("<HHBb6B",raw,CONFIG,o["boss_hp"],o["enemy_hp"],scale,o["scale_bias"],*(int(o[k]) for k in OPTIONS))
    hook(raw,0x1337c,0x800c61c0,symbol("battle","entry"))
    overlay.write()
