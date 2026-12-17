"""Individually selected changes to the NTSC-U combat routines."""
from .native import payload,symbol
from .title import words,jump

def enabled(o):
    if o["fixes"]=="Vanilla":return set()
    if o["fixes"]=="Custom":return set(o["custom_fixes"])
    # All progression tricks are field transitions, outside these handlers.
    return {"Magic Defense","W-Item","Damage","Status","Overflow"}

def apply(d,raw,o):
    chosen=enabled(o)
    def exe(pc,was,new):
        d.patch("SCUS_941.63",pc-0xf800,words(*new),expect=words(*was))
    if "Magic Defense" in chosen:
        # Case 3 (MDef) currently returns zero. Use the armor handler for
        # both 1 and 3, adding arg1 >> 1 to the physical defense address.
        exe(0x1fc0c,[0x10a2002e],[0x10a20019])
        exe(0x1fca0,[0],[0x00052842])
        exe(0x1fcb4,[0x24211e46,0x00220821,0x90260000],
                    [0x00220821,0x00250821,0x90261e46])
    if "W-Item" in chosen:
        if (raw[0x414a8:0x414b0]!=words(0x3c03800f,0x906338a4) or
            raw[0x3f4e4:0x3f4e8]!=words(jump(0x800bb9b8,True))):
            raise ValueError("Unexpected W-Item cancellation handler")
        code=payload("refund")
        raw[0x414a8:0x4156c]=words(jump(0x800e156c),0)+code.ljust(0xbc,b"\0")
        raw[0x3f4e4:0x3f4e8]=words(jump(symbol("refund","entry"),True))
    def op(pos,old,new):
        if raw[pos:pos+4*len(old)]!=words(*old) or len(old)!=len(new):
            raise ValueError(f"Unexpected damage code at {pos:#x}")
        raw[pos:pos+4*len(new)]=words(*new)
    if "Status" in chosen:
        # Darkness is already applied by weapon commands. Enemy attacks
        # bypass them. Halve the physical accuracy term only for those
        # actors, then add Dexterity/4 and call the normal evade routine.
        fn=0x52960
        code=words(0x8e280000,0x2c890004,0x15200005,0x3c090400,0x01094024,
                   0x11000002,0,0x00031842,jump(0x800b0b94),0x00629021)
        if any(raw[fn:0x5299c]):raise ValueError("Occupied Darkness pad")
        raw[fn:fn+len(code)]=code
        op(0x104dc,[0x0c02c2e5,0x00629021],[jump(0x800a0000+fn,True),0])
    if "Damage" in chosen:
        # Power x base x (512 - defense) / 8192. Retain both halves of
        # the nonnegative product before shifting. Preserve critical flags.
        op(0xd9e0,[0x00620018,0x00002012,0x04810002,0,0x24841fff],
                  [0x00620019,0x00002012,0x00001810,0x00042342,0x00031cc0])
        op(0xda04,[0x00042343],[0x00832025])
        op(0xdc04,[0x00620018,0x8ca20050,0,0x3050000c,0x3a020004,0x00001812,
                   0x04610002,0x2c500001,0x24631fff,0x0c02b624,0x00032343],
                  [0x00620019,0x8ca20050,0x00001812,0x3050000c,0x3a020004,0x00004010,
                   0x000844c0,0x2c500001,0x00031b42,0x0c02b624,0x00682025])
    if "Overflow" in chosen:
        # Variance is another multiplication after Berserk, back attack
        # and criticals. Recombine HI:LO >> 12. Keep the one-HP minimum.
        op(0xd8f4,[0x02020018,0x00001812,0x00038303,0x16000003,0x02001021,0x34100001,0x02001021],
                  [0x02020019,0x00001812,0x00002010,0x00031302,0x00042500,0x00441025,0x2c430001])
        op(0xd920,[0],[0x00431021])
