"""Link small, freestanding MIPS-I modules. Never run on the host."""
from pathlib import Path
import struct,sys,os
from .title import words,jump

ROOT=Path(__file__).parents[1] if sys.platform=="ps3" else Path(__file__).resolve().parents[1]
if sys.platform in ("emscripten","ps3"):
    import json
    _symbols=json.loads((ROOT/"symbols.json").read_bytes())
else:
    import subprocess
    from elftools.elf.elffile import ELFFile
OUT=ROOT/"native" if sys.platform=="ps3" else ROOT/".tmp"/"native"
FIELD_BASE=0x800a0000
FIELD_TABLE=0x3a5b8
FIELD_END=FIELD_TABLE+787*24
OFFSETS=0x3c000
CONFIG=0x3c680
# The last configuration table (gondola) ends at CONFIG + 214.
CLOCK_SLOT=CONFIG+224
LINK_SLOT=0x3ed80
DOORS_SLOT=0x3bca0
MODULES={"directory":(FIELD_BASE+0x3b940,0x130),
         "passages":(FIELD_BASE+0x3ba70,DOORS_SLOT-0x3ba70),
         "doors":(FIELD_BASE+DOORS_SLOT,OFFSETS-DOORS_SLOT),
         "field":(FIELD_BASE+CLOCK_SLOT,LINK_SLOT-CLOCK_SLOT),
         "companion":(FIELD_BASE+LINK_SLOT,FIELD_END-LINK_SLOT),
         "tracker":(0x801d0000,0x8000),
         "chart":(0x800beca0,0xbf1a0-0xbeca0),
         "approach":(0x800d6c00,0xd7000-0xd6c00),
         "card":(0x801e5800,0x1000),
         "battle":(0x800d1540,0x324f0-0x31540),
         "formation":(0x801f4000,0x3c00),
         "study":(0x800f2680,0x270),
         "refund":(0x800e14b0,0xbc),
         "prayers":(0x80121200,0x2000),
         "results":(0x801b2000,0x4000),
         # Shop IDs 76 through 99 are unreachable from this edition's fields.
         "shop":(0x801d6000,0x854)}
def build(name):
    address,capacity=MODULES[name]
    OUT.mkdir(exist_ok=True,parents=True)
    src=ROOT/"native"/(name+(".S" if name=="directory" else ".c"))
    obj=OUT/(name+".o")
    elf=OUT/(name+".elf")
    linker=OUT/(name+".ld")
    linker.write_text(f"""ENTRY(entry)
SECTIONS {{
  . = {address:#x};
  .payload : ALIGN(4) {{ KEEP(*(.entry)) *(.text*) __code_end = .; *(.rodata*) *(.data*) *(.sdata*) }}
  .bss : {{ *(.bss*) *(.sbss*) *(COMMON) }}
  /DISCARD/ : {{ *(.comment) *(.pdr) *(.reginfo) *(.MIPS.*) *(.mdebug*) *(.note*) *(.eh_frame*) }}
}}
""")
    zig=[sys.executable,"-m","ziglang"]
    subprocess.run(zig+["cc","-target","mipsel-freestanding-none","-mcpu=mips1","-msoft-float","-G0",
        "-fno-pic","-mno-abicalls","-ffreestanding","-fno-stack-protector","-fno-builtin","-Oz",
        "-fno-sanitize=all","-mno-check-zero-division","-Werror","-Wall","-Wextra","-c",str(src),"-o",str(obj)],check=True)
    subprocess.run(zig+["ld.lld","-m","elf32ltsmip","-T",str(linker),str(obj),"-o",str(elf)],check=True)
    with elf.open("rb") as f:
        image=ELFFile(f)
        assert image.header.e_entry==address
        section=image.get_section_by_name(".payload")
        assert section["sh_addr"]==address
        bss=image.get_section_by_name(".bss")
        if bss and bss["sh_size"]:raise ValueError("No implicit BSS available")
        code=section.data()
        end=image.get_section_by_name(".symtab").get_symbol_by_name("__code_end")[0]["st_value"]
        for i in range(0,end-address,4):
            ins=struct.unpack_from("<I",code,i)[0]
            # Retail code, including the VBlank path, relies on a permanent
            # $gp. LLVM sometimes allocates it as scratch with -mno-abicalls.
            # Fail before a guest can silently corrupt globals across a call.
            op=ins>>26
            if ((op==0 and ins>>11&31==28) or
                    (op in (*range(8,16),*range(32,40),48) and ins>>16&31==28) or
                    (op in (16,17,18) and ins>>21&31 in (0,2) and ins>>16&31==28)):
                raise ValueError(f"Clobbered game $gp in {name} at {address+i:#x}")
            # LLVM can emit MIPS II conditional traps even for mips1 division.
            if ins>>26==0 and ins&63 in (48,49,50,51,52,54):
                raise ValueError(f"Invalid R3000A trap at {address+i:#x}")
    if len(code)>capacity:raise ValueError(f"{name} exceeds {capacity} by {len(code)-capacity}")
    print(name,hex(address),len(code),"/",capacity)
    (OUT/(name+".code")).write_bytes(code)

