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
