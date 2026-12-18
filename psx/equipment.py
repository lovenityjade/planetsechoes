"""Seed-specific equipment using the US kernel and its weapon bones."""
import struct
from .compress import unpack,compress
from .ff7.ff7text import encode

# The PS1 kernel has 128 packed weapon rows. Leave the base weapons and
# everyone's ultimate, in particular Death Penalty, in their own slots.
EXTRA={"Chair":199,"Dis Pair":244,"Excalibur":143}

# In HEROES order. Every row upgrades attack power on the nine US character
# records. Avoid starter placeholders, ultimate gimmicks and secret weapons.
WEAPON_KITS=(
    (132,164,148,193,178,217,231,248,202),
    (134,166,151,194,180,220,233,246,208),
    (142,174,158,195,188,227,240,252,213),
)

def progression(options):
    from engine.data import HEROES
    def kit(tier):
        return ("Weapon kit "+("I","II","III")[tier],tuple(n for h,n in zip(HEROES,WEAPON_KITS[tier])
                if h not in options["excluded_characters"]))
    # After the last weapon, keep a rotation of equipment for new recruits.
    return (
        ("Carbon Bangle",(260,)),("Crystal Bangle",(264,)),("Wizard Bracelet",(268,)),
        ("Aegis Armlet",(272,)),("Mystile",(284,)),kit(0),("Power Wrist",(288,)),
        ("Mystile",(284,)),kit(1),("Sprint Shoes",(304,)),("Mystile",(284,)),kit(2),
        ("Touph Ring",(296,)),("Ribbon",(306,)),("Sprint Shoes",(304,)),("Mystile",(284,)))

def reserved(o):
    if o.get("starting_equipment")!="None":return frozenset()
    from .party import START_WEAPONS
    return frozenset([256,*(128+i for i in START_WEAPONS)])

def prevent_empty_returns(d,o):
    """Skip returning a neutral starter to inventory when a real item replaces it."""
    from .title import jump,words
    ids=sorted(reserved(o))
    if not ids:return
    path="MENU/EQIPMENU.MNU"
    code=[]
    for n,i in enumerate(ids):
        code.extend([0x34010200|i,0x10810000|((len(ids)-n)*2+1)])
    # The first instruction after the last branch must not be a jump.
    code.extend([0,jump(0x80025380),0,0x03e00008,0])
    data=words(*code)
    d.patch(path,0x17000,data,expect=bytes(len(data)))
    d.patch(path,0x1ad4,words(jump(0x801e7000,True)),expect=words(jump(0x80025380,True)))

def replace_name(kernel,part,index,label):
    table=kernel.parts[part]
    start=struct.unpack_from("<H",table,index*2)[0]
    end=table.index(255,start)+1
    name=encode(label,True,False)
    if len(name)>end-start:raise ValueError(f"Label exceeds the US name entry for {label}")
    table[start:end]=name.ljust(end-start,b"\xff")

def edit(kernel,o):
    weapons=kernel.parts[5]
    for active,label in (("chair","Chair"),("excalibur","Excalibur"),("sephiroth","Dis Pair")):
        if not o[active]:continue
        i=EXTRA[label]-128
        replace_name(kernel,20,i,label)
        row=memoryview(weapons)[44*i:44*i+44]
        if label=="Chair":
            if row[9]!=9 or row[14]!=8:raise ValueError("Unexpected staff")
            row[4]=84
            row[8]=114
            row[6]=2
            row[28:36]=bytes((6,7,6,7,5,5,0,0))
        if label=="Dis Pair":
            if kernel.parts[2][0x630:0x632]!=b"\xb2\x04":raise ValueError("Unexpected flashback AI")
            kernel.parts[2][0x630:0x632]=b"\xff\xff"
            row[:]=weapons[127*44:128*44]
            row[4]=112
            row[9]=8
            struct.pack_into("<H",row,14,0x401) # Cloud and Sephiroth
    if o["materia_addict"]:
        # Only the base spell changes. Fire2 and Fire3 keep their element.
        replace_name(kernel,18,27,"Nova")

def bare_start(kernel,o):
    """Stock battle dispatch requires a real weapon model for each actor.
    Keep just that model, the contact effect and the normal hit formula.
    With no equipment all six stats, attack and defense come from the hero.
    """
    if not reserved(o):return
    from .party import START_WEAPONS
    for i in START_WEAPONS:
        row=memoryview(kernel.parts[5])[44*i:44*(i+1)]
        row[4]=row[7]=0
        row[8]=100
        row[20:28]=b"\xff"*8
        row[28:36]=bytes(8)
        replace_name(kernel,20,i,"None")
    kernel.parts[6][2:6]=bytes(4)
    kernel.parts[6][9:17]=bytes(8)
    replace_name(kernel,21,0,"None")

class Solid:
    """A PS1 battle part. Vertex references are byte offsets, in strips of four."""
    def __init__(self):
        self.v=bytearray()
        self.quads=bytearray()

    def block(self,x0,x1,y0,y1,z0,z1,rgb,bevel=0):
        base=len(self.v)
        for i in range(8):
            self.v.extend(struct.pack("<hhhH",(x1 if i&1 else x0)+((bevel if i&1 else -bevel) if i&4 else 0),
                                      y1 if i&2 else y0,z1 if i&4 else z0,0))
        for a,b,c,d,light in ((0,2,1,3,95),(4,5,6,7,160),(0,1,4,5,115),
                              (2,6,3,7,140),(0,4,2,6,92),(1,3,5,7,128)):
            self.quads.extend(struct.pack("<4H",*(base+8*i for i in (a,b,c,d))))
            for j,i in enumerate((a,b,c,d)):
                shade=light+(10 if i&4 else -12)
                self.quads.extend([min(255,max(0,n*shade//128)) for n in rgb]+[0x38 if j==0 else 0])

    def part(self):
        return (struct.pack("<4I",0,0xffe70000,12,len(self.v))+self.v+
                struct.pack("<4I",0x200000,0,0,len(self.quads)//24)+self.quads)

def chair():
    # In the staff skeleton the grip is at the origin. Hang the chair from
    # its crossbar so the legs sweep down and forward during a normal attack.
    m=Solid()
    walnut=(120,54,27)
    oak=(183,105,50)
    for x in (-124,124):
        m.block(x-14,x+14,-14,14,-530,14,walnut)
        m.block(x-14,x+14,202,230,-530,-251,walnut)
        m.block(x-9,x+9,14,202,-450,-424,oak)
    m.block(-150,150,-16,16,-26,23,oak)
    m.block(-114,114,-10,12,-161,-94,(159,76,37))
    m.block(-151,151,-25,241,-278,-245,oak)
    m.block(-142,142,-8,232,-245,-222,(172,30,43),-9)
    for x in (-124,124):m.block(x-17,x+17,-19,18,-39,-22,(237,178,70))
    return m.part()

def install_chair(disc):
    path="ENEMY6/EARITH.LZS"
    original=disc.read(path)
    data=unpack(original)
    count=struct.unpack_from("<I",data)[0]
    offsets=struct.unpack_from(f"<{count}I",data,4)
    if count!=112 or data[offsets[-17]:offsets[-17]+4]!=b"\x10\0\0\0":
        raise ValueError("Expected the original Aerith battle model")
    start,end=offsets[-7:-5]
    weapon=chair()
    if len(weapon)>end-start:raise ValueError("Weapon exceeds the staff allocation")
    data[start:end]=weapon.ljust(end-start,b"\0")
    packed=compress(data)
    if len(packed)>len(original):raise ValueError("Weapon model exceeds EARITH.LZS")
    disc.replace(path,packed)

