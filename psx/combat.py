"""Data-side changes for US KERNEL and SCENE. Keep encounter AI and camera scripts intact."""
import hashlib, random, struct
from .archive import Scenes, Kernel
from .equipment import reserved
from engine.data import ULTIMATES

RARE=(*ULTIMATES.values(),284,296,304,318,6)
COMMON=tuple(i for i in (*range(77),*range(128,255),*range(256,320)) if i not in RARE)

def stream(seed,key):
    return random.Random(int.from_bytes(hashlib.sha256(f'{seed}::{key}'.encode()).digest(),'big'))

def scaled(data,offset,width,percent,floor=0,maximum=None):
    original=int.from_bytes(data[offset:offset+width],'little')
    cap=maximum if maximum is not None else (1<<(width*8))-1
    value=min(cap,max(floor,(original*percent+50)//100))
    data[offset:offset+width]=value.to_bytes(width,'little')

def enemy_ids(scenes,formations):
    enemies=set()
    for form in formations:
        block=scenes.entries[form//4]
        for i in range(6):
            value=struct.unpack_from('<H',block,0x118+96*(form%4)+16*i)[0]
            if value!=65535:enemies.add(value)
    return enemies

def edit_enemies(scenes,settings,seed,bosses):
    s=settings.get
    if s("short_supernova"):
        scene=scenes.entries[924//4]
        supernova=0x4c0+7*28
        if struct.unpack_from("<H",scene,0x840+7*2)[0]!=958 or scene[supernova+13]!=0x8f:
            raise ValueError("Unexpected Super Nova attack")
        # Keep the attack ID, damage formula, targeting and status probabilities.
        # Deen is already loaded by this same boss and has a short, party-wide FX.
        scene[supernova+13]=scene[0x4c0+28+13]
        offsets=0x298+0x38
        scene[offsets+7]=scene[offsets+1]
        scene[offsets+48+2*7:offsets+50+2*7]=scene[offsets+50:offsets+52]
    special=enemy_ids(scenes,bosses)
    placeholders=reserved(settings)
    common=tuple(i for i in COMMON if i not in placeholders)
    valid_items=common+RARE
    for scene,number,e in scenes.enemies():
        boss=number in special
        rng=stream(seed,f'enemy:{number}')
        scaled(e,0xa8,4,s('exp',100),maximum=999999)
        scaled(e,0xac,4,s('gil',100),maximum=999999)
        scaled(e,0x9e,2,s('ap',100) if s('materia_level')!='Never Level' else 0)
        if int.from_bytes(e[0xa4:0xa8],'little')>0:
            scaled(e,0xa4,4,s('boss_hp' if boss else 'enemy_hp',100),1,9999999)
        variance=s('stat_variance',0)
        if variance:
            for offset in range(0x21,0x28):
                scaled(e,offset,1,rng.randint(100-variance,100+variance))
        for k in range(8):
            el,rate=e[40+k],e[48+k]
            if el<9 and ((rate==2 and s('weaknesses')) or (rate in (4,5,6) and s('resistances'))):
                unused=[i for i in range(9) if i not in e[40:48]]
                if unused:e[40+k]=rng.choice(unused)
        if s('status_immunities'):
            # Change non-lethal statuses, preserving instant-death and boss scripting flags.
            mask=0x000c0bdc
            old=int.from_bytes(e[0xb0:0xb4],'little')
            e[0xb0:0xb4]=((old&~mask)|(rng.getrandbits(32)&mask)).to_bytes(4,'little')
        has_drop=False
        for k in range(4):
            rate=e[0x88+k]
            loc=0x8c+2*k
            if rate==255 or struct.unpack_from('<H',e,loc)[0]==65535:continue
            steal=rate>=128
            if steal and s("steals"):
                rare=stream(seed,f'steal:{number}:{k}')
                struct.pack_into('<H',e,loc,rare.choice(RARE if rare.randrange(100)<s("rare_steal",10) else common))
            elif not steal and (s('drops') or (boss and s('boss_rewards')=='Random')):
                struct.pack_into('<H',e,loc,rng.choice(valid_items))
            if struct.unpack_from('<H',e,loc)[0] in placeholders:
                struct.pack_into('<H',e,loc,rng.choice(common))
            if steal:
                if s('steal_rate')=='Improved':e[0x88+k]=128+min(63,2*(rate&63))
                if s('steal_rate')=='Guaranteed':e[0x88+k]=191
            else:
                has_drop=True
                # FFVII compares an inclusive 0..63 roll, so zero would still
                # drop the item once in 64 fights. Disable a zero-rate slot.
                count=min(64,((rate+1)*s('drop_rate',100)+50)//100)
                e[0x88+k]=(count-1)&255
                if boss and s('boss_rewards')=='Guaranteed':e[0x88+k]=63
        if boss and s("boss_rewards")=="Guaranteed" and not has_drop:
            slot=next((i for i in range(4) if e[0x88+i]==255),None)
            if slot is not None:
                e[0x88+slot]=63
                struct.pack_into("<H",e,0x8c+slot*2,rng.choice(common))
        morph=struct.unpack_from('<H',e,0xa0)[0]
        if (s('morphs') and morph!=65535) or morph in placeholders:
            struct.pack_into('<H',e,0xa0,rng.choice(valid_items))

def edit_equipment(kernel,settings,seed):
    s=settings.get
    if s("no_items") or s("no_healing"):
        # Set only the battle restriction, retaining menu and shop usability.
        for i in range(128 if s("no_items") else 8):
            kernel.parts[4][i*28+10]|=2
    for k,stride,growth,slots in ((5,44,6,28),(6,36,17,9)):
        part=kernel.parts[k]
        for i in range(0,len(part),stride):
            rec=memoryview(part)[i:i+stride]
            if len(rec)!=stride or rec[growth]>3:continue
            rng=stream(seed,f'equipment:{k}:{i}')
            if s('materia_growth'):rec[growth]=rng.randrange(4)
            if s('materia_level')=='Never Level':rec[growth]=0
            if s('no_materia'):rec[slots:slots+8]=bytes(8)
            elif s('materia_slots'):
                count=rng.randint(2 if not i else 0,8)
                new=[]
                while len(new)<count:
                    if len(new)%2==0 and len(new)+2<=count and rng.getrandbits(1):new.extend([2,3])
                    else:new.append(1)
                rec[slots:slots+8]=bytes(new).ljust(8,b'\0')
            if s('materia_growth') or s('materia_slots') or s('materia_level')=='Never Level':
                for pos in range(slots,slots+8):
                    if rec[pos]:rec[pos]=(rec[pos]&3)|(4 if rec[growth] else 0)
    if s('random_mp'):
        rng=stream(seed,'mp')
        for pos in range(4,min(28*72,len(kernel.parts[1])),28):
            cost=struct.unpack_from('<H',kernel.parts[1],pos)[0]
            if 0<cost<1000:struct.pack_into('<H',kernel.parts[1],pos,rng.randint(max(1,cost//4),min(999,cost*2)))
    if s("materia_addict"):
        # Fire is the fallback when all physical commands are disabled.
        # An early Materia Keeper absorbs Fire and some foes cast Reflect.
        spell=memoryview(kernel.parts[1])[27*28:28*28]
        spell[4:6]=b"\0\0"
        spell[24:26]=b"\0\0"
        spell[27]|=2
    mat=kernel.parts[8]
    if s("summons"):
        from engine.data import MATERIA,SUMMONS
        from engine.settings import allowed_materia
        orbs=[MATERIA[m] for m in SUMMONS if m in allowed_materia(settings)]
        spells=[mat[i*20+14] for i in orbs]
        stream(seed,"invocations").shuffle(spells)
        for i,spell in zip(orbs,spells):mat[i*20+14]=spell
    level=s('materia_level','Vanilla')
    for i in range(0,len(mat)-19,20):
        for pos in range(i,i+8,2):
            ap=struct.unpack_from('<H',mat,pos)[0]
            if ap==65535:continue
            if level=='Instant':value=0
            elif level=='Fast':value=max(int(ap>0),ap//4)
            elif level=='Slow':value=min(65534,ap*2)
            elif level=='Very Slow':value=min(65534,ap*5)
            else:continue
            struct.pack_into('<H',mat,pos,value)

def edit_start(kernel,settings,seed,party):
    s=settings.get
    state=kernel.parts[3]
    # KERNEL section 4 begins at save offset 0x54.
    for i in range(9):
        rec=memoryview(state)[132*i:132*(i+1)]
        rng=stream(seed,f'start:{i}')
        if i==3:rec[16:28]=bytes(b-32 for b in b'Aerith').ljust(12,b'\xff')
        if s('character_stats'):
            for pos in range(2,8):rec[pos]=rng.randint(9,35)
        if s('glass_cannon'):
            for pos in (2,4):rec[pos]=min(255,rec[pos]*2)
            for pos in (3,5):rec[pos]=max(1,rec[pos]//3)
        if s('one_hp'):
            for pos in (44,46,56):struct.pack_into('<H',rec,pos,1)
        if s('no_materia'):rec[64:128]=b'\xff'*64
        if s('materia_level')=='Instant':
            for pos in range(64,128,4):
                if rec[pos]!=255:rec[pos+1:pos+4]=b'\xff'*3
        if s('starting_equipment')=='Random':
            for group,width,mask,offset in ((5,44,14,28),(6,36,18,29)):
                equipment=kernel.parts[group]
                legal=[j for j in range(len(equipment)//width) if struct.unpack_from('<H',equipment,j*width+mask)[0] & (1<<i)]
                if legal:rec[offset]=rng.choice(legal)
        if s('no_limits'):rec[34:36]=bytes(2)
    if party is not None:
        if not 1<=len(party)<=3 or any(p not in range(9) for p in party):raise ValueError('Invalid starting party')
        state[0x4a4:0x4a7]=bytes(party).ljust(3,b'\xff')
    if s('starting_gil') is not None:struct.pack_into('<I',state,0xb28,s('starting_gil'))
    if s('inventory'):
        for k,(ident,count) in enumerate(s('inventory')):
            if not (0<=ident<320 and 1<=count<=99 and k<320):raise ValueError('Invalid starting inventory')
            struct.pack_into('<H',state,0x4a8+2*k,ident|(count<<9))

def apply(disc,settings,seed,party=None,bosses=()):
    kernel=Kernel(disc.read('INIT/KERNEL.BIN'))
    scenes=Scenes(disc.read('BATTLE/SCENE.BIN'))
    if len(kernel.parts)!=27 or len(scenes.entries)!=256:raise ValueError('Wrong game data')
    edit_enemies(scenes,settings,seed,bosses)
    edit_equipment(kernel,settings,seed)
    edit_start(kernel,settings,seed,party)
    result=scenes.build(kernel)
    disc.replace('BATTLE/SCENE.BIN',result,pad=255)
    disc.replace('INIT/KERNEL.BIN',kernel.build())

