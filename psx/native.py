"""Link small, freestanding MIPS-I modules. Never run on the host."""
from pathlib import Path
import struct,sys,subprocess,os
from elftools.elf.elffile import ELFFile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/".tmp"/"native"
FIELD_BASE=0x800a0000
CLOCK_SLOT=0x3a5b8+92*24+8
LINK_SLOT=0x3a5b8+359*24+16
# Retired debug rooms BLACKBG* and WHITEBG*. Neither a real room nor a world
# transition can use these table slots in a generated adventure.
MODULES={"field":(FIELD_BASE+CLOCK_SLOT,24*24-8),
         "companion":(FIELD_BASE+LINK_SLOT,23*24-16),
         "tracker":(0x801d0000,0x9000),
         "battle":(0x800d1540,0x324f0-0x31540),
         "results":(0x801b2000,0x4000),
         # Shop IDs 76 through 99 are unreachable from this edition's fields.
         "shop":(0x801d6000,0x854)}
def build(name):
    address,capacity=MODULES[name]
    OUT.mkdir(exist_ok=True,parents=True)
    src=ROOT/"native"/(name+".c")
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
    with (OUT/(name+".elf")).open("rb") as f:
        return ELFFile(f).get_section_by_name(".symtab").get_symbol_by_name(label)[0]["st_value"]

def patch_field(layout):
    dst=layout.overlay.data
    ptr=0x40228+4*0x5f
    if struct.unpack_from("<I",dst,ptr)[0]!=0x800c0be8:raise ValueError("Unexpected field NOP handler")
    payload_bytes=payload("field")
    struct.pack_into("<I",dst,ptr,MODULES["field"][0])
    dst[CLOCK_SLOT:CLOCK_SLOT+len(payload_bytes)]=payload_bytes
    # The expedition goes straight from Fort Condor to the Junon destinations.
    # The old chapter-only procession rooms at 359..381 are never loaded.
    if set(layout.fields).intersection(range(359,382)):
        raise ValueError("Companion slot would overlap a field")
    code=payload("companion")
    dst[LINK_SLOT:LINK_SLOT+len(code)]=code

if __name__=="__main__":
    for module in sys.argv[1:] or MODULES:build(module)

