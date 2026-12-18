"""Execute our linked MIPS guest routines in a bounded, synthetic 2 MiB RAM.
Integration tests separately use private discs, an emulator and a real BIOS.
"""
import struct
from types import SimpleNamespace
import pytest
from unicorn import Uc,UC_ARCH_MIPS,UC_MODE_MIPS32,UC_MODE_LITTLE_ENDIAN,UC_HOOK_CODE
from unicorn.mips_const import (UC_MIPS_REG_A0, UC_MIPS_REG_GP, UC_MIPS_REG_PC, UC_MIPS_REG_RA,
                                 UC_MIPS_REG_SP, UC_MIPS_REG_V0)
from engine.settings import typed
from psx.native import MODULES,payload,symbol
from psx.battle import result_config
from psx.party import limit_order
from psx.title import words

class Guest:
    def __init__(self,name):
        self.name=name
        self.uc=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32|UC_MODE_LITTLE_ENDIAN)
        self.uc.mem_map(0,0x200000)
        self.write(MODULES[name][0],payload(name))

    def write(self,addr,data):
        self.uc.mem_write(addr&0x1fffff,bytes(data))

    def set(self,addr,val,size=4):
        self.write(addr,val.to_bytes(size,"little"))

    def get(self,addr,size=4):
        return int.from_bytes(self.uc.mem_read(addr&0x1fffff,size),"little")

    def stub(self,addr,callback=None):
        self.write(addr,words(0x03e00008,0)) # jr ra
        if callback:
            def invoke(uc,*_):
                args=[uc.reg_read(UC_MIPS_REG_A0+i) for i in range(4)]
                uc.reg_write(UC_MIPS_REG_V0,callback(*args) or 0)
            self.uc.hook_add(UC_HOOK_CODE,invoke,begin=addr,end=addr)

    def call(self,routine,*args,limit=250000):
        uc=self.uc
        addr=symbol(self.name,routine) if isinstance(routine,str) else routine
        end=0x80010100
        uc.reg_write(UC_MIPS_REG_RA,end)
        uc.reg_write(UC_MIPS_REG_GP,0x80062d44)
        uc.reg_write(UC_MIPS_REG_SP,0x801fffe0)
        for i,v in enumerate(args):
            uc.reg_write(UC_MIPS_REG_A0+i,v&0xffffffff)
        uc.emu_start(addr,end,count=limit)
        assert uc.reg_read(UC_MIPS_REG_PC)==end
        assert uc.reg_read(UC_MIPS_REG_GP)==0x80062d44
        return uc.reg_read(UC_MIPS_REG_V0)

def settings(**options):
    return SimpleNamespace(o=typed(options),digest="12"*32)

PARTY=0x9cbdc
SAVES=0x9c738
ACTORS=0xf83e0
EXP=0x9d7d8
GIL=0x9d7e0
EV=0x9d388

def results(**options):
    g=Guest("results")
    g.write(0x1b1f00,result_config(settings(**options)))
    g.stub(0x800254d8)
    g.write(PARTY,[8,0,5])
    g.set(EV+167,0x1ff,2)
    g.set(EXP,301)
    g.set(GIL,349)
    return g

@pytest.mark.parametrize("split,expected",[("Full",301),("Divide",150)])
@pytest.mark.parametrize("perma",[True,False])
def test_victory_pool(split,expected,perma):
    g=results(exp_split=split,tax=40,permadeath=perma)
    g.set(ACTORS,1)
    g.call("entry")
    assert g.get(EXP)==expected
    assert g.get(GIL)==209
    assert g.get(EV+232,2)==(256 if perma else 0)

