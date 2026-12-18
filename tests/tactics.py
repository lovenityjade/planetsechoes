"""Optional PS1 controller tactics for long private playthroughs.

Uses the actual Materia menu. Pick up what the seed offers on safe routes
and use Knights of Round, with Mime where possible, on very large fights.
The test can lose. No changes are made to the game or its save data.
"""
from engine.data import MATERIA
from loadout import candidates

KNIGHTS=MATERIA["Knights of Round"]
MASTER=MATERIA["Master Summon"]
MIME=MATERIA["Mime"]
COMMAND=MATERIA["Master Command"]
DOUBLE=MATERIA["Double Cut"]

def stock(g):
    return list(g.g.memory(0x9ce60,800)[::4])

def socket(g,position,orb,slot=0):
    h=g.party[position]
    place=0x9c738+132*h+64+4*slot
    if g.read(place)==orb:return
    index=stock(g).index(orb)
    g.press("Triangle",390)
    for _ in range(2):g.press("Down",12)
    g.press(delay=55)
    for _ in range(position):g.press("Down",12)
    g.press(delay=245)
    for _ in range(slot):g.press("Right",12)
    g.press(delay=68)
    for _ in range(index):g.press("Down",9)
    g.press(delay=78)
    g.g.shot("orb-"+str(h)+"-"+str(orb))
    g.event("socket",hero=h,orb=orb,index=index,received=g.read(place))
    assert g.read(place)==orb
    for _ in range(3):g.press("Cross",48)
    g.g.run(300)

def prepare(g):
    if g.plan.o["no_materia"] or g.plan.o["no_summons"]:return []
    team=[h for h in g.party if h<9]
    p=g.plan
    existing=[g.read(0x9c738+132*h+64) for h in team]
    if existing and existing[0] in (MASTER,KNIGHTS):
        return [code for code in existing if code in (MASTER,KNIGHTS,MIME,COMMAND)]
    needed=[]
    for options in ((KNIGHTS,MASTER),(MIME,KNIGHTS,MASTER,COMMAND),(MIME,KNIGHTS,MASTER,COMMAND)):
        if len(needed)>=len(team):break
        bag=stock(g)
        for code in needed:bag.remove(code)
        orb=next((i for i in options if i in bag),None)
        if not orb:
            safe=[(options.index(MATERIA[v]),i) for i,c,v in candidates(g) if MATERIA.get(v) in options]
            if not safe and p.o["minigames"]=="Optional":
                safe=[(options.index(MATERIA[r.name]),i) for i,c in enumerate(p.checks)
                      if c.kind=="game" and not g.finished(i) and g.available(c.area) and g.can(c.needs)
                      and MATERIA.get((r:=p.rewards[c.id]).name) in options]
            if not safe and p.o["boss_hp"]>100 and needed and len(needed)<2:
                safe=[(options.index(MATERIA[r.name]),i) for i,c in enumerate(p.checks)
                      if c.kind=="boss" and c.area!="weapons" and not g.finished(i)
                      and g.available(c.area) and g.can(c.needs)
                      and MATERIA.get((r:=p.rewards[c.id]).name) in options]
            if not safe:break
            rank,i=min(safe)
            g.collect(i)
            orb=options[rank]
        needed.append(orb)
    # Use Double Cut when the seed has no Knights of Round or Master Summon.
    if not needed:
        for i,c,v in candidates(g):
            if v=="Double Cut" and stock(g).count(DOUBLE)<len(team):g.collect(i)
    g.deck()
    for n,orb in enumerate(needed):socket(g,n,orb)
    if not needed:
        for n in range(min(len(team),stock(g).count(DOUBLE))):socket(g,n,DOUBLE)
    return needed

def summon_knights(g,casters):
    """Wait for a successful cast before issuing the next Mime."""
    def health(i):return g.read(0xf83e0+104*i+44,"I")
    def command(slot,code):
        bar=list(g.g.memory(0x9d898+slot*0x440,96)[::6])
        if code not in bar:return False
        col,row=divmod(bar.index(code),4)
        for _ in range(col):g.press("Right",13)
        for _ in range(sum(i!=255 for i in bar[4*col:4*col+row])):g.press("Down",13)
        g.press(delay=21)
        if code==3:
            for _ in range(15):g.press("Down",10)
            g.g.shot("knights")
            g.press(delay=20)
            g.press(delay=20)
        elif g.read(0xf38a0)==slot and g.read(0xf3896,"h")==0:
            g.press(delay=20)
        return True
    target=0
    previous=0
    moves=0
    for tick in range(1280):
        if not g.read(0x9d388+218):break
        hp=health(4)
        if not hp or hp>10000000 or not any(health(i) for i in range(3)):break
        if previous and hp==previous:
            # Selecting a target may still be disallowed during the
            # previous attack's animation. Only confirm the same command.
            if g.read(0xf38a0)==target and g.read(0xf3896,"h")==0:
                g.press(delay=24)
            else:g.g.run(30)
            continue
        if previous:
            moves+=1
            g.event("summon-result",hp=hp,damage=previous-hp)
            previous=0
            if moves>=7:break
            target=next((i for i,v in enumerate(casters) if v in (MIME,COMMAND) and health(i)),moves)
            if target>=len(casters):
                if MASTER in casters:target=casters.index(MASTER)
                else:break
        if g.read(0xf514d)!=2 or g.read(0xf3896,"h")!=1:
            g.g.run(18)
            continue
        who=g.read(0xf38a0)
        if who!=target:
            if not health(target):break
            g.press("Triangle",20)
            continue
        code=12 if casters[target] in (MIME,COMMAND) else 3
        g.event("cast",hp=hp,slot=who,code=code)
        if not command(target,code):break
        previous=hp
    if moves==0:g.g.shot("cast-check")

