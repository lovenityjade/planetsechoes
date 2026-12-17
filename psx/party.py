"""Initialize the nine playable slots even when Midgar and flashbacks are removed."""
import struct
from engine.data import HEROES,KEYS,MATERIA,ALL_ITEMS
from engine.settings import allowed_materia,stream
from .ff7.ff7text import encode

START_WEAPONS=(0,32,16,62,48,87,101,114,73)
START_ARMOR=(0,0,0,0,3,4,1,6,6)
HP=(218,222,219,177,221,201,210,202,223)
MP=(19,15,16,23,17,18,19,18,15)
LIMIT_SLOTS=(0,1,3,4,6,7,9)
OWNERS=(0,1,3,2,8,4,None,5)

def borrowed_limits(seed,hero):
    """Use genuine attacks from another character, retaining specialist inputs.

    Tifa's combo, Slots, Dice and transformations have model-specific scripts.
    Slots and transformations stay in place. Add a second technique where
    the specialist's normal tier has an unused entry and a standard selector.
    """
    slots={6:(1,),7:(1,4,7)}.get(hero,LIMIT_SLOTS)
    pool=[a for a in range(56) if OWNERS[a//7] not in (hero,2,None)]
    return dict(zip(slots,stream(seed,f"knowledge/{hero}").sample(pool,len(slots))))

def limit_mask(slot,hero,knowledge):
    bonus=knowledge and (hero==6 and slot==0 or hero==7 and slot in (0,3,6))
    return (3 if bonus else 1)<<slot

def limit_order(seed,i):
    slots=[0,3,6,9] if i==7 else [0,3] if i==6 else list(LIMIT_SLOTS)
    stream(seed,f"limits/{i}").shuffle(slots)
    return slots

def rank(n):
    return max(0,min(7,(n-1)//10 if n<=60 else (n-61)//20+6))

def stage(table,hero,level):
    """Use the US result overlay's per-rank modifier for the full quadratic sum."""
    curves=table[56*hero:56*hero+9]
    def value(kind,k):
        p=0x21c+16*curves[kind]+2*rank(k)
        return table[p],struct.unpack_from("<b",table,p+1)[0]
    def xp(n):
        slope,_=value(8,n)
        return sum((slope*i*i)//10 for i in range(1,n+1))
    stats=[]
    for i in range(6):
        slope,base=value(i,level-1)
        stats.append(min(100,max(1,slope*level//100+base+1)))
    hp,mp=HP[hero],MP[hero]
    for n in range(1,level):
        hp+=value(6,n)[0]
        slope,_=value(7,n)
        mp+=slope*(n+1)//10-slope*n//10
    now=xp(level-1)
    return stats,min(hp,9999),min(mp,999),now,0 if level==99 else max(1,xp(level)-now)

def initial(kernel,plan):
    o=plan.o
    state=kernel.parts[3]
    permitted=allowed_materia(o)
    active=[HEROES.index(n) for n in plan.party]
    for i,name in enumerate(HEROES):
        p=i*132
        rec=memoryview(state)[p:p+132]
        rng=stream(plan.digest,f"party/{i}")
        if i in (6,7):
            # In the stock initial save these slots are reserved for flashbacks.
            rec[:]=bytes(132)
            rec[14]=1
            rec[15]=110
            rec[32]=255
            rec[34]=1
            rec[64:128]=b"\xff"*64
        rank_offset=struct.unpack_from("<b",kernel.parts[2],i*56+10)[0]
        level=o["starting_level"]
        if i not in active:
            if o["recruitment_level"]=="Original":level=max(1,level+rank_offset)
            if o["recruitment_level"]=="Random":level=rng.randint(1,min(99,level*2))
        level=min(o["level_cap"],level)
        stats,hp,mp,exp,remaining=stage(kernel.parts[2],i,level)
        rec[0]=i
        rec[1]=level
        if o["character_stats"]:stats=[min(255,max(1,rng.randint(max(3,v//2),max(20,v*2)))) for v in stats]
        if o["glass_cannon"]:
            for j in (0,2):stats[j]=min(255,stats[j]*2)
            for j in (1,3):stats[j]=max(1,stats[j]//3)
        if o["one_hp"]:hp=1
        rec[2:8]=bytes(stats)
        rec[16:28]=encode(name,True,False).ljust(12,b"\xff")
        rec[28:31]=bytes((START_WEAPONS[i],START_ARMOR[i],255))
        rec[33]=61 if level==99 else 0
        if o["starting_equipment"]=="Random":
            for part,stride,mask,offset in ((5,44,14,28),(6,36,18,29)):
                group=kernel.parts[part]
                choices=[j for j in range(len(group)//stride) if struct.unpack_from("<H",group,j*stride+mask)[0]&(1<<i)]
                if choices:rec[offset]=rng.choice(choices)
        if o["starting_equipment"]=="None":rec[29]=0
        if i==3 and o["chair_only"]:rec[28]=71
        if o["no_limits"]:rec[34:36]=b"\0\0"
        if o["random_limits"] and not o["no_limits"]:
            # Limit sets have slots 0/1, 3/4, 6/7, and 9. Vincent learns one per tier.
            tier=limit_order(plan.digest,i)[0]
            rec[14]=tier//3+1
            if o["maximum_knowledge"]:
                for slot,attack in borrowed_limits(plan.digest,i).items():
                    kernel.parts[2][56*i+12+slot]=128+attack
            struct.pack_into("<H",rec,34,limit_mask(tier,i,o["maximum_knowledge"]))
        struct.pack_into("<HHHH",rec,44,hp,hp,mp,mp)
        struct.pack_into("<HHI",rec,56,hp,mp,exp)
        struct.pack_into("<I",rec,128,remaining)
        for slot in range(16):
            pos=64+4*slot
            part,index,stride,start=(5,rec[28],44,28) if slot<8 else (6,rec[29],36,9)
            exists=kernel.parts[part][index*stride+start+slot%8]!=0
            if not exists or rec[pos] not in [MATERIA[n] for n in permitted]:
                rec[pos:pos+4]=b"\xff"*4
            elif o["materia_level"]=="Instant" and rec[pos]!=44:rec[pos+1:pos+4]=b"\xff"*3
        if o["materia_addict"]:
            kernel.parts[5][44*rec[28]+28]=5
            rec[64:68]=bytes([MATERIA["Fire"],0,0,0])
    state[0x4a4:0x4a7]=bytes(active).ljust(3,b"\xff")
    struct.pack_into("<I",state,0xb28,o["starting_gil"])
    # The US initial save stores 320 item pairs, then 200 individual materia.
    state[0x4a8:0x728]=b"\xff"*(320*2)
    state[0x728:0xa48]=b"\xff"*(200*4)
    choices={"Potion":3,"Ether":1,"Phoenix Down":1}
    choices.update(o["inventory"])
    if o["free_sense"]:choices["Sense"]=1
    if o["healing_items"] and "Hi-Potion" not in choices:choices["Hi-Potion"]=5
    if o["no_healing"]:
        for n in ("Potion","Hi-Potion","Phoenix Down","Ether"):choices.pop(n,None)
    i=j=0
    for name,qty in sorted(choices.items()):
        if name in ALL_ITEMS:
            struct.pack_into("<H",state,0x4a8+2*i,ALL_ITEMS[name]|qty<<9)
            i+=1
        if name in permitted:
            for _ in range(qty):
                ap=0xffffff if o["materia_level"]=="Instant" and MATERIA[name]!=44 else 0
                struct.pack_into("<I",state,0x728+4*j,MATERIA[name]|ap<<8)
                j+=1



def secret_member(kernel):
    """An independent record sized for the retail flashback slot."""
    rec=bytearray(kernel.parts[3][7*132:8*132])
    rec[0]=10
    rec[14:16]=bytes((1,0))
    rec[16:28]=encode("Sephiroth",True,False).ljust(12,b"\xff")
    rec[28:32]=bytes((127,6,255,0))
    rec[34:44]=bytes(10)
    rec[64:128]=b"\xff"*64
    return rec