@pytest.mark.parametrize("shared,amount",[(True,301),(False,150)])
def test_reserve_members_only(shared,amount):
    g=results(shared_exp=shared)
    g.set(EV+167,0x1ff^2,2) # Barret not recruited
    g.set(EV+173,32,1) # Aerith lost
    g.set(EV+232,16,2) # Red XIII fallen
    grants=[]
    g.stub(0x801b0ef8,lambda h,x,s,_:grants.append(((h-0x8009c738)//132,x,s)))
    g.call("reserves")
    assert grants==[(i,amount,0xffffffff) for i in (2,6,7)]

@pytest.mark.parametrize("current,gain,effective",[(25,5,5),(90,200,10),(100,1,0),(123,6,0)])
def test_exp_cap(current,gain,effective):
    g=results(level_cap=10)
    g.stub(0x801b1320,lambda _,level,*__:100 if level==9 else -1)
    g.stub(0x801b1204)
    g.set(0x1c002c,current)
    g.set(0x1c0034,gain)
    g.call("growth",0x801c0000)
    assert g.get(0x1c0034)==effective

def test_limit_thresholds_not_repeated():
    g=results(random_limits=True)
    first,second=limit_order("12"*32,0)[:2]
    g.set(SAVES+34,1<<first,2)
    def stock(h,*_):
        before=g.get(h+34,2)
        g.set(h+34,before|8,2)
        return 8&~before
    g.stub(0x801b17cc,stock)
    assert g.call("learns",0x8009c738,1,0)==1<<second
    assert g.call("learns",0x8009c738,1,0)==0
    assert g.get(SAVES+34,2)==(1<<first)|(1<<second)

def test_field_loader_every_lookup():
    from psx.native import FIELD_TABLE, FIELD_END, FIELD_BASE, compact_fields
    from unicorn.mips_const import UC_MIPS_REG_V1
    # Reconstruct just the three-instruction indexing pattern on both paths.
    dst=bytearray(FIELD_END)
    for site in (0x1394,0x1404,0x1670):
        dst[site:site+12]=words(0x00031040,0x00431021,0x000210c0)
    for site in (0x1610,0xa980):
        dst[site:site+12]=words(0x00041840,0x00641821,0x000318c0)
    for i in range(787):
        struct.pack_into("<6I",dst,FIELD_TABLE+i*24,*(i*6+j for j in range(6)))
    from engine.data import AREAS
    selected={n for a in AREAS.values() for n,_ in a.rooms}
    assert len(selected)==175
    with pytest.raises(ValueError,match="Too many active"):
        compact_fields(dst.copy(),selected|{220,221,222,223})
    compact_fields(dst,selected)
    g=Guest("field")
    g.write(FIELD_BASE,dst)
    for i in range(787):
        g.uc.reg_write(UC_MIPS_REG_V1,i)
        pos=g.call(0x800dc630)
        g.call(0x800dc650,i)
        assert pos==g.uc.reg_read(UC_MIPS_REG_V1)
        room=i if i<65 or i in selected or i in (72,74,116,768) else 72
        assert struct.unpack_from("<6I",dst,FIELD_TABLE+pos)==tuple(room*6+j for j in range(6))

@pytest.mark.parametrize("world_slots",[True,False])
def test_full_directory_preserves_all_five_loader_slots(world_slots):
    from psx.native import FIELD_BASE,FIELD_TABLE,FIELD_END,LOOKUPS,expanded_fields
    from unicorn.mips_const import UC_MIPS_REG_V1,UC_MIPS_REG_T0
    active={i for i in range(65,787) if i%7<5}
    dst=bytearray(FIELD_END)
    for site,src,out in LOOKUPS:
        dst[site:site+12]=words(src<<16|out<<11|64,out<<21|src<<16|out<<11|33,out<<16|out<<11|192)
    def triple(i):
        if world_slots and 1<=i<=64:
            a=55071+i*3
            return (a,2048,a+1,2048,a+2,2048)
        dat=(1,2047,2048,2049,65535)[i%5]
        mip=(3072,65535,65536,131072,524287)[i%5]
        models=(1843,65535,65536,131071,262143)[i%5]
        first=54000+88*i
        art=first+(dat+2047)//2048
        return (first,dat,art,mip,art+(mip+2047)//2048,models)
    for i in range(787):struct.pack_into("<6I",dst,FIELD_TABLE+i*24,*triple(i))
    expanded_fields(dst,active)
    g=Guest("field")
    g.write(FIELD_BASE,dst)
    active.update((*range(65),72,74,116,768))
    pending={}
    spare=[0xa000+i for i in range(6)]
    for i,x in enumerate(spare):g.uc.reg_write(UC_MIPS_REG_T0+i,x)
    for i in range(787):
        room=i if i in active else 72
        for stage,(site,src,out) in enumerate(LOOKUPS):
            old=UC_MIPS_REG_V1 if src==3 else UC_MIPS_REG_A0
            result=UC_MIPS_REG_V0 if out==2 else UC_MIPS_REG_V1
            g.uc.reg_write(old,i)
            g.uc.reg_write(UC_MIPS_REG_SP,0x801fffe0)
            g.uc.reg_write(UC_MIPS_REG_GP,0x80062d44)
            g.uc.emu_start(FIELD_BASE+site,FIELD_BASE+site+12,count=128)
            assert g.uc.reg_read(UC_MIPS_REG_PC)==FIELD_BASE+site+12
            assert g.uc.reg_read(old)==i and g.uc.reg_read(result)==stage*24
            assert g.uc.reg_read(UC_MIPS_REG_SP)==0x801fffe0 and g.uc.reg_read(UC_MIPS_REG_GP)==0x80062d44
            assert [g.uc.reg_read(UC_MIPS_REG_T0+j) for j in range(6)]==spare
            pending[stage]=triple(room)
            for slot,expected in pending.items():
                assert struct.unpack("<6I",g.uc.mem_read(0xa0000+FIELD_TABLE+24*slot,24))==expected

def on_field(**options):
    from psx.native import CONFIG,FIELD_BASE,field_config
    g=Guest("field")
    g.stub(0x800c0be8)
    g.write(FIELD_BASE+CONFIG,field_config(settings(**options)))
    g.write(PARTY,[0,255,255])
    g.set(EV+167,1,2)
    g.write(0x9cbe0,b"\xff"*640)
    g.write(0x9ce60,b"\xff"*800)
    for i in range(9):
        g.write(SAVES+132*i+64,b"\xff"*64)
    return g

@pytest.mark.parametrize("order",[[4,0],[5,0,3],[2,3,0],[0,4],[3]])
def test_opening_keeps_the_chosen_leader_when_cloud_is_also_recruited(order):
    from engine.data import HEROES
    from psx import actions,state as st
    from psx.vm import Script,party
    script=Script([])
    plan=SimpleNamespace(o=typed({}),digest="12"*32,race_routes=False,party=[HEROES[i] for i in order])
    actions.start_party(script,plan)
    code=script.build()
    # Retail PRTYE puts the requested order in field memory but keeps
    # Cloud at the front of the battle party if he was already there.
    wanted=order+[255]*(3-len(order))
    current=sorted(wanted,key=lambda n:n!=0)
    g=on_field()
    g.write(PARTY,current)
    g.write(EV+9,wanted)
    offset=code.index(party(order))+4
    if code[offset:].startswith(st.invoke(7)):
        g.set(EV+st.COMMAND,7,1)
        g.call("entry")
    assert [g.get(PARTY+i,1) for i in range(3)]==wanted

def test_copy_progression_and_non_downgrade():
    g=on_field(progressive_materia=True)
    for i,n in enumerate([25,170,250,400]):
        g.set(0x730d0+53*20+i*2,n,2)
    g.set(0x9ce60,53)
    g.set(0x9ce64,53|(27000<<8))
    g.set(0x9ce68,44|(0x4242<<8))
    g.set(SAVES+64,53)
    g.set(SAVES+132+64,53) # unrecruited
    g.call("synchronise_orbs")
    assert g.get(0x9ce60)>>8==g.get(SAVES+64)>>8==17000
    assert g.get(0x9ce64)>>8==27000
    assert g.get(0x9ce68)>>8==0x4242
    assert g.get(SAVES+132+64)==53

@pytest.mark.parametrize("rule,expected",[("Average",19),("Highest",30),("Random",8),("Original",8)])
def test_recruitment(rule,expected):
    g=on_field(recruitment_level=rule)
    g.write(PARTY,[0,3,255])
    for i,n in [(0,8),(3,30),(2,8)]:g.set(SAVES+i*132+1,n,1)
    g.write(0x82484,bytes([50,0]*8))
    g.call("recruit",2)
    assert g.get(SAVES+2*132+1,1)==expected

def test_permadeath_replacement():
    g=on_field(permadeath=True,last_standing=True,party_size=2,showdown=True)
    g.write(PARTY,[0,8,255])
    g.set(EV+167,0x1ff,2)
    g.set(EV+232,1,2)
    g.set(SAVES+44,200,2)
    g.set(SAVES+132+44,300,2)
    g.call("roster")
    assert g.get(PARTY,3)==0xff0108
    assert g.get(EV+180,1)==2
    assert g.get(SAVES+44,2)==0
    assert g.get(EV+238,1)==1

def test_sort_settings_and_lava():
    g=on_field(auto_sort=True,lava=True,fast_battle=True,instant_text=True,remember_cursor=True)
    g.write(0x9cbe0,struct.pack("<5H",65535,4|2<<9,304|1<<9,1|32<<9,6|9<<9))
    g.write(0x9d7bc,bytes([128]*21))
    g.set(EV+236,4,1)
    g.call("entry")
    assert g.get(0x9d7bc,2)==g.get(0x9d7d0,1)==0
    assert g.get(0x9d7be,1)&16
    assert [g.get(0x9cbe0+i*2,2) for i in range(5)]==[1|32<<9,4|2<<9,6|9<<9,304|1<<9,65535]
    g.set(SAVES+44,8,2)
    g.set(SAVES+56,500,2)
    for x,hp in ((20,2),(20,2),(22,1),(60,1)):
        g.set(EV+236,1,1)
        g.set(EV+198,x,2)
        g.call("entry")
        assert g.get(SAVES+44,2)==hp

def window_stub(g,damaged=False):
    calls=[]
    def sample(rect,buf,*_):
        assert [g.get(rect+2*i,2) for i in range(4)]==[896,300,64,1]
        g.write(buf,words(0 if damaged else 0x7cb71700)+bytes(124))
    g.stub(0x80044064,sample)
    g.stub(0x80043dd8)
    for name,addr,count in (("read",0x80014578,3),("wait",0x800145bc,1),
                            ("begin",0x80015b44,1),("next",0x80015b50,0),
                            ("portrait",0x80033f40,4),("face",0x80025d14,4),
                            ("palettes",0x80025cd4,1),
                            ("inflate",0x80015bc0,1),("upload",0x80014980,1)):
        g.stub(addr,lambda *a,key=name,n=count:calls.append((key,*a[:n])))
    return calls

def test_restore_two_window_textures_after_a_bad_transfer():
    g=on_field()
    g.write(PARTY,[3,255,1])
    g.write(0x48fe8+3*8,words(312,2552))
    g.write(0x48fe8+8,words(265,2552))
    calls=window_stub(g,damaged=True)
    g.stub(0x80033e74,lambda *args:calls.append(("field",*args)))
    args=(23456,1234,0x80114fe4,0)
    g.call("background",*args)
    tim=0x801c0000
    assert calls==[("read",1,0x801b0000,0),("wait",0),("begin",0x801b0000),
        *([("next",),("inflate",tim),("upload",tim)]*2),
        ("portrait",312,2552,tim,0),("face",tim,960,312,256),
        ("portrait",265,2552,tim,0),("face",tim,960,408,256),
        ("palettes",0x800756f8),("field",*args)]

@pytest.mark.parametrize("active",[True,False])
def test_palette_matches_both_trackers_and_forwards_load(active):
    from psx.native import colors
    options=dict(palettes=active,cosmetic_seed="Chocobo")
    p=settings(**options)
    g=on_field(**options)
    observed=[]
    calls=window_stub(g)
    g.stub(0x80033e74,lambda *args:observed.append(args))
    rgb=(1,7,29)
    def pixel(order):return 0x8000|sum(rgb[c]<<(5*i) for i,c in enumerate(order))
    orders=set()
    for room in range(70,100):
        g.set(0x9a05c,room,2)
        g.write(0x128000,struct.pack("<I7H",524,0,480,256,1,0,pixel(range(3)),0x8000))
        g.set(0x128000+524,0xdecafbad)
        args=(23456,1234,0x80114fe4,0)
        g.call("background",*args)
        assert observed[-1]==args
        order=colors(p,room)
        orders.add(order)
        assert g.get(0x12800e,2)==pixel(order)
        assert g.get(0x12800c,2)==0 and g.get(0x128010,2)==0x8000
        assert g.get(0x128000+524)==0xdecafbad
    assert len(orders)==(5 if active else 1)
    assert calls==[]

@pytest.mark.parametrize("name,mode,mask,value",[("sapphire",1,32767,0),("red_army",2,8191,1)])
def test_rare_movement_roll(name,mode,mask,value):
    def match(i):
        roll=((1^i)*0x9e3779b1)&0xffffffff
        return (roll^(roll>>16))&mask==value
    xy=next(i for i in range(1,1<<20) if match(i))
    for enabled,won in ((False,False),(True,False),(True,True)):
        g=on_field(**{name:enabled},frequency=0)
        g.set(EV+173,(4<<mode) if won else 0,1)
        g.set(EV+198,xy)
        for _ in range(2):
            g.set(EV+236,1,1)
            g.call("entry")
            assert g.get(EV+226,1)==(mode if enabled and not won else 0)
            assert g.get(EV+214,2)==int(enabled)

def in_battle(**options):
    from psx.battle import config
    g=Guest("battle")
    g.write(0xd24f0,config(settings(**options)))
    g.set(0xd24f0+50,1,1)
    g.stub(0x800d8a88,lambda *_:42)
    g.write(PARTY,[0,8,255])
    for slot,ident in enumerate((0,8)):
        a=ACTORS+slot*104
        g.write(a+8,[ident,11])
        g.set(a+44,120)
        g.set(a+48,120)
    return g

@pytest.mark.parametrize("perma",[True,False])
def test_death_and_revive(perma):
    g=in_battle(permadeath=perma,price_of_life=True)
    g.set(0x9d260,150)
    assert g.call("frame")==42
    g.set(ACTORS+104,1)
    g.set(ACTORS+104+44,0)
    g.call("frame")
    assert g.get(0x9d260)==30
    g.set(ACTORS+104,0)
    g.set(ACTORS+104+44,40)
    g.call("frame")
    assert g.get(0x9d260)==30
    assert g.get(ACTORS+104+44)==(0 if perma else 40)
    assert g.get(ACTORS+104)&1==perma
    assert g.get(EV+232,2)==(256 if perma else 0)
    g.set(ACTORS+44,1)
    g.call("frame")
    assert g.get(0x9d260)==0


BATTLE_RULES=0xd24f0
def prayers(**options):
    from psx.battle import config
    g=Guest("prayers")
    g.write(BATTLE_RULES,config(settings(showdown=True,**options)))
    # First PRNG output will be zero. Force the rare path in tests only.
    g.set(BATTLE_RULES+44,(-1013904223*pow(1664525,-1,2**32))%(2**32))
    g.set(EV+167,1|8,2)
    return g

def test_prayers_eligible_once():
    g=prayers()
    members={1,2,4,7}
    g.set(EV+167,1+sum(1<<i for i in members),2)
    chosen=set()
    for _ in members:
        n=g.call("choose")
        assert n in members and n not in chosen
        chosen.add(n)
        g.call("effect",n)
    assert members==chosen and g.call("choose")==0

@pytest.mark.parametrize("legends,enabled,met,expected",[
    (True,True,1,9), (True,False,1,3), (True,True,0,3),
    (False,True,1,3), (False,True,33,0), (False,True,34,0),
    (False,True,35,10), (False,False,35,0)])
def test_promised_prayer(legends,enabled,met,expected):
    g=prayers(legends=legends,zack_prayer=enabled)
    g.set(EV+173,met,1)
    assert g.call("choose")==expected
    if expected==10:
        g.set(ACTORS+48,3000)
        g.call("effect",10)
        assert g.get(ACTORS+44)==3000
        assert g.get(ACTORS+13,1)==g.get(ACTORS+14,1)==255
        assert g.get(ACTORS)&0x800000
    if expected in (9,10):assert g.call("choose")<9

@pytest.mark.parametrize("effect,target,value,expected",[(0,4,880,880),(1,4,600,9999),
          (1,0,550,550),(1,4,-600,-600),(2,0,9999,0),(2,4,400,400)])
def test_prayer_damage(effect,target,value,expected):
    g=in_battle(showdown=True,zack_prayer=True)
    g.set(0x63014,0x800f6000)
    g.set(0xf6214,value&0xffffffff)
    g.set(BATTLE_RULES+54,effect,1)
    g.stub(0x800ace14)
    g.call("damage",target)
    assert g.get(0xf6214)==expected&0xffffffff
    assert bool(g.get(ACTORS+target*104)&8)==(expected==9999)


def test_battle_entry_restores_bss_and_replaces_stale_summon_data():
    """Run the actual entry shim twice, stopping at the retail continuation."""
    from unicorn.mips_const import UC_MIPS_REG_S0
    from psx.title import jump

    g = Guest("battle")
    g.write(0x800a1158, words(jump(symbol("battle", "entry")), 0x27bdffc8))
    src, dst, size = 0xf38ac, 0x1f4000, 0x4000
    stack = 0x801fffe0
    for pattern in (0x55, 0xaa):
        block = payload("formation").ljust(0x3c00, b"\0") + bytes([pattern])*0x400
        for address, data in ((src, block), (dst, bytes([pattern ^ 255])*size)):
            g.write(address-4, b"LEFT" + data + b"STOP")
        g.uc.reg_write(UC_MIPS_REG_SP, stack)
        g.uc.reg_write(UC_MIPS_REG_S0, 0x12345678)
        g.uc.emu_start(0x800a1158, 0x800a1160, count=30000)
        assert g.uc.reg_read(UC_MIPS_REG_PC) == 0x800a1160
        assert g.uc.reg_read(UC_MIPS_REG_SP) == stack - 56
        assert g.get(stack - 56 + 16) == 0x12345678
        assert g.uc.mem_read(src-4, size+8) == b"LEFT" + bytes(size) + b"STOP"
        assert g.uc.mem_read(dst-4, size+8) == b"LEFT" + block + b"STOP"


def in_formation(**options):
    from psx.battle import config
    g=Guest("formation")
    g.write(BATTLE_RULES,config(settings(**options)))
    g.stub(0x800a4f60)
    g.stub(0x800a7090)
    g.write(0x9d898,b"\xff"*96)
    return g

@pytest.mark.parametrize("options,commands",[
    (dict(materia_addict=True,no_items=True), [2,3]),
    (dict(no_magic=True,free_sense=True,no_items=True),[1,6,3]),
    (dict(no_items=True),[1,2,3]),
    ({},[1,2,3,4])])
def test_commands(options,commands):
    g=in_formation(**options)
    for i in range(4):g.write(0x9d898+6*i,[i+1,0,i+16,0,0,0])
    g.call("rules",0)
    ids=[g.get(0x9d898+6*i,1) for i in range(16)]
    assert [i for i in ids if i!=255]==commands
    if options.get("materia_addict"):
        assert g.get(0xf39f0,6)==g.get(0xf3a04,6)==g.get(0x9d898,6)
    if options.get("free_sense"):
        g.call("rules",0)
        assert sum(g.get(0x9d898+6*i,1)==6 for i in range(16))==1

@pytest.mark.parametrize("options,special,boss,expect",[
    (dict(no_escape=True),0,0,8),(dict(no_escape=True),1,1,0),
    (dict(free_escape=True),2,0,8),(dict(free_escape=True),0,1,8),
    (dict(free_escape=True),0,0,0)])
def test_escape(options,special,boss,expect):
    g=in_formation(**options)
    g.set(0x16376a,0x20|(8 if boss or special==1 else 0),2)
    g.set(EV+218,boss,1)
    g.set(EV+226,special,1)
    g.call("escape_rules")
    assert g.get(0x16376a,2)==0x20|expect
    if not expect:assert g.get(0xf7db6,2)==1

@pytest.mark.parametrize("mode,expected",[("Location",800),("Player",5240),
                                         ("Hybrid",3020),("Vanilla",8400)])
def test_scaled_health(mode,expected):
    g=in_formation(scaling=mode,show_hp=True)
    g.write(ACTORS+8,[0,22])
    g.set(EV+218,1,1)
    g.set(EV+219,12,1)
    g.set(EV+220,800)
    enemy=ACTORS+104*4
    g.write(enemy+8,[1,38])
    g.set(enemy+44,8400)
    g.set(enemy+48,8400)
    g.set(0xf5d04,8400,2)
    g.call("entry")
    assert g.get(enemy+44)==g.get(enemy+48)==g.get(0xf5d04,2)==expected

@pytest.mark.parametrize("level,hp,power,scaled_level,scaled_hp",[
    (12,800,30,20,2045), (15,1200,24,21,2245), (19,2000,40,23,2645),
])
def test_beginner_boss_stats_at_party_level_17(level,hp,power,scaled_level,scaled_hp):
    from engine.settings import preset
    g=in_formation(**preset("Débutant","Sprint"))
    # Active slots only. Floor the team average before combining it with
    # the original location, then apply the level adjustment once.
    for i,lv in enumerate((16,18,19)):
        g.write(ACTORS+104*i+8,[i,lv])
    g.write(EV+218,[1,level])
    g.set(EV+220,hp)
    foe=ACTORS+104*4
    g.write(foe+8,[0,level])
    g.set(foe+13,power,1)
    g.set(foe+44,hp)
    g.set(foe+48,hp)
    g.call("entry")
    assert g.get(foe+9,1)==scaled_level
    assert g.get(foe+13,1)==power*(scaled_level+8)//(level+8)>power
    assert g.get(foe+44)==g.get(foe+48)==scaled_hp



def test_lost_fire_materia_still_has_a_spell():
    g=in_formation(materia_addict=True,no_items=True,free_sense=True)
    g.write(0x9d954,b"\xff"*448)
    g.write(0x9d898,[1,0,0,0,0,0,4,0,0,0,0,0])
    g.call("rules",0)
    assert g.get(0x9d898,6)==0x230102
    assert g.get(0x9d89e,1)==6
    assert g.get(0x9d954,8)==0x3000000001b


@pytest.mark.parametrize("heal,who,flags,reduced,expect",[
    (620,4,1,True,100),(620,4,1,False,620),(620,0,1,True,620),
    (620,4,5,True,620),(62,4,1,True,62)])
def test_downscaled_self_heal(heal,who,flags,reduced,expect):
    g=in_battle()
    g.set(0x63014,0x800f6000)
    g.set(0xf6000,who)
    g.set(0xf6214,heal)
    g.set(0xf6220,flags)
    g.set(ACTORS+104*4+48,800)
    g.set(BATTLE_RULES+53,int(reduced),1)
    g.stub(0x800ace14)
    g.call("damage",4)
    assert g.get(0xf6214)==expect

def assisted():
    g=in_battle(avalanche=True)
    g.stub(0x800a5eb0,lambda *_:7)
    for i in (4,5,6):
        a=ACTORS+104*i
        g.write(a+8,[2,10])
        g.set(a+44,400)
        g.set(a+48,400)
    return g

def test_jessie_no_resurrection():
    g=assisted()
    g.set(ACTORS+44,30)
    g.set(ACTORS+104,1)
    g.set(ACTORS+104+44,0)
    g.call("assist",0)
    assert g.get(ACTORS+44)==60 and g.get(ACTORS+104+44)==0
    assert g.get(0xf7dbe,2)==0x107 and g.get(0xf7dc0,2)==32
    g.set(ACTORS+44,120)
    g.call("assist",0)
    assert g.get(ACTORS)&0x30000==0x30000

@pytest.mark.parametrize("member,remaining",[(1,[250]*3),(2,[100,400,400]),
                                             (3,[100,400,400]),(4,[400]*3)])
def test_friendly_support_and_ambush(member,remaining):
    g=assisted()
    g.call("assist",member)
    assert sorted(g.get(ACTORS+i*104+44) for i in (4,5,6))==remaining
    assert g.get(ACTORS+44)==(105 if member==4 else 120)
    for i in range(5):g.call("assist",member)
    assert min(g.get(ACTORS+j*104+44) for j in (0,1,4,5,6))>=1

@pytest.mark.parametrize("found,finale,hit",[(False,False,False),(True,False,True),(True,True,False)])
def test_reserve_requires_recruit(found,finale,hit):
    g=assisted()
    if found:g.set(EV+168,4,1)
    if finale:
        g.set(BATTLE_RULES+51,1,1)
        g.stub(0x80121200)
    g.set(BATTLE_RULES+40,91)
    g.call("frame")
    assert g.get(ACTORS+104*4+44)==(250 if hit else 400)


@pytest.mark.parametrize("percent",[0,100])
def test_live_loot(percent):
    from psx.battle import loot_table,RARE
    g=in_formation(reroll_battle=True,steals=True,drops=True,rare_steal=percent)
    g.write(0x1f7c00,loot_table())
    g.write(0xf5f44,b"\xff"*(184*3))
    slot=0xf5f44+136
    g.write(slot,struct.pack("<4B4H",140,12,255,255,20,1,65535,65535))
    g.set(slot+24,77,2)
    g.set(EV+218,1,1)
    g.call("loot")
    assert g.get(slot+4,2)==20 and not g.get(EV+230,2)
    g.set(EV+218,0,1)
    samples=set()
    for i in range(50):
        g.call("loot")
        assert g.get(EV+230,2)==i+1
        assert (g.get(slot+4,2) in RARE)==bool(percent)
        assert g.get(slot+24,2)==77 and g.get(slot+8)==0xffffffff
        samples.add(g.get(slot+6,2))
    assert len(samples)>30



@pytest.mark.parametrize("species,command,ability,learnt",[
    (False,13,72,95),(False,1,0,None),(False,13,96,None),
    (True,1,0,91),(True,13,72,91)])
def test_technique_replacement(species,command,ability,learnt):
    g=Guest("study")
    g.set(0x63014,0x800f6000)
    g.set(0xf6000,4)
    g.set(0xf6028,command)
    g.set(0xf602c,ability)
    g.set(ACTORS+4*104+36,212,2)
    if species:g.set(0xf24e0+212,76,1)
    g.write(0xf24e0+384,range(95,71,-1))
    observed=[]
    g.stub(0x800ab788,lambda *_:observed.append(g.get(0xf602c)))
    g.call("entry")
    assert observed==([] if learnt is None else [learnt])
    assert g.get(0xf6028)==command and g.get(0xf602c)==ability



def test_guest_switch_preserves_all_nine_records():
    g=on_field(sephiroth=True)
    records=[bytes([i])+bytes((i*31+k)%256 for k in range(131)) for i in range(11)]
    for i in range(9):g.write(SAVES+132*i,records[i])
    g.write(0xdc6a0,records[10])
    def change(op):
        g.set(EV+236,op,1)
        g.call("entry")
    g.set(EV+96,50,2)
    g.set(EV+256+96,34556,2)
    g.set(EV+256+128,5171,2)
    g.write(EV+288,range(64))
    change(6)
    assert g.get(EV+169,1)==1
    for members in ((0,10,7),(10,7,8),(10,6,8),(10,8,7),(2,7,8))*3:
        g.write(EV+9,members)
        change(7)
        assert g.get(PARTY,3).to_bytes(3,"little")==bytes(members)
        change(5)
        for id in members:
            index=g.get(0x491f8) if id==10 else id
            assert g.get(SAVES+132*index,132).to_bytes(132,"little")==records[id]
        if 10 in members:
            index=g.get(0x491f8)
            g.set(SAVES+132*index+44,892,2)
            records[10]=records[10][:44]+(892).to_bytes(2,"little")+records[10][46:]
        change(2)
    assert g.get(EV+96,2)==50 and g.get(EV+256+96,2)==34556 and g.get(EV+384,2)==5171
    assert g.get(0x491f8)==7 and g.get(EV+169,1)==1
    assert bytes(g.uc.mem_read(EV+288,64))==bytes(range(64))
    for i in range(9):
        assert g.get(SAVES+132*i,132).to_bytes(132,"little")==records[i]


@pytest.mark.parametrize("hero",range(9))
def test_shared_techniques(hero):
    from psx.party import borrowed_limits,limit_mask,OWNERS
    seed="12"*32
    techniques=borrowed_limits(seed,hero)
    assert len(techniques)==len(set(techniques.values()))
    assert all(OWNERS[j//7] not in (None,2,hero) for j in techniques.values())
    slots=limit_order(seed,hero)
    g=results(random_limits=True,maximum_knowledge=True)
    p=0x8009c738+132*hero
    g.set(p,hero,1)
    g.stub(0x801b17cc,lambda *_:1)
    for slot in slots:
        assert g.call("learns",p,1,0)==limit_mask(slot,hero,True)
    assert not g.call("learns",p,1,0)
    assert all(g.get(p+34,2)&(1<<s) for s in techniques)
    if hero==6:assert g.get(p+34,2)==11
    if hero==7:assert g.get(p+34,2)==731

@pytest.mark.parametrize("mode,knowledge",[(0,False),(0,True),(1,False),(2,False),(2,True)])
def test_battle_presentation(mode,knowledge):
    g=Guest("study")
    p=0x800f6000
    g.write(0xf2678,[mode,mode,knowledge])
    for cmd,n in ((3,16),(20,56),(2,20)):
        for a in range(n):
            old=bytes([1,1,a,cmd,0,60,a,0,7,0,1,2,3,4,5,6])
            g.write(p,old)
            g.call("presentation",p)
            new=bytes(g.uc.mem_read(p&0x1fffff,len(old)))
            if cmd==2 or (cmd==20 and 42<=a<=48) or not (mode or knowledge and cmd==20):
                assert new==old
            else:
                assert new[:2]==old[:2] and new[10:]==old[10:]
                assert new[8:10]==b"\xff\xff"
                if mode==2:assert new[2:8]==bytes([255,1,0,20,0,0])
                else:assert new[3]==2 and new[6]==a+(56 if cmd==3 else 128)


def card_game(**o):
    from psx.card import configuration
    g=Guest("card")
    g.write(0x1e6800,configuration(settings(**o)))
    g.write(0x1e6f38,b"SC\x11\x01")
    g.write(0x1e7138,b"\xcc\x55\x00\x00"+b"\xaa"*0x10f0)
    g.stub(0x80042dd8)
    g.stub(0x801d1950,lambda *_:0x55cc)
    g.stub(0x80042b50)
    return g

def fake_card(g,memory,full=False,removed=False):
    def open_file(path,mode,*_):
        if removed:return -1
        if mode==0x10200:
            if memory or full:return -1
            memory.extend(bytes(8192))
        return 6 if memory else -1
    def read(fd,p,n,*_):
        g.write(p,memory[:n])
        return min(len(memory),n)
    def write(fd,p,n,*_):
        memory[:n]=g.uc.mem_read(p&0x1fffff,n)
        return n
    g.stub(0x80042b20,open_file)
    g.stub(0x80042b30,read)
    g.stub(0x80042b40,write)

@pytest.mark.parametrize("ironman",[False,True])
def test_card_reboot_and_ironman_resume(ironman):
    m=bytearray()
    g=card_game(ironman=ironman)
    fake_card(g,m)
    assert g.call("entry",0x801d0050)==0
    assert len(m)==8192 and m[40:44]==b"PE01" and not m[64]
    assert m[0x200:0x204]==b"\xcc\x55\x00\x00" and not any(m[0x12f4:])
    for resume in range(2):
        boot=card_game(ironman=ironman)
        fake_card(boot,m)
        fail=bool(boot.call("resume",14))
        assert fail==bool(ironman and resume)
        assert m[64]==int(ironman)
        assert boot.get(SAVES)==(0 if fail else 0xaaaaaaaa)

@pytest.mark.parametrize("problem",["removed","full","foreign","short","bad-tag","corrupt"])
def test_card_refuses_unrelated_or_incomplete_save(problem):
    m=bytearray()
    if problem in ("short","bad-tag","foreign","corrupt"):
        g=card_game(auto_save=True)
        fake_card(g,m)
        assert g.call("entry",0x801d0050)==0
        if problem=="short":del m[120:]
        if problem=="foreign":m[0]=0
        if problem=="bad-tag":m[61]^=0x80
        if problem=="corrupt":m[512]^=1
    other=card_game(auto_save=True)
    fake_card(other,m,problem=="full",problem=="removed")
    before=bytes(m)
    assert other.call("resume",14)
    assert other.get(SAVES)==0
    if problem!="corrupt":assert other.call("entry",0x801d0050)
    assert before==m


@pytest.mark.parametrize("count,phase,cmd,expected",[(0,2,10,1),(3,2,10,4),(98,2,10,99),
                                                    (99,2,10,99),(3,1,10,3),(3,2,3,3)])
def test_cancel_refunds_once(count,phase,cmd,expected):
    g=Guest("refund")
    g.stub(0x800bb9b8)
    p=0x1671b8+6*230
    g.set(0xf38a4,phase,1)
    g.set(0xf389d,cmd,1)
    g.set(0xf562c,230,2)
    g.set(0xf314e,7,2)
    g.set(p,7 if count else 65535,2)
    g.set(p+2,count,1)
    for _ in range(2):g.call("entry",4)
    assert g.get(p+2,1)==expected and g.get(p,2)==7

@pytest.mark.skipif(__import__("os").getenv("PE_RETAIL")!="1",reason="requires US battle overlay")
def test_retail_damage_calculation():
    from psx.fixes import apply
    from psx.archive import unpack
    from psx.disc import Disc
    from unicorn.mips_const import UC_MIPS_REG_S1,UC_MIPS_REG_S2,UC_MIPS_REG_V1
    g=Guest("refund")
    with Disc(".tmp/pristine/ff7-1.bin") as d:
        b=bytearray(unpack(d.read("BATTLE/BATTLE.X")[8:]))
        class Setup:
            def patch(self,file,offset,data,expect):
                assert g.get(0xf800+offset,len(data))==int.from_bytes(expect,"little")
                g.write(0xf800+offset,data)
        g.write(0xf800,d.read("SCUS_941.63"))
        apply(Setup(),b,typed({}))
    g.write(0xa0000,b)
    p=0x80150800
    g.set(0x63014,p)
    g.set(p+0x6c,0x2000)
    g.set(p+0x208,4)
    g.set(p+0xb8,1)
    g.write(0x9cbdc,[8,255,255])
    g.set(0x491d0+4*8,8)
    g.set(SAVES+132*8+29,6,1)
    g.write(0x71e46+36*6,[46,28])
    assert g.call(0x8001fbac,0,1)==46
    assert g.call(0x8001fbac,0,3)==28
    assert g.call(0x8001fbac,0,2)==0
    g.stub(0x80014b70,lambda *_:rn)
    for rn in [0,127,255]:
        for value in [0,1,270,9999,16000,524288,2_000_000]:
            assert g.call(0x800ad8dc,value)==max(1,value*(3841+rn)//4096)
        for atk,level,power,defense in [(32,9,16,32),(250,99,16,60),(255,99,850,0),(255,99,3200,100)]:
            for offset,value in [(0x4c,atk),(4,level),(0x48,power),(0x210,defense)]:g.set(p+offset,value)
            for address,base in [(0x800ad944,atk+atk*level//32*((atk+level)//32)),(0x800adbbc,(atk+level)*6)]:
                g.call(address)
                expected=base*(512-defense)*power//8192
                assert g.get(p+0x214)==max(1,expected*(3841+rn)//4096)
    g.stub(0x800b0b94)
    for src,darkness,expected in [(0,True,114),(4,True,64),(4,False,114)]:
        g.uc.reg_write(UC_MIPS_REG_S1,0x800f83e0)
        g.set(ACTORS,int(darkness)<<26)
        g.uc.reg_write(UC_MIPS_REG_V0,14)
        g.uc.reg_write(UC_MIPS_REG_V1,100)
        g.call(0x800f2960,src)
        assert g.uc.reg_read(UC_MIPS_REG_S2)==expected

@pytest.mark.parametrize("instant",[False,True])
def test_stable_and_race_parameters(instant):
    g=on_field(breeding=instant,sephiroth=True)
    base=0x9c6e4
    def command(op):
        g.set(EV+236,op,1)
        g.call("entry")
    g.set(base+0xbbc,65532,2)
    g.write(EV+256+128,bytes(range(128)))
    command(8)
    assert g.get(EV+89,1)==2 and g.get(EV+91,1)==3
    for n in range(2,6):
        command(9)
        assert g.get(EV+89,1)==n+1 and g.get(EV+91,1)==(2<<n)-1
        if not instant:
            assert g.get(EV+92,1)!=0
            command(9)
            assert g.get(EV+89,1)==n+1
            g.set(base+0xbbc,(g.get(base+0xbbc,2)+4)%65536,2)
            command(8)
        assert g.get(EV+92,1)==0
    command(9)
    assert g.get(EV+89,1)==6
    g.write(0xdc6a0,[10]+[42]*131)
    command(6)
    for i in range(6):
        g.set(EV+87,i+1,1)
        command(10)
        b=base+0xdc4+16*i if i<4 else base+0x1084+16*(i-4)
        assert g.get(EV+256,6)==g.get(base+0xec4+i*6,6)
        assert g.get(EV+273,1)==g.get(b+15,1)==max(0,i-1)
        assert g.get(EV+268,2)==g.get(b+4,2)>=3500
        assert g.get(EV+282,2)==g.get(base+0xee8+2*i,2)
    assert bytes(g.uc.mem_read(EV+256+128,128))==bytes(range(128))


@pytest.mark.parametrize("roster,fallen,fate,leader,choice",[
    (0x109,0,False,0,3), (0x109,0,True,0,8),
    (0x109,8,False,0,8), (9,0,False,3,0),
    (9,0,True,0,None), (1,0,False,0,None),
])
def test_gondola_keeps_one_living_guest(roster,fallen,fate,leader,choice):
    from psx.models import PARTY_BCX
    g=on_field(date=True)
    g.set(PARTY,leader,1)
    g.set(EV+167,roster,2)
    g.set(EV+173,int(fate)<<5,1)
    g.set(EV+232,fallen,2)
    g.set(EV+93,42,1)
    g.set(0x8357c,0x80171000)
    g.write(0xdc744,bytes(v for i in [3,8,0,1,2,4,5,6,7] for v in (i,PARTY_BCX[i])))
    g.set(EV+236,11,1)
    g.call("entry")
    assert g.get(EV+93,1)==(choice+1 if choice is not None else 0)
    assert [i for i in range(9) if g.get(0x171005+8*PARTY_BCX[i],1)]==([] if choice is None else [choice])

def test_reapply_scaling_in_later_phases():
    g=in_formation(scaling="Location",boss_hp=20)
    g.write(ACTORS+8,[0,90])
    g.set(EV+218,1,1)
    g.set(EV+219,12,1)
    g.set(EV+220,800)
    g.set(BATTLE_RULES+50,1,1)
    g.set(BATTLE_RULES+53,0x3f,1)
    for phase,hp in ((860,26000),(864,30000),(461,1000)):
        g.set(0xf83cc,phase,2)
        for j,v in enumerate([hp,hp//2]):
            pos=ACTORS+104*(4+j)
            g.write(pos+8,[j,55])
            g.set(pos+44,v)
            g.set(pos+48,v)
        g.call("entry")
        assert g.get(BATTLE_RULES+53,1)==3
        for j,expected in enumerate((160,80)):
            pos=ACTORS+104*(4+j)
            assert g.get(pos+9,1)==12
            assert g.get(pos+44)==g.get(pos+48)==expected

@pytest.mark.parametrize("slot",[0,1,2])
@pytest.mark.parametrize("role",["no_limits","vanilla","sephiroth","materia_addict"])
def test_full_gauge_on_entry(slot,role):
    enabled=role=="vanilla"
    opts={role:True} if not enabled else {}
    g=in_formation(**opts)
    g.set(PARTY+slot,10 if role=="sephiroth" else slot,1)
    g.set(0xf5e68+slot*52,0x00ff00ff)
    g.set(0x9d866+slot*0x440,0xff00,2)
    g.set(0x163762,7,2)
    menu=0x9d898+slot*0x440
    g.write(menu,b"\xff"*96)
    g.write(menu,[20,6,255,0,0,0])
    g.write(0xf39f0+6*slot,[1,7,35,0,0,0])
    g.write(0x9d954+slot*0x440,b"\xff"*448)
    g.call("rules",slot)
    assert g.get(0xf5e68+slot*52)==(0x00ff00ff if enabled else 0)
    assert g.get(0x9d866+slot*0x440,2)==(0xff00 if enabled else 0)
    assert g.get(0x163762,2)==(7 if enabled else 7^(1<<slot))
    assert g.get(menu,1)==(20 if enabled else 2 if role=="materia_addict" else 1)

@pytest.mark.parametrize("disabled",[True,False])
def test_damage_cannot_rearm_no_limits(disabled):
    g=in_battle(no_limits=disabled)
    for i in range(3):
        g.set(0xf5e68+i*52,0x00ff00ff)
    g.call("frame")
    for i in range(3):
        assert g.get(0xf5e68+i*52)==(0 if disabled and i<2 else 0x00ff00ff)


@pytest.mark.parametrize("last,showdown,reserves,result,leader",[
    (True,False,2,8,1),(True,True,2,1,0),(False,False,2,1,0),
    (True,False,0,1,0),(True,False,0x100,8,8)])
def test_last_fighter_ko(last,showdown,reserves,result,leader):
    g=results(permadeath=True,last_standing=last,showdown=showdown,party_size=1)
    g.stub(0x801b0000)
    g.write(0x163790,[0,255,255,19])
    g.set(0x707be,1,2)
    g.set(EV+167,1|reserves,2)
    g.set(EV+232,1,2)
    for i in (1,8):g.set(SAVES+i*132+44,200,2)
    g.call("depart")
    assert g.get(0x707be,2)==result
    assert g.get(0x163790,4)==0x13ffff00|leader
    assert g.get(EV+232,2)==1
    if result==8:
        assert g.get(EV+180,1)==g.get(EV+239,1)==1
        assert g.get(PARTY,3)==0xffff00|leader

@pytest.mark.parametrize("last,leader,second",[(False,8,255),(True,8,2)])
def test_surviving_party_returns_after_a_win(last,leader,second):
    g=results(permadeath=True,last_standing=last,party_size=2)
    g.stub(0x801b0000)
    g.write(0x163790,[0,8,255,0])
    g.set(EV+167,0x105,2)
    g.set(EV+232,1,2)
    g.set(SAVES+2*132+44,200,2)
    g.call("depart")
    assert g.get(0x707be,2)==0
    assert g.get(0x163790,3)==0xff0000|second<<8|leader



@pytest.mark.parametrize("key,confirm,expected",[(0,0,3),(32,32,3),(64,32,5),(96,32,5),(128,0,3)])
def test_field_cross_chooses_cancel(key,confirm,expected):
    from unicorn.mips_const import UC_MIPS_REG_S1,UC_MIPS_REG_S3
    g=Guest("field")
    address=0x801fffd0
    g.set(address,3,2)
    g.uc.reg_write(UC_MIPS_REG_S1,address)
    g.uc.reg_write(UC_MIPS_REG_S3,5)
    g.uc.reg_write(UC_MIPS_REG_V0,key)
    assert g.call("confirm_choice")==confirm
    assert g.get(address,2)==expected

@pytest.mark.parametrize("rule",["Average","Highest","Random","Original"])
def test_repeated_recruit_is_a_permanent_bonus_only(rule):
    g=on_field(recruitment_level=rule,permadeath=True,duplicates="Recruit copies")
    g.set(EV+167,0x101,2)
    g.set(EV+232,0x100,2)
    g.set(EV+180,1,1)
    hero=SAVES+8*132
    g.write(hero,[8,17,19,244,25,17,15,9,3,8,2,3,4,5])
    g.set(hero+44,0,2)
    for expected in (8,13):
        g.write(EV+236,[3,8])
        g.call("entry")
        assert g.get(hero+8,2)==expected+(11<<8)
        assert g.get(hero+10,4)==0x05040302
        assert g.get(hero+44,2)==0
        assert g.get(hero+1,1)==17
        assert g.get(EV+167,2)==0x101
        assert g.get(EV+232,2)==0x100
        assert g.get(EV+180,1)==1
        assert g.get(PARTY,3)==0xffff00

@pytest.mark.parametrize("team",[[2,5,3],[0,8,255],[4,255,255]])
def test_final_showdown_preserves_the_expedition_party(team):
    g=on_field(showdown=True,permadeath=True)
    g.write(PARTY,team)
    g.set(EV+180,sum(h!=255 for h in team),1)
    g.set(EV+236,12,1)
    g.call("entry")
    assert g.get(EV+251,1)==1 # do not enter solo battle at zero HP
    g.set(SAVES+44,3600,2)
    g.set(EV+236,12,1)
    g.call("entry")
    assert g.get(EV+251,1)==0
    assert [g.get(EV+248+i,1) for i in range(3)]==[254 if h==255 else h for h in team]
    g.write(PARTY,[0,255,255])
    g.set(EV+180,1,1)
    g.set(SAVES+44,200,2)
    g.set(EV+236,13,1)
    g.call("entry")
    assert g.get(EV+248,4)==0
    assert g.get(SAVES+44,2)==200
    assert g.get(EV+180,1)==sum(h!=255 for h in team)
    assert [g.get(PARTY+i,1) for i in range(3)]==team

def test_select_chart_live_states_clusters_and_race():
    from psx.chart import index,INDEX,TABLE
    from psx import state as st
    from psx.atlas import ANCHORS
    from engine.data import AREAS
    from engine.plan import generate
    p=generate("Chart",dict(character_gating=True,keycards="Separate",key_shops=True,battle_square=True))
    # Coordinates for the test come from unique exit IDs. Retail integration
    # locates the actual points on the disc with the same parser as the atlas.
    coordinates=[(10+2*i,25) for i in range(74)]
    data=index(p,coordinates)
    assert len(data)<=TABLE-INDEX
    g=Guest("chart")
    start=0x801bd800
    ot=0x800c8564
    head=0x000c7314
    g.write(0x800a0000+INDEX,data)
    g.set(0x800d05dc,start)
    g.set(0x800d05e0,start)
    g.stub(0x800a0be4,lambda *args:start)
    def draw(width=216):
        g.set(head,0x09001234)
        g.set(head+8,28*65536+52)
        g.set(head+16,28*65536+52+width)
        g.set(ot,0x456700)
        g.call("entry",head,ot)
        assert g.get(ot)==head
        assert g.get(head)>>24==9
        addr=g.get(head)&0xffffff
        colors={}
        while addr!=0x456700:
            assert g.get(addr)>>24==6
            assert g.get(addr+4)==0x60000000 and g.get(addr+12)==0x50005
            xy=g.get(addr+8)
            x,y=(xy&65535)-50,(xy>>16)-26
            assert (x,y) not in colors and g.get(addr+20)==xy+0x10001
            colors[x,y]=g.get(addr+16)^0x60000000
            assert g.get(addr+24)==0x30003
            addr=g.get(addr)&0xffffff
        return colors
    def set_flag(k):
        bank,i,b=k
        addr=st.SAVE+st.offset(bank,i)
        g.set(addr,g.get(addr,1)|(1<<b),1)
    def pos(k):return coordinates[ANCHORS[k]]
    colors=draw()
    assert len(colors)==len({pos(k) for k in p.routes})
    assert colors[pos("kalm")]==0x41d431
    assert colors[pos("crater")]==0x3533e6
    assert colors[pos("tower")]==0x1ad9ff  # adjacent locations share a point
    for i,c in enumerate(p.checks):
        if c.area=="kalm":set_flag(st.done(i))
    assert draw()[pos("kalm")]==0x777777
    race=generate("Race",dict(entrances="All",race=True))
    g.write(0x800a0000+INDEX,index(race,coordinates))
    g.write(st.SAVE+0xda4+192,bytes(64))
    assert draw()[pos("kalm")]==0xe5df45
    target=next(k for k,r in race.routes.items() if r.origin=="kalm")
    assert target in AREAS
    set_flag(st.VISITED[target])
    assert draw()[pos("kalm")]==0x41d431
    assert not draw(72)
    g.set(0x800d05e0,start+0x207f0)
    assert not draw()

def echo_menu(*,charts=None,**options):
    from psx.ledger import DATA,index
    from engine.plan import generate
    p=generate("Menu tests",options)
    g=Guest("tracker")
    g.write(MODULES["tracker"][0]+DATA,index(p,charts or {}))
    g.set(EV+184,72,2)
    g.set(EV+167,7,2)
    g.write(PARTY,[0,1,2])
    g.set(0x707c0,0x80072000)
    for addr in (0x800230c4,0x8001eb2c,0x80026f44,0x8001e040,0x8001fa28,0x8002305c,0x8002120c):
        g.stub(addr)
    g.stub(0x80046794)
    g.call("submenu_init")
    def press(*keys):
        for key in keys:
            g.set(0x62f24,0x80077f64)
            g.set(0x62d7c,key,2)
            g.set(0x62d7e,key,2)
            g.call("submenu_frame",0)
    return g,press

@pytest.mark.parametrize("leave",[(2048,), (8,2048), (64,64,64)])
def test_echoes_restores_both_vram_rectangles_after_switching_maps(leave):
    """A second disc read must never replace the original field backup."""
    from psx.ledger import DATA,CAPACITY
    g,press=echo_menu(charts={"world":(101,{}),72:(102,{})},map_tracker=True,minimap=True)
    def read(addr,n):
        return bytes(g.uc.mem_read(addr&0x1fffff,n))
    start=MODULES["tracker"][0]+DATA
    ledger=read(start,CAPACITY-DATA)
    pixels=(768,0,80,112)
    clut=(768,255,256,1)
    original={pixels:bytes(range(256))*70,clut:bytes(reversed(range(256)))*2}
    vram=original.copy()
    saved=[]
    loaded=[]
    def store(rect,dest,*_):
        area=struct.unpack("<4H",read(rect,8))
        saved.append(area)
        g.write(dest,vram[area])
    def upload(rect,src,*_):
        area=struct.unpack("<4H",read(rect,8))
        vram[area]=read(src,len(original[area]))
    def fetch(lba,n,dest,_):
        assert n==9*2048
        loaded.append(lba)
        g.write(dest,bytes([lba])*n)
    g.stub(0x80043dd8)
    g.stub(0x80044064,store)
    g.stub(0x80044000,upload)
    g.stub(0x80033e34,fetch)
    g.stub(0x80034b44,lambda *_:0)
    press(32,0)
    assert loaded==[101] and saved==[pixels,clut]
    assert vram[pixels]==bytes([101])*(160*112)
    press(128,0)
    assert vram[clut]==bytes([102])*512
    press(*leave)
    g.set(0x62df8,1)
    press(0,0) # retail fade still calls submenu_frame
    # Cross backs out through the world map. Start leaves immediately.
    assert loaded==([101,102,101] if leave[0]==64 else [101,102])
    assert saved==[pixels,clut]
    assert vram==original and read(start,CAPACITY-DATA)==ledger

def test_echoes_select_finds_unfinished_rooms_without_moving_or_revealing_them():
    from engine.rooms import fields
    from engine.plan import generate
    from psx import state as st
    p=generate("Menu tests",{})
    real=353
    area="fort"
    g,press=echo_menu()
    g.set(EV+184,real,2)
    g.call("submenu_init")
    session=0x1e7000
    def cursor():
        return tuple(g.get(session+4*i) for i in (7,12,11))
    ok,select,here,back=32,256,128,64
    # A transit room in Fort Condor. Mark all checks on its next screen
    # complete, then ensure Select lands at the next pending room instead.
    local=fields(area,p.o)
    first=next(i for i,(n,_) in enumerate(local) if any(c.room==n for c in p.checks))
    for i,c in enumerate(p.checks):
        if c.room==local[first][0]:
            bank,idx,b=st.done(i)
            pos=0x9c6e4+st.offset(bank,idx)
            g.set(pos,g.get(pos,1)|(1<<b),1)
    pending=[i for i,(n,_) in enumerate(local) if i>first and any(c.room==n for c in p.checks)]
    assert len(pending)>1
    before=g.get(0x9c6e4+0xca4,256)
    press(ok,here)
    assert cursor()==(2,0,0)
    press(select)
    assert cursor()==(2,pending[0],0)
    press(back,select)
    assert cursor()==(1,pending[1],0)
    press(*([select]*(len(pending)-1)))
    assert cursor()==(1,pending[0],0)
    assert g.get(0x9c6e4+0xca4,256)==before
    g,press=echo_menu(race=True,entrances="Decoupled")
    press(ok,ok,select,ok)
    assert cursor()[0]==0
    g,press=echo_menu(map_tracker=False,minimap=True)
    press(ok,select)
    assert cursor()==(3,0,0)

def test_echoes_does_not_touch_textures_for_plain_exit():
    g,press=echo_menu()
    # StoreImage, LoadImage and ReadFile are deliberately not installed.
    press(64)

def test_echoes_menu_controls_and_party():
    g,press=echo_menu()
    ok,up,down=32,4096,16384
    press(*([down]*6),ok)
    assert g.get(EV+176,1)==1 and g.get(EV+95,1)==1
    press(down,ok)
    assert g.get(EV+234,1)==5 # local link enabled, save at next safe stop
    press(down,ok,down,ok,ok)
    assert g.get(PARTY,3)==0x020100 # preview is not a party change
    press(ok)
    assert g.get(PARTY,3)==0xff0201 and g.get(EV+180,1)==2
    assert g.get(EV+248,3)==0xfe0201 and g.get(EV+95,1)==11
    assert g.get(0x62fc0)==2
    g,press=echo_menu(legends=False,permadeath=True,party_size=2)
    g.set(EV+167,15,2)
    g.set(EV+173,32,1)
    g.set(EV+232,2,2)
    press(up,up,up,ok,down,ok,ok)
    assert g.get(PARTY,3)==0xffff02 # only Cloud and Tifa were eligible

@pytest.mark.parametrize("mode",["Original","Compact"])
def test_echoes_recognizes_only_the_active_ship_rooms(mode):
    from engine.rooms import ship_rooms
    g,_=echo_menu(dungeon_layout=mode,phs_anywhere=False,ironman=True,save_anywhere=False)
    for room in (66,72,73,74,76,335):
        g.set(EV+184,room,2)
        g.call("submenu_init")
        aboard=room in ship_rooms({"dungeon_layout":mode})
        assert bool(g.call("available",8))==aboard
        assert bool(g.call("available",9))==aboard

@pytest.mark.parametrize("mode",["Original","Compact"])
@pytest.mark.parametrize("minimap",[False,True])
def test_echoes_ship_maps_follow_the_layout_and_leave_the_party_in_place(mode,minimap):
    from engine.rooms import ship_rooms
    cabins=ship_rooms({"dungeon_layout":mode})
    g,press=echo_menu(dungeon_layout=mode,minimap=minimap,map_tracker=True)
    def cursor():
        return g.get(0x1e7000+7*4),g.get(0x1e7000+12*4)
    press(32,128)
    assert cursor()==(4,0)
    for i in range(len(cabins)):
        press(8192)
        assert cursor()==(4,(i+1)%len(cabins))
    press(4096)
    assert cursor()==(4,len(cabins)-1)
    press(128)
    assert cursor()==(4,0)
    press(64)
    assert cursor()==(0,0)
    assert g.get(EV+184,2)==72
    # Local map only must never enable a preview of another room.
    g,press=echo_menu(dungeon_layout=mode,minimap=True,map_tracker=False)
    press(32,128,8192)
    assert cursor()==(3,0)

def test_echoes_visibility_and_world_controller():
    g,press=echo_menu(phs_anywhere=False,frequency=0,character_tracker=False,boss_tracker=False,
                      minimap=True,map_tracker=False)
    assert g.call("available",0)
    assert g.call("available",8)
    assert not any(g.call("available",i) for i in (2,3,6,9))
    g.set(0xa0000,0x2057454e)
    g.call("submenu_init")
    assert not g.call("available",0) and not g.call("available",8)
    g,press=echo_menu(ironman=True,save_anywhere=True)
    assert g.call("available",9)
    g.set(0xa0000,0x2057454e)
    g.call("submenu_init")
    assert not g.call("available",9)
    press(*([16384]*6),32)
    assert g.get(0x116280)==1 and not g.get(EV+95,1)
    press(32)
    assert not g.get(0x116280)

def test_party_reentry_preserves_position_only_for_tagged_jumps():
    g=on_field()
    base=0x9abf4
    g.set(0x9c6e0,0x80000000+base)
    g.stub(0x800c40a4,lambda *_:1)
    g.write(EV+198,struct.pack("<4h",-95,-117,423,56))
    g.set(base+34,18,2)
    assert g.call("map_jump")==1
    assert g.get(base+34,2)==18 and not g.get(base+4)
    g.set(base+34,0x7fff,2)
    assert g.call("map_jump")==1
    assert g.get(base+34,2)==56 and g.get(base+4,4)==g.get(EV+198,4)

def test_highwind_approach_requires_flight_proximity_and_a_new_press():
    g=Guest("approach")
    visits=[]
    windows=[]
    updates=[]
    g.stub(0x800b85d4,lambda *_:updates.append(1))
    g.stub(0x800a3ec8,lambda x,*_:visits.append(x))
    g.stub(0x8001f1bc,lambda x,*_:windows.append(g.get(x)))
    pc=0x80112340
    table=0x800d7000
    out=0x800bf5f0+127*12
    g.set(0x8010ad40,pc)
    g.set(0x800e566c,1)
    g.set(0x800e55fc,1)
    g.set(pc+80,3,1)
    g.write(table,struct.pack("<I4H2h2H4H2h2H",2,20400,14900,36,44,58,111,7,335,
                              20800,14900,38,100,-305,224,22,432)+b"X\xffY\xff")
    def tick(button=0):
        g.set(0x800c84c8,button)
        g.call("entry")
    tick(128)                         # outside both radii
    g.set(pc+12,20794*8)
    g.set(pc+20,14933*8)
    tick(128)                         # button already held
    assert not visits and windows==[table+38]
    for addr,size,off,on in [(pc+80,1,0,3),(0x801164f8,4,1,0),(0x800e566c,4,0,1),
                              (0x800e55fc,4,0,1),(0x800832a0,2,1,0)]:
        g.set(addr,off,size)
        tick()
        tick(128)
        g.set(addr,on,size)
    assert not visits and windows==[table+38]
    tick()
    tick(128)
    tick(128)
    assert visits==[0x4001] and len(updates)==15
    assert g.get(out,12)==int.from_bytes(struct.pack("<2h2HI",-305,224,22,432,100),"little")
    g.set(pc+12,20401*8)
    tick()
    assert windows[-1]==table+36

def test_echoes_rescue_only_after_confirmation_and_autosave_rules():
    ok,back,up=32,64,4096
    g,press=echo_menu()
    g.set(EV+234,3,1)
    press(up,ok,back)
    assert g.get(EV+95,1)==0 and not g.get(0x62fc0)
    press(up,ok)
    assert g.get(EV+234,1)==5 # disabled, keep companion and pending progress
    g.set(EV+234,15,1)
    press(ok)
    assert g.get(EV+234,1)==7 # retry clears the error bit
    press(16384,ok,ok)
    assert g.get(EV+95,1)==16 and g.get(0x62fc0)==2
    assert not g.get(EV+102,2) and not g.get(EV+178,1)
    for mode in (dict(ironman=True),dict(no_saving=True)):
        game,_=echo_menu(**mode)
        assert not game.call("available",10) and game.call("available",11)

def test_autosave_never_adopts_a_manual_file():
    m=bytearray()
    game=card_game(auto_save=False)
    fake_card(game,m)
    assert game.call("entry",0x801d0050)==0 and m[65]==0
    before=bytes(m)
    game.set(0x1e6803,1,1)
    game.set(0x1e7208,0x11,1)
    assert game.call("entry",0x801d0050)!=0 and bytes(m)==before
    m.clear()
    assert game.call("entry",0x801d0050)==0 and m[65]==0xa7
    game.set(0x1e7208,0x22,1)
    assert game.call("entry",0x801d0050)==0 and m[0x2d0]==0x22
    assert game.call("manual",14)!=0

def test_field_arrow_caption_and_nearest_exit_is_not_persistent():
    g=Guest("doors")
    windows=[]
    doors=0x80120000
    pos=0x80075f12
    g.stub(0x800abfe8)
    g.stub(0x8001f1bc,lambda ptr,n,ot,frame:windows.append((g.get(ptr),n,ot,frame)))
    for i,xyz in enumerate([(-25,50,100),(5,25,100)]):
        g.write(doors+24*i,struct.pack("<18s3H",b"Door\xff",0x7fff,186,0x4550))
        g.write(doors+492+16*i,struct.pack("<4i",*xyz,1))
    def render(x,y,z):
        g.write(EV+198,struct.pack("<3h",x,y,z))
        g.call("entry",0x800e4df0,0,doors)
        return g.get(pos,1)
    assert not render(-2100,120,25)
    assert not render(10,24,400)
    assert render(10,24,54)==2 and windows[-1]==(doors+24,1,0x800fc27c,1)
    g.set(0x9ac74,128)
    assert render(-40,70,56)==1 and g.get(pos-1,1)==1
    g.set(0x9ac74,0)
    assert render(-2100,120,25)==0 and g.get(pos-1,1)==1
    for a in (0x9ac26,0x832a0):
        g.set(a,1,1)
        assert not render(-40,70,56)
        g.set(a,0,1)
    assert len(windows)==2 and not g.get(EV+102,2)
    # On a ledge both prompts can be closer than one step. Cycling cannot
    # trigger a transition, and a distant exit is never offered.
    g.set(pos-1,0,1)
    g.set(0x9ac74,8)
    assert render(10,24,54)==1 and g.get(pos-1,1)==0
    g.set(0x9ac74,0)
    assert render(10,24,54)==1
    g.set(0x9ac74,128)
    assert render(10,24,54)==1 and g.get(pos-1,1)==1
    g.set(0x9ac74,8)
    assert render(10,24,54)==2
    assert render(-195,50,100)==1
    assert render(-224,50,100)==0 and g.get(pos-2,1)==0

def test_retail_arrow_pages_follow_player_and_preserve_pending_action():
    from psx.passages import HEADER,MAGIC,Port
    g=Guest("passages")
    g.write(MODULES["doors"][0],payload("doors"))
    g.stub(0x800abfe8)
    g.stub(0x8001f1bc)
    doors=0x80120000
    at=doors+684
    for i in range(12):g.set(doors+24*i+18,0x7fff,2)
    # Three walk triangles share two floors with overlapping XY coordinates.
    a=Port(2,(25,33,80,0),"Jump",120)
    b=Port(7,(400,129,80,0),"West",120)
    c=Port(3,(25,33,600,1),"Left",120)
    data=HEADER.pack(MAGIC,3,0)+struct.pack("<4H",16,116,16,0)
    data+=bytes([0,2,0,0])+a.record()+b.record()
    data+=bytes([2,1,0,0])+c.record()
    g.write(at,data)
    def render(tri,button,x=25):
        g.set(0x9ac74,button)
        g.write(EV+198,struct.pack("<3hH",x,33,600 if tri==1 else 80,tri))
        g.call("entry",0x800e4df0,0,doors)
        assert all(g.get(doors+i*24+18,2)==0x7fff for i in range(12))
        return g.get(0x75f12,1),g.get(0x75f11,1)
    assert render(0,128)==(1,1)
    assert g.get(doors+492+28)==1
    assert render(1,0)==(3,1)
    assert g.get(doors+492+28)==0 and not g.get(doors+24+22,2)
    assert render(1,128)==(3,3)
    assert render(2,0)==(1,3)
    assert render(0,128,600)==(0,3)
    assert render(0,128,400)==(2,2)
    # Same trigger buffer with a plain room immediately after a tall one.
    g.set(at,0)
    assert render(0,128)==(1,1)

def test_rescue_while_on_foot_is_dispatched_once_when_control_returns():
    g=Guest("approach")
    visits=[]
    g.stub(0x800b85d4)
    g.stub(0x800a3ec8,lambda x,*_:visits.append(x))
    g.set(0x8010ad40,0x80112340)
    g.set(0x800e566c,1)
    g.set(EV+95,16,1)
    g.write(0xd7000,struct.pack("<I4H2h2H",0,0,0,0,100,-369,-3911,14,72))
    g.call("entry")
    assert not visits and g.get(EV+95,1)==16
    g.set(0xe55fc,1)
    g.call("entry")
    g.call("entry")
    assert visits==[0x4001] and not g.get(EV+95,1)
    assert g.get(0xbf5f0+127*12+6,2)==72

def test_autosave_sample_excludes_movement_timer_and_preview():
    g=on_field(auto_save=True)
    g.set(EV+234,3,1)
    def sample():
        g.set(EV+236,14,1)
        g.call("entry")
        return g.get(EV+234,1)
    assert sample()==3 and g.get(EV+252)!=0
    signature=g.get(EV+252)
    for j in (90,93,95,184,188,198,201,204,214,227,235,244,248):
        g.set(EV+j,111,1)
    g.set(0x9d264,54321)
    assert sample()==3 and g.get(EV+252)==signature
    g.set(EV+234,15,1)
    assert sample()==15 # never clear a previous write error or pending update

@pytest.mark.parametrize("address",[
    SAVES+28, SAVES+44, SAVES+60, SAVES+64, SAVES+132*8+127,
    PARTY, 0x9cbe0, 0x9ce60, 0x9d260, EV+96, EV+156, EV+169, EV+172, EV+176, EV+181,
])
def test_autosave_detects_progress_without_location_pickup(address):
    g=on_field(auto_save=True)
    def sample():
        g.set(EV+236,14,1)
        g.call("entry")
        return g.get(EV+234,1)
    g.set(EV+234,2,1)
    assert sample()==2
    g.set(address,g.get(address,1)^1,1)
    assert sample()==6
    g.set(EV+234,2,1)
    assert sample()==2
