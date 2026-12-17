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
ROOM=0x16000

def words(*values):return struct.pack('<%dI'%len(values),*values)
def jump(address,link=False):
    return (0x0c000000 if link else 0x08000000)|((address>>2)&0x3ffffff)
def icon_numbers(digest):
    return [(int(digest,16)//12**i)%12 for i in range(5)]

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

