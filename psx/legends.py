"""Optional hunts constructed from the player's PS1 battle data."""
import struct
from .ff7.ff7text import encode
from .mesh import Skeleton
from . import actions,state as st
from .vm import setb,bit,item,materia,u16
from .title import words

SAPPHIRE,ARMY=1000,1004
SUPERNOVA=66
SPELL=55

def color_model(d,number,shade):
    path=next(k for k in d.files if k.endswith(f"/ENEMY{number:03}.LZS"))
    model=Skeleton(d.read(path))
    for mesh in model.parts.values():mesh.recolor(shade)
    d.replace(path,model.encode())

def ocean(r,g,b):
    light=max(r,g,b)
    if light<4:return r,g,b
    return light//3,min(255,light+light//3),min(255,light*2+10)

def scarlet(r,g,b):
    if g*3<r*2 or b*2>g or r<15:return r,g,b
    return min(255,max(r,g)*5//4),g//5,b//2

def assign_name(table,index,label):
    """Share suffixes in uncompressed kernel name tables, keeping the same size."""
    start=int.from_bytes(table[:2],"little")
    if start%2 or 0xf9 in table[start:]:raise ValueError("Expected literal strings")
    values=[bytes(table[p:table.index(255,p)+1]) for p, in struct.iter_unpack("<H",table[:start])]
    values[index]=encode(label,True,False)
    out=bytearray(start)
    for i,s in sorted(enumerate(values),key=lambda kv:-len(kv[1])):
        pos=out.find(s,start)
        if pos<0:
            pos=len(out)
            out.extend(s)
        struct.pack_into("<H",out,i*2,pos)
    if len(out)>len(table):raise ValueError("Name table exhausted")
    table[:]=out.ljust(len(table),b"\xff")

def spell(d,k,short):
    m=k.parts[8]
    pos=SUPERNOVA*20
    if m[pos+14]!=255:raise ValueError("Occupied magic slot")
    m[pos+8]=2
    m[pos+14]=SPELL
    assign_name(k.parts[23],SUPERNOVA,"Supernova")
    assign_name(k.parts[18],SPELL,"Supernova")
    # The compressed help strings use relative back-references. Only edit
    # the last non-empty entry, keeping every preceding byte in place.
    h=k.parts[15]
    pos=struct.unpack_from("<H",h,180)[0]
    first=encode("All summons",True,False)
    second=encode("Supernova",True,False)
    if pos+len(first)+len(second)>len(h)-1:raise ValueError("No free materia help")
    h[pos:]= (first+second).ljust(len(h)-pos,b"\xff")
    h[2*SUPERNOVA:2*SUPERNOVA+2]=u16(pos+len(first))
    k.parts[10][SPELL*2:SPELL*2+2]=k.parts[10][104:106]
    # The US spell sorter has 56 slots but originally visits 54. Reuse the
    # last empty destination. Script-only magic 54 is replaced in the sort
    # table by 55 and Master Magic continues to grant just the stock set.
    k.parts[2][0xf5c+54:0xf5c+56]=bytes([0x69,0x69])
    d.patch("SCUS_941.63",0x1c1fc-0xf800,words(0x29420038),expect=words(0x29420036))
    d.patch("SCUS_941.63",0x1a4cc-0xf800,words(0x2a020036),expect=words(0x2a020038))
    # The enemy's original cinematic depends on the final arena. Use the
    # player's meteor volley or a single flash with the same total power.
    attacks=k.parts[1]
    template=52 if short else 46
    a=attacks[template*28:(template+1)*28]
    a[4:6]=u16(100)
    a[15]=160 if short else 40
    attacks[SPELL*28:(SPELL+1)*28]=a

def encounter(scenes,formation):
    sapphire=formation==SAPPHIRE
    src,idx,slot,model,move,arena=(71,3,2,335,0x39e,34) if sapphire else (50,0,1,345,0x358,2)
    source=scenes.entries[src]
    b=scenes.entries[formation//4]
    if b[:6]!=b"\xff"*6:raise ValueError("Occupied battle slot")
    b[:2]=u16(model)
    b[8:28]=source[8+20*idx:28+20*idx]
    b[8:10]=u16(arena)
    b[24:28]=bytes((0xfd,255,0,0))
    b[0x58:0x88]=source[0x58+48*idx:0x88+48*idx]
    places=[(0,-3500)] if sapphire else [(-1420,-2150),(-460,-1240),(460,-2330),(1420,-1320)]
    for i,(x,z) in enumerate(places):
        struct.pack_into("<HhhhHHI",b,0x118+16*i,model,x,0,z,1,0,0xffffffff)
    e=bytearray(source[0x298+184*slot:0x350+184*slot])
    name="Sapphire Weapon" if sapphire else "Red Chocobo"
    e[:32]=encode(name,True,False).ljust(32,b"\xff")
    if sapphire:
        e[32:40]=bytes((63,198,32,4,112,76,130,56))
        hp,exp,gil,ap=75000,24000,15000,450
    else:
        e[32:40]=bytes((55,152,4,6,116,59,90,55))
        hp,exp,gil,ap=7600,4200,2300,118
    e[136:148]=b"\xff"*12
    struct.pack_into("<HH",e,156,999,ap)
    struct.pack_into("<III",e,164,hp,exp,gil)
    b[0x298:0x350]=e
    b[0x4c0:0xc80]=source[0x4c0:0xc80]
    # No stock chocobo capture, grazing, running away, scripted Weapon
    # retreats or last-blow counters. Only the two relevant targets remain.
    main=bytes.fromhex("12702002a020")+(b"" if sapphire else b"\x82")
    main+=bytes.fromhex("90602061")+u16(move)+b"\x92\x73"
    b[0xe80:0xe82]=u16(6)
    b[0xe88:0xe8a]=u16(32)
    b[0xea6:0xea6+len(main)]=main

def install(d,k,scenes,o):
    if o["sapphire"]:
        # The final Ultimate Weapon uses model 336. Model 335, the duplicate
        # used by the retired story chase, has its own disc extent.
        encounter(scenes,SAPPHIRE)
        spell(d,k,o["short_supernova"])
        color_model(d,335,ocean)
    if o["red_army"]:
        encounter(scenes,ARMY)
        color_model(d,345,scarlet)
        k.parts[5][127*44+14]|=1  # Let Cloud use the sword too.

def check(s,p):
    for mode,key,flag,form in ((1,"sapphire","Sapphire",SAPPHIRE),(2,"red_army","Red Army",ARMY)):
        if not p.o[key]:continue
        with s.when(3,226,0,mode):
            s.emit(0x33,1,0x4a,1)
            actions.fight(s,p,form,"special_exit",escape=mode==1)
            s.emit(bit(*st.OWN[flag]))
            if mode==1:
                s.emit(materia(SUPERNOVA)).message("Received {YELLOW}Supernova{WHITE}!")
            else:
                s.emit(item(255)).message("Received {YELLOW}Masamune{WHITE}!")
            s.goto("special_exit")
    s.goto("idle")
    s.label("special_exit").emit(setb(3,226,0)).goto("resume")
