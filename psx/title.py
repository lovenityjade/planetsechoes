"""Draw the seed seal on the two-choice title menu with FFVII's own UI calls.

Addresses apply to the US SAVEMENU overlay only. The return instruction and
spare space were identified using the New Game+ patch site notes. This
extension is mutually exclusive with a third title-menu choice.
"""
import struct
from .ff7 import ff7text

MENU='/MENU/SAVEMENU.MNU'
BASE=0x801d0000
HOOK=0x42c0
ROOM=0x16900

def words(*values):return struct.pack('<%dI'%len(values),*values)
def jump(address,link=False):
    return (0x0c000000 if link else 0x08000000)|((address>>2)&0x3ffffff)
def icon_numbers(digest):
    return [(int(digest,16)//12**i)%12 for i in range(5)]

def extended_roster(disc):
    """Use the spare tenth square of the save menu's two portrait columns."""
    def exe(pc,before,after):
        disc.patch("SCUS_941.63",pc-0xf800,words(*after),expect=words(*before))
    # The unused young Cloud portrait is immediately before PCEFI. Loading
    # an eleventh texture would overlap the field and menu glyphs at X=880.
    exe(0x49030,[disc["MENU/PCLOUD.TIM"].lba],[disc["MENU/PCEFI.TIM"].lba])
    exe(0x25ea8,[0x2a020009],[0x2a02000a])
    exe(0x25f20,[0x2402ffff,0x1202002e],[0x2e02000b,0x1040002e])
    # Redirect guest 10 to square 9 only while copying textures in VRAM.
    exe(0x25f38,[0x2a020005,0xa7b50010,0x14400004,0xa7b40012,
                 0x34020358,0x080097d6,0xa7a20010,0xa7b50010],
                [0x2a02000a,0x38420001,0x02028023,0x2a020005,
                 0x14400003,0xa7b50010,0x26a20018,0xa7a20010])
    exe(0x25f94,[0x97a20012],[0x02801021])
    # Only the portraits in the preview use this alias. The saved party ids
    # and all battle, equipment and PHS operations retain the real guest id.
    alias=words(0x3848000a,0x2d080001,0x03e00008,0x00481023)
    disc.patch(MENU,ROOM+0x340,alias,expect=bytes(len(alias)))
    disc.patch(MENU,0x2270,words(jump(BASE+ROOM+0x340,True)),expect=bytes(4))
    # The save preview uses a raw character id as the record index. Resolve
    # through the same guest table as battle and equipment menus first.
    routine=words(0x00051080,0x3c018005,0x00220821,0x8c2591d0,
                  0,0x00058140,0x02058021,0x03e00008,0x00108080)
    disc.patch(MENU,ROOM+0x300,routine,expect=bytes(len(routine)))
    disc.patch(MENU,0x22c4,words(0,jump(BASE+ROOM+0x300,True),0),
               expect=words(0x00058140,0x02058021,0x00108080))

def apply(disc,digest):
    if len(digest)!=64:raise ValueError('Expected a SHA-256 seal')
    icons=icon_numbers(digest)
    data=disc.read(MENU)
    if data[HOOK:HOOK+4]!=words(0x00002021):
        raise ValueError('Unrecognized title overlay')
    # O32 caller area + four stack arguments. Save caller RA for overlay safety.
    code=[0x27bdffd0,0xafbf002c]
    text=bytearray()
    def label(x,y,s,c):
        addr=BASE+ROOM+0x200+len(text)
        text.extend(ff7text.encode(s,True,False))
        code.extend([0x34040000+x,0x34050000+y,0x3c060000+(addr>>16),
            0x34c60000+(addr&65535),jump(0x80026f44,True),0x34070000+c])
    label(19,184,"Planet's Echoes",7)
    label(19,200,digest[:8].upper(),5)
    for i,n in enumerate(icons):
        code.extend([0x34080010,0xafa80010,0xafa80014,0x34080001,0xafa80018,0xafa0001c,
                     0x34040000+248+i*20,0x34050000+193,0x34060000+96+(n%2)*16,
                     jump(0x80028ca0,True),0x34070000+112+(n//2)*16])
    code.extend([0x8fbf002c,0x27bd0030,0x00002021,jump(BASE+HOOK+8),0x34050001])
    payload=words(*code).ljust(0x200,b'\0')+text
    disc.patch(MENU,ROOM,payload,expect=bytes(len(payload)))
    disc.patch(MENU,HOOK,words(jump(BASE+ROOM),0))
    return icons