def prepare_pair(g, technique):
    """Optional high-level controller tactics for hard Marathon checkpoints.

    These require the real trios, spell lists, weapon slots and supplies. Each
    orb is obtained through exploration or must already be on the memory card.
    """
    if g.plan.o["no_materia"] or any(h>=9 for h in g.party):
        raise ValueError("Paired casts require three party members with materia")
    if technique=="ultima":
        if g.plan.o["no_magic"]:raise ValueError("Magic is disabled")
        g.deck()
        socket(g,0,MATERIA["Master Magic"])
        socket(g,0,MATERIA["W-Magic"],1)
        socket(g,1,MIME)
        socket(g,2,MIME)
        return [MATERIA["Master Magic"],MIME,MIME]
    known=prepare(g)
    if len(known)!=3 or known[0] not in (KNIGHTS,MASTER) or not all(
        orb in (MIME,COMMAND) for orb in known[1:]):
        raise ValueError("Expected Knights and two Mime users")
    g.deck()
    for slot,name in enumerate(("W-Summon","Final Attack","Phoenix","Magic Plus"),1):
        orb=MATERIA[name]
        if g.read(0x9c738+132*g.party[0]+64+slot*4)==orb:continue
        if orb not in stock(g):
            source=next((i for i,_,item in candidates(g) if item==name),None)
            if source is None:raise ValueError(f"No safe source for {name}")
            g.collect(source)
            g.deck()
        socket(g,0,orb,slot)
    return known

def paired_cast(g,technique):
    """Use the retail spell menus twice, then have the other two members Mime.

    The target cursor can be blocked by an enemy animation. Confirm until it
    leaves target mode, without skipping a later spell or spamming Attack.
    """
    magic=technique=="ultima"
    code=21 if magic else 22
    def hp(index):return g.read(0xf83e0+104*index+44,"I")
    def cursor():return g.read(0xf3896,"h")
    def actor():return g.read(0xf38a0)
    def select(slot,command):
        menu=list(g.g.memory(0x9d898+slot*0x440,96)[::6])
        if command not in menu:return False
        x,y=divmod(menu.index(command),4)
        delay=15 if not slot else 16
        for _ in range(x):g.press("Right",delay)
        for _ in range(sum(i!=255 for i in menu[4*x:4*x+y])):g.press("Down",delay)
        g.press(delay=27 if not slot else 24)
        return True
    def spell(second):
        # Master Magic puts Ultima at the lower right. Knights is the
        # last summon, regardless of how many of the earlier rows are blank.
        for _ in range(17 if magic else 15):g.press("Down",9 if second and not magic else 10)
        if magic:
            for _ in range(2):g.press("Right",10)
        g.g.shot("spell-2" if second else "spell-1")
        g.press(delay=25 if second else 21)
        for _ in range(150):
            if cursor()!=0:break
            g.press(delay=10)
    initial=hp(4)
    casts=moves=0
    for tick in range(3200):
        if (not g.read(0x9d388+218) or not 0<hp(4)<=10000000
            or not any(hp(i) for i in range(3))):break
        slot=actor()
        if g.read(0xf514d)!=2 or cursor()!=1:
            if cursor()==0 and g.read(0xf514d)==2 and tick>100:g.press(delay=30)
            else:g.g.run(20)
            continue
        if (not moves and slot!=0) or (moves and not slot and (moves<3 or casts>=(3 if magic else 2))):
            g.press("Triangle",23)
            continue
        if moves and hp(4)>=initial:
            g.g.run(20)
            continue
        g.event("paired-cast",slot=slot,command=12 if slot else code,hp=hp(4))
        if not slot:
            if not select(slot,code):break
            casts+=1
            spell(False)
            spell(True)
        else:
            if not select(slot,12):break
            for _ in range(150):
                if cursor()==1 and actor()==slot:
                    g.press(delay=17)
                    continue
                if cursor()!=0:break
                g.press(delay=12)
        moves+=1
        if moves>=23:break
