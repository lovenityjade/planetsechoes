"""Personalize battle cut-ins with the player's retail portraits, windows and font.
The ISO and decoded textures never enter the static site or the source tree.
"""
import struct
import sys
if sys.platform=="ps3":
    import pe_portraits
else:
    import numpy as np
from .archive import Kernel
from .compress import compress
from .layout import append_sectors
from .native import payload

# Index equals the save character ID. Zero is Cloud, who receives the prayers.
BLESSINGS=(
    (),
    ("BARRE","Barret","Promise to Marlene","Barrier + MBarrier"),
    ("TIFA","Tifa","Under the Stars","Strength + Haste"),
    ("EARITH","Aerith","Great Gospel","Restores HP and MP"),
    ("RED","Red XIII","Pride of Seto","Defense + Regen"),
    ("YUFI","Yuffie","Wind of Wutai","MP and Evasion"),
    ("KETC","Cait Sith","Lucky Stars","Luck + Regen"),
    ("BINS","Vincent","Atonement","Magic + MBarrier"),
    ("CIDO","Cid","Dream of Space","Hits the enemy"),
    ("ZTRUCK","Zack","A SOLDIER's Honor","9999 and Poison"),
    ("EARITH","Aerith and Zack","The Promised Prayer","Invincible + Max stats"),
)
WIDTH,HEIGHT=216,56
# Leave the first 6 KiB to the code, then aligned offsets followed by images.
DATA=0x1800
SIZE=0xf000

def texture(src,palette=0):
    if sys.platform=="ps3":return pe_portraits.texture(src,palette)
    tag,mode,size=struct.unpack_from("<III",src)
    if tag!=16 or mode not in (8,9):raise ValueError("Unexpected menu texture")
    count=16 if mode==8 else 256
    clut=np.frombuffer(src,dtype="<u2",count=count,offset=20+2*count*palette)
    pos=8+size
    w,h=struct.unpack_from("<HH",src,pos+8)
    data=np.frombuffer(src,dtype=np.uint8,count=2*w*h,offset=pos+12)
    if mode==8:data=np.stack((data&15,data>>4),axis=1)
    return clut[data.reshape(h,-1)]

class BattleWindow:
    def __init__(self,d):
        icons,letters,self.adv=Kernel(d.read("INIT/WINDOW.BIN")).parts
        self.sheet=texture(icons,1)
        self.font={n:texture(letters,n) for n in (12,14)}
        self.d=d

    def paint(self,image,x,y,stamp):
        if sys.platform=="ps3":return pe_portraits.paint(image,x,y,stamp)
        h,w=stamp.shape
        dst=image[y:y+h,x:x+w]
        if dst.shape!=stamp.shape:raise ValueError("Cut-in exceeds the native display")
        np.copyto(dst,stamp,where=stamp!=0)

    def caption(self,image,x,y,text,palette):
        for ch in text:
            n=ord(ch)-32
            if not 0<=n<95:raise ValueError("Unsupported glyph")
            u,v=n%21*12,n//21*12
            self.paint(image,x+(self.adv[n]>>5),y,self.font[palette][v:v+12,u:u+12])
            x+=self.adv[n]&31

    def window(self,width,height):
        box=pe_portraits.Pixels(width,height) if sys.platform=="ps3" else np.zeros((height,width),dtype="<u2")
        for y in range(height):box[y,:]=(6+10*(height-y)//height)<<10
        for x in range(0,width,8):
            for y in range(0,height,8):
                where=(int(x==width-8)-int(not x),int(y==height-8)-int(not y))
                tile={(-1,-1):(0,232),(0,-1):(0,224),(1,-1):(8,232),
                      (-1,0):(0,240),(1,0):(24,240),
                      (-1,1):(16,224),(0,1):(16,232),(1,1):(24,224)}.get(where)
                if tile:
                    u,v=tile
                    self.paint(box,x,y,self.sheet[v:v+8,u:u+8])
        return box

    def card(self,index):
        portrait,hero,name,effect=BLESSINGS[index]
        image=self.window(WIDTH,HEIGHT)
        if index in (9,10):
            if sys.platform=="ps3":from pe_portraits import zack
            else:from .face import zack
            face=zack(self.d)
            if index==10:
                ally=texture(self.d.read("MENU/EARITH.TIM"))
                duo=ally.copy()
                for y in range(48):
                    start=26-y//6
                    duo[y,start:]=face[y,start-10:38]
                face=duo
        else:face=texture(self.d.read("MENU/"+portrait+".TIM"))
        self.paint(image,5,4,face)
        self.caption(image,57,6,hero,12)
        self.caption(image,57,21,name,14)
        self.caption(image,57,36,effect,14)
        return image

def encode(d,o):
    code=payload("prayers")
    if len(code)>DATA:raise ValueError("Prayer code exceeds the slot")
    data=bytearray(code.ljust(DATA+48,b"\0"))
    windows=BattleWindow(d)
    for identity in range(1,len(BLESSINGS)):
        if identity==9 and not (o["zack_prayer"] and o["legends"]):continue
        if identity==10 and not (o["zack_prayer"] and not o["legends"]):continue
        struct.pack_into("<I",data,DATA+identity*4,len(data))
        data+=compress(windows.card(identity).tobytes())
        data+=bytes(-len(data)%4)
    if len(data)>SIZE:raise ValueError(f"Prayer bank overflow: {len(data)}")
    return data

def install(d,o):
    return append_sectors(d,encode(d,o))
