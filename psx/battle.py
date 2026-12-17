"""Install the guest scaling module and calculate the unshuffled strength per arena."""
import struct
from .layout import Overlay
from .native import payload,symbol
from .title import jump,words
from .archive import Scenes
from .combat import enemy_ids,COMMON,RARE
from .party import limit_order
from engine.data import BOSSES

BATTLE="BATTLE/BATTLE.X"
PAD=0x31530
CONFIG=0x324f0
OPTIONS=("one_hp","frogs","showdown","boss_sense","permadeath","fast_battle")
RULES=("no_limits","no_items","no_healing","no_magic","materia_addict","free_escape","no_escape","price_of_life",
       "break_damage","break_hp","show_hp","show_cap","legends","zack_prayer","avalanche","turks_everywhere")
BATRES="BATTLE/BATRES.X"

def result_config(p):
    o=p.o
    return bytes([o["exp_split"]=="Divide",o["shared_exp"],o["level_cap"],
        o["one_hp"],o["tax"],o["permadeath"],o["no_limits"],o["random_limits"]])+b"".join(
        bytes(limit_order(p.digest,i)).ljust(8,b"\xff") for i in range(9))+bytes([o["maximum_knowledge"],o["last_standing"],o["party_size"],o["showdown"]])

def results(d,p):
    overlay=Overlay(d,BATRES)
    raw=overlay.data
    if (len(raw),struct.unpack_from("<I",overlay.header,4)[0])!=(0x193c,4):
        raise ValueError("Unexpected results overlay")
    # Preserve the four-byte stock BSS before storing any new data.
    raw.extend(bytes(0x1f00-len(raw)))
    raw.extend(result_config(p).ljust(256,b"\0"))
    raw.extend(payload("results"))
    for pos,was,label in ((0x7c8,0x800254d8,"entry"),(0x89c,0x801b0ef8,"award"),
                          (0x8bc,0x801b17cc,"learns"),(0x93c,0x801b0d14,"reserves"),
                          (0xf5c,0x801b1204,"growth")):
        hook(raw,pos,was,symbol("results",label))
    if p.o["break_hp"]:
        if raw[0x16a8:0x16ac]!=words(0x28622710):raise ValueError("Wrong HP limit")
        raw[0x16a8:0x16ac]=words(0x28624e21)
        raw[0x16b4:0x16b8]=words(0x34034e20)
    overlay.write()
    if p.o["fast_results"]:
        # Start the gauge animation immediately and use its native fast
        # path. Do not synthesize a confirmation on the item/level screens.
        for addr,before,after in ((0x21f90,0x94842d7c,0x34040001),
                                  (0x22a7c,0x94632d7c,0x34030001),
                                  # Move the whole pending gil amount once.
                                  (0x21548,0x2442ffff,0x00402821),
                                  (0x21554,0xac620000,0xac600000),
                                  (0x21560,0x24420001,0x00451021)):
            d.patch("SCUS_941.63",addr-0xf800,words(after),expect=words(before))
    if p.o["break_hp"]:
        # The engine holds signed 16-bit stats. Keep headroom for percentages.
        d.patch("SCUS_941.63",0x800+0xb2ec,words(0x28424e21),expect=words(0x28422710))
        d.patch("SCUS_941.63",0x800+0xb2f8,words(0x34024e20),expect=words(0x3402270f))
    if p.o["no_duplication"]:
        # Weapon and armour mastery each have their own newborn call.
        # Leave the rank-up mask and mastered AP word untouched.
        for pos in (0x7444,0x761c):
            d.patch("SCUS_941.63",0x800+pos,words(0),expect=words(jump(0x80025514,True)))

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

def config(p):
    o=p.o
    scale=["Location","Player","Hybrid","Vanilla"].index(o["scaling"])
    reroll=sum(1<<i for i,key in enumerate(("drops","steals","morphs")) if o[key])
    return struct.pack("<HHBb6B",o["boss_hp"],o["enemy_hp"],scale,o["scale_bias"],
                       *(int(o[k]) for k in OPTIONS))+bytes(o[k] for k in RULES)+bytes(
                   [(reroll or 7) if o["reroll_battle"] else 0,
                    ["Vanilla","Improved","Guaranteed"].index(o["steal_rate"]),o["rare_steal"],o["free_sense"]])

def loot_table(o=None):
    from .equipment import reserved
    keep=reserved(o or {})
    common=tuple(i for i in COMMON if i not in keep)
    values=(len(common),len(RARE),*common,*RARE)
    return struct.pack(f"<{len(values)}H",*values).ljust(0x400,b"\0")

