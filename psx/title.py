"""Draw the seed seal on the two-choice title menu with FFVII's own UI calls.

Addresses apply to the US SAVEMENU overlay only. The return instruction and
spare space were identified using the New Game+ patch site notes. This
extension is mutually exclusive with a third title-menu choice.
"""
import struct
from hashlib import sha256
from pathlib import Path

import sys
if sys.platform!="ps3":
    import numpy as np
    from PIL import Image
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

TIM=0x4edc
SIDE=200

def title_texture(data):
    # This TIM shares two 20 KiB card buffers, reused after the title.
    # Verify the entire original region, including the end marker and padding.
    src=data[TIM:TIM+0xa000]
    if sha256(src).hexdigest()!='2bf8326b34cf2c4467f93d9c97d2087ca0fba1e35c672e3e077c5de0545e20cd':
        raise ValueError('Unrecognized title texture or card buffers')
    if sys.platform=="ps3":
        from pe_image import title
        return title(src)
    palette=np.frombuffer(src,'<u2',256,20)
    pixels=palette[np.frombuffer(src,'u1',150*150,544).reshape(150,150)]
    sword=Image.fromarray(np.stack([((pixels>>n)&31)*255//31 for n in (0,5,10)],2).astype('uint8'))
    canvas=Image.new('RGB',(SIDE,SIDE))
    with Image.open(Path(__file__).resolve().parents[1]/'web/assets/planets-echoes.png') as png:
        logo=png.convert('RGBA').resize((200,100),Image.Resampling.LANCZOS)
        canvas.paste(logo,(0,5),logo)
    canvas.paste(sword.resize((86,86),Image.Resampling.LANCZOS),(105,104))
    indexed=canvas.quantize(colors=256,method=Image.Quantize.MEDIANCUT)
    rgb=np.array(indexed.getpalette(),dtype='<u2').reshape(-1,3)>>3
    clut=(rgb[:,0]|(rgb[:,1]<<5)|(rgb[:,2]<<10)).astype('<u2').tobytes()
    return (src[:20]+clut.ljust(512,b'\0')+
            struct.pack('<I4H',12+SIDE*SIDE,0,0,SIDE//2,SIDE)+indexed.tobytes())

def apply(disc,digest):
    if len(digest)!=64:raise ValueError('Expected a SHA-256 seal')
    icons=icon_numbers(digest)
    data=disc.read(MENU)
    if data[HOOK:HOOK+4]!=words(0x00002021):
        raise ValueError('Unrecognized title overlay')
    texture=title_texture(data)
    disc.patch(MENU,TIM,texture,expect=data[TIM:TIM+len(texture)])
    # Change only case 7. Keep the shared save window coordinates intact.
    for off,old,value in (
        (0x4244,0x24a50006,38),(0x4274,0x24a50006,38),(0x429c,0x24650012,50),
        (0x422c,0x2484ffee,-46),(0x426c,0x24840008,-20),(0x4288,0x24440008,-20),
        (0x4304,0x34030060,128),(0x4334,0x3405006f,62),(0x4344,0x34030054,0),
        (0x4354,0x34040119,302),(0x4384,0x340300ea,200),(0x43d4,0x34030096,SIDE)):
        disc.patch(MENU,off,words((old&0xffff0000)|(value&65535)),expect=words(old))
    # O32 caller area + four stack arguments. Save caller RA for overlay safety.
    code=[0x27bdffd0,0xafbf002c]
    text=bytearray()
    def label(x,y,s,c):
        addr=BASE+ROOM+0x200+len(text)
        text.extend(ff7text.encode(s,True,False))
        code.extend([0x34040000+x,0x34050000+y,0x3c060000+(addr>>16),
            0x34c60000+(addr&65535),jump(0x80026f44,True),0x34070000+c])
    label(19,193,"Seed",7)
    label(55,193,digest[:8].upper(),5)
    for i,n in enumerate(icons):
        code.extend([0x34080010,0xafa80010,0xafa80014,0x34080001,0xafa80018,0xafa0001c,
                     0x34040000+248+i*20,0x34050000+193,0x34060000+96+(n%2)*16,
                     jump(0x80028ca0,True),0x34070000+112+(n//2)*16])
    code.extend([0x8fbf002c,0x27bd0030,0x00002021,jump(BASE+HOOK+8),0x34050001])
    payload=words(*code).ljust(0x200,b'\0')+text
    disc.patch(MENU,ROOM,payload,expect=bytes(len(payload)))
    disc.patch(MENU,HOOK,words(jump(BASE+ROOM),0))
    return icons

