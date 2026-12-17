"""Execute our linked MIPS guest routines in a bounded, synthetic 2 MiB RAM.
Integration tests separately use private discs, an emulator and a real BIOS.
"""
import struct
from types import SimpleNamespace
import pytest
from unicorn import Uc,UC_ARCH_MIPS,UC_MODE_MIPS32,UC_MODE_LITTLE_ENDIAN,UC_HOOK_CODE
from unicorn.mips_const import (UC_MIPS_REG_A0, UC_MIPS_REG_PC, UC_MIPS_REG_RA,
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
        uc.reg_write(UC_MIPS_REG_SP,0x801fffe0)
        for i,v in enumerate(args):
            uc.reg_write(UC_MIPS_REG_A0+i,v&0xffffffff)
        uc.emu_start(addr,end,count=limit)
        assert uc.reg_read(UC_MIPS_REG_PC)==end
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
    selected=set(range(65,787,4))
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
