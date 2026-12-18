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