def payload(name):
    path=OUT/(name+".code")
    if not path.exists():raise ValueError("Run make native on the build machine")
    code=path.read_bytes()
    if not code or len(code)>MODULES[name][1]:raise ValueError("Bad native module size")
    return code

def symbol(name,label):
    if sys.platform in ("emscripten","ps3"):return _symbols[name][label]
    with (OUT/(name+".elf")).open("rb") as f:
        return ELFFile(f).get_section_by_name(".symtab").get_symbol_by_name(label)[0]["st_value"]

# The directory loader has two calling conventions. Both use the delayed
# instruction of the JAL to return an offset into five separate staging rows.
LOOKUPS=((0x1394,3,2),(0x1404,3,2),(0x1670,3,2),(0x1610,4,3),(0xa980,4,3))
ROWS=FIELD_TABLE+24*len(LOOKUPS)

def expanded_fields(dst,fields):
    """Pack exact file sizes, exploiting the contiguous DAT/MIM/BSX triples.
    Keep US room IDs in scripts, card data and both trackers. The sector and
    two large lengths share six high bits in the logical-to-physical index.
    """
    requested=set(range(65))|set(fields)|{72,74,116,768}
    original=dst[FIELD_TABLE:FIELD_END]
    # The 64 US world markers each consist of three consecutive, single
    # sector files. Pack just the first LBA in the lookup, using its range
    # to distinguish these entries from field slots. Keep nonstandard
    # records on the general path so the decoder can be tested in isolation.
    flags={}
    for n in range(1,65):
        start=55071+3*n
        if struct.unpack_from("<6I",original,24*n)==(start,2048,start+1,2048,start+2,2048):
            flags[n]=0x3c0+n-1
    rooms=sorted(requested-flags.keys())
    here=MODULES["directory"][0]-FIELD_BASE
    if (rooms[0]<0 or rooms[-1]>=787 or ROWS+len(rooms)*8>here or
            ROWS!=0x3a630 or OFFSETS!=0x3c000):
        raise ValueError("Expanded field directory does not fit")
    records=bytearray()
    for i,room in enumerate(rooms):
        start,dat,art,mim,actors,bsx=struct.unpack_from("<6I",original,24*room)
        if (not start<1<<17 or not 0<dat<1<<16 or not 0<mim<1<<19 or not 0<bsx<1<<18 or
                start+(dat+2047)//2048!=art or art+(mim+2047)//2048!=actors):
            raise ValueError(f"Non-contiguous or oversized field {room}")
        records.extend(struct.pack("<4H",start&65535,dat,mim&65535,bsx&65535))
        flags[room]=i|(start>>16)<<10|(mim>>16)<<11|(bsx>>16)<<14
    dst[FIELD_TABLE:FIELD_END]=bytes(FIELD_END-FIELD_TABLE)
    dst[ROWS:ROWS+len(records)]=records
    struct.pack_into("<787H",dst,OFFSETS,*(flags.get(n,flags[72]) for n in range(787)))
    code=payload("directory")
    dst[here:here+len(code)]=code
    for stage,(pos,src,out) in enumerate(LOOKUPS):
        old=words(src<<16|out<<11|1<<6,out<<21|src<<16|out<<11|0x21,out<<16|out<<11|3<<6)
        if dst[pos:pos+12]!=old:raise ValueError(f"Unexpected field lookup at {pos:#x}")
        decoder=symbol("directory","entry" if src==3 else "from_a0")
        dst[pos:pos+12]=words(src<<16|1<<11|1<<6,jump(decoder,True),0x24000000|out<<16|stage*24)

def compact_fields(dst,fields):
    """Keep logical map numbers on disc and in saves. Map them to a packed
    array of the three retail (LBA, length) pairs. The freed RAM holds the
    field helpers without shrinking the walkmesh, graphics or script heaps.
    """
    rooms=sorted(set(range(65))|set(fields)|{72,74,116,768})
    if len(rooms)*24>DOORS_SLOT-FIELD_TABLE or not 0<=rooms[-1]<787:
        raise ValueError("Too many active fields")
    original=dst[FIELD_TABLE:FIELD_END]
    offsets=[rooms.index(72)*24]*787
    dst[FIELD_TABLE:FIELD_END]=bytes(FIELD_END-FIELD_TABLE)
    for i,room in enumerate(rooms):
        offsets[room]=i*24
        ptr=FIELD_TABLE+i*24
        dst[ptr:ptr+24]=original[room*24:room*24+24]
    struct.pack_into("<787H",dst,OFFSETS,*offsets)
    # The five reads include the two asynchronous prefetches. Replace
    # slot*24 with a halfword lookup. The R3000 load delay ends at jr ra.
    for slot,src,out,sites in ((0x3c630,3,2,(0x1394,0x1404,0x1670)),
                               (0x3c650,4,3,(0x1610,0xa980))):
        old=words(src<<16 | out<<11 | 1<<6,
                  out<<21 | src<<16 | out<<11 | 0x21,
                  out<<16 | out<<11 | 3<<6)
        routine=words(0x3c01800e,src<<16 | out<<11 | 1<<6,
                      out<<21 | 1<<16 | out<<11 | 0x21,
                      0x9400c000 | out<<21 | out<<16,0x03e00008,0)
        dst[slot:slot+len(routine)]=routine
        for pos in sites:
            if dst[pos:pos+12]!=old:raise ValueError(f"Unexpected field lookup at {pos:#x}")
            dst[pos:pos+12]=words(jump(FIELD_BASE+slot,True),0,0)

def palette_key(p):
    if not p.o["palettes"]:return 0
    from engine.settings import stream
    return stream(p.o["cosmetic_seed"] or p.digest,"palette").randrange(1,1<<32)

def colors(p,field):
    key=palette_key(p)
    if not key:return (0,1,2)
    typ=(((field^key)*0x9e3779b1)&0xffffffff)%5
    return ((1,2,0),(2,0,1),(1,0,2),(0,2,1),(2,1,0))[typ]

def field_config(p):
    o=p.o
    return bytes([["Average","Highest","Original","Random"].index(o["recruitment_level"]),
        o["level_cap"],o["permadeath"],o["showdown"],o["last_standing"],o["party_size"],
        *(o[k] for k in ("one_hp","no_limits","progressive_materia","auto_sort","fast_battle",
                         "instant_text","remember_cursor","lava","ironman","no_duplication",
                         "sapphire","red_army","breeding")),0])+words(palette_key(p))

def movement(dst,o):
    # Invert the Cross predicate separately in locomotion and animation.
    # The controller, menu cancel, dialogue and vehicle controls are untouched.
    def patch(pos,match,new):
        if dst[pos:pos+4]!=words(match):raise ValueError(f"Unexpected field code at {pos:#x}")
        dst[pos:pos+4]=words(new)
    if o["always_run"]:
        for pos,old in ((0x6c24,0x10400018),(0x9aa8,0x10400007)):
            patch(pos,old,old^0x04000000)
    if o["fast_field"]:
        # Both running variants use the same field model scale, x8 or x12.
        # Increase the two walk multipliers from 2/3 to 4/5 as well.
        for pos,old in ((0x6c5c,0x000210c0),(0x6c84,0x00021080),(0x6cb8,0x00021040)):
            patch(pos,old,old+64)
        patch(0x6cd4,0x00041040,0x00041080)
    patch(0x1420,jump(0x80033e74,True),jump(symbol("field","background"),True))
    # Retain the input load and the game's original confirm sound/window
    # transition. The JAL occupies the preceding load delay.
    if dst[0x355b0:0x355c0]!=words(0x8c620080,0,0x30420020,0x1040005c):
        raise ValueError("Unexpected field choice reader")
    dst[0x355b4:0x355bc]=words(jump(symbol("field","confirm_choice"),True),0)

def patch_field(layout,rooms,plan):
    dst=layout.overlay.data
    if getattr(layout,"expanded",False):expanded_fields(dst,rooms)
    else:compact_fields(dst,rooms)
    movement(dst,plan.o)
    if getattr(layout,"walking",False):
        if dst[0x2a00:0x2a04]!=words(jump(0x800abfe8,True)):raise ValueError("Unexpected field arrow renderer")
        renderer=MODULES["doors"][0]
        if getattr(layout,"expanded",False):
            renderer=MODULES["passages"][0]
            off=renderer-FIELD_BASE
            pages=payload("passages")
            dst[off:off+len(pages)]=pages
        dst[0x2a00:0x2a04]=words(jump(renderer,True))
        exits=payload("doors")
        dst[DOORS_SLOT:DOORS_SLOT+len(exits)]=exits
    config=field_config(plan)
    dst[CONFIG:CONFIG+len(config)]=config
    if plan.o["date"]:
        from engine.settings import stream
        from .models import PARTY_BCX
        order=list(enumerate(PARTY_BCX))
        stream(plan.digest,"date").shuffle(order)
        dst[CONFIG+196:CONFIG+214]=bytes(v for pair in order for v in pair)
    if plan.o["sephiroth"]:
        from .archive import Kernel
        from .party import secret_member
        dst[CONFIG+32:CONFIG+164]=secret_member(Kernel(layout.d.read("INIT/KERNEL.BIN")))
    ptr=0x40228+4*0x5f
    if struct.unpack_from("<I",dst,ptr)[0]!=0x800c0be8:raise ValueError("Unexpected field NOP handler")
    transition=0x40228+4*0x60
    if struct.unpack_from("<I",dst,transition)[0]!=0x800c40a4:raise ValueError("Unexpected field MAPJUMP")
    struct.pack_into("<I",dst,transition,symbol("field","map_jump"))
    payload_bytes=payload("field")
    struct.pack_into("<I",dst,ptr,MODULES["field"][0])
    dst[CLOCK_SLOT:CLOCK_SLOT+len(payload_bytes)]=payload_bytes
    code=payload("companion")
    dst[LINK_SLOT:LINK_SLOT+len(code)]=code

if __name__=="__main__":
    for module in sys.argv[1:] or MODULES:build(module)