def chained_phases(d,raw):
    """The retail engine loads a fresh formation mid-battle for Gunner and Hojo.

    A summon can occupy the initial temporary buffer after the opening frame.
    At the end of a phase transition fetch the initializer again, after the
    previous effect has finished. Rejoin the original state machine at case 4.
    """
    from .layout import append_sectors
    start=0x528f0
    target=0x800a0000+start
    if any(raw[start:0x52960]) or raw[0x1368c:0x13694]!=words(jump(0x800b353c),0):
        raise ValueError("Phase transition layout mismatch")
    lba,size=append_sectors(d,payload("formation"))
    program=words(
        0x3c040000|(lba>>16),0x34840000|(lba&65535), # a0 = LBA
        0x34050000|size,0x3c06801f,0x34c64000,       # a1 = size, a2 = temp arena
        jump(0x80033e34,True),0x00003821,
        jump(0x80034b44,True),0,0x1440fffd,0,        # wait until CD idle
        0x3c19a01f,0x37394000,0x0320f809,0,         # jalr through KSEG1
        jump(0x800b353c),0)
    raw[start:start+len(program)]=program
    raw[0x1368c:0x13690]=words(jump(target))

def apply(d,p):
    if p.o["no_intro"]:
        # Keep scene and GTE setup. Skip the distorted frame copy and VBlank
        # animator. The battle code enables display once its assets are ready.
        d.patch("SCUS_941.63",0x800+0x41f4,
            words(jump(0x80043938,True),0x00002021,jump(0x800144a4),0),
            expect=words(0x3c028007,0x94425dec,0x3c01801a,0xac20daa0))
    overlay=Overlay(d,BATTLE)
    raw=overlay.data
    if any(raw[PAD:PAD+4096]) or raw[PAD+4096:PAD+4104]!=words(0x03e00008,0):raise ValueError("Unexpected US battle pad")
    from . import fixes
    fixes.apply(d,raw,p.o)
    raw[PAD:PAD+8]=words(0x03e00008,0)
    code=payload("battle")
    raw[PAD+16:PAD+16+len(code)]=code
    raw[CONFIG:CONFIG+32]=config(p)
    if (p.o["enemy_skills"] or p.o["skill_locations"] or p.o["maximum_knowledge"] or
        p.o["summon_length"]!="Normal" or p.o["limit_length"]!="Normal"):
        from . import study
        study.apply(raw,p,Scenes(d.read("BATTLE/SCENE.BIN")))
    if p.o["steal_rate"]=="Guaranteed":
        # Use the routine's guaranteed branch only after its stock checks for
        # a steal table and an actor that has not already been looted.
        if raw[0x2a78:0x2a7c]!=words(0x00003021):raise ValueError("Steal handler mismatch")
        raw[0x2a78:0x2a7c]=words(0x34060001)
    if p.o["boss_sense"]:
        # The retail check rejects targets with at least 30,000 max HP.
        if raw[0x86fc:0x8700]!=words(0x2c427530):raise ValueError("Sense handler mismatch")
        raw[0x86fc:0x8700]=words(0x34020001)
    if p.o["showdown"]:
        from . import prayers
        struct.pack_into("<II",raw,CONFIG+32,*prayers.install(d,p.o))
    if raw[0x1158:0x1160]!=words(0x27bdffc8,0xafb00010):raise ValueError("Unexpected US battle entry")
    raw[0x1158:0x1160]=words(jump(symbol("battle","entry")),0x27bdffc8)
    hook(raw,0x1337c,0x800c61c0,symbol("battle","prepare"))
    hook(raw,0x181c8,0x800d8a88,symbol("battle","frame"))
    hook(raw,0xc080,0x800ace14,symbol("battle","damage"))
    if p.o["permadeath"]:hook(raw,0x172c,0x801b0000,symbol("results","depart"))
    chained_phases(d,raw)
    # Embed one-shot initialization in the zero-filled part of BATTLE.X.
    # The loader restores the original BSS before the first battle call.
    if struct.unpack("<II",overlay.header)!=(0x538ac,0x741d8):
        raise ValueError("Battle layout mismatch")
    raw.extend(payload("formation").ljust(0x3c00,b"\0"))
    raw.extend(loot_table(p.o))
    overlay.header=struct.pack("<II",len(raw),0x741d8-0x4000)
    overlay.write()
    results(d,p)
