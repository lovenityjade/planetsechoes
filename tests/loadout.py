"""Choose useful noncombat checks and equip actual rewards via the US menus.

The controller can read its own emulator snapshots. It cannot edit party,
stats, equipment or save data. Test profiles use the stock cursor option.
"""
import struct,time

from engine.data import ALL_ITEMS,HEROES
from engine.logic import grant,can_collect
from gauntlet import snapshot


# Prefer reliable melee damage to weapons with special requirements.
PRIORITY=(
    (142,143,140,134,132,136),(174,166,164,168),(158,151,148,159),
    (195,200,194,193,192),(188,189,180,178),(227,220,217,228,216),
    (240,241,233,231),(252,246,248,254),(213,214,208,204,202))
ARMOR=(284,276,280,272,264,268,260)
EXTRA=(296,306,304,288,292,300,308)
def inventory(r):
    return [(a&511,a>>9) for a in struct.unpack_from("<320H",r,0x9cbe0) if a!=65535 and a>>9]

def candidates(game):
    owned=set(game.plan.party)|set(game.plan.o["inventory"])
    done=game.done
    for i,c in enumerate(game.plan.checks):
        if done>>i&1:grant(owned,game.plan.rewards[c.id].name)
    return [(i,c,game.plan.rewards[c.id].name) for i,c in enumerate(game.plan.checks)
            if not done>>i&1 and c.id not in game.plan.traps and
            c.kind in ("ground","chest","recruit","npc") and
            can_collect(game.plan.o,c,owned,game.plan.routes)]

def provision(game):
    p=game.plan
    # A witness route ignores survivability. Pick up available gear first.
    # Open safe travel routes before visiting any boss. In longer seeds
    # a bare witness can send a level-five character straight to a guardian.
    needed={k for r in p.routes.values() for k in r.needs}
    while True:
        doors=[i for i,c,v in candidates(game) if v in needed or v=="Vehicle"]
        if not doors:break
        game.collect(doors[0])
    party=[h for h in game.party if h<9]
    while len(party)<p.o["party_size"]:
        fresh=[(i,v) for i,c,v in candidates(game) if v in HEROES and HEROES.index(v) not in party]
        if not fresh:break
        weapons=[ALL_ITEMS.get(v) for _,_,v in candidates(game)]
        def utility(location):
            _,hero=location
            ranks=PRIORITY[HEROES.index(hero)]
            return min((k for k,n in enumerate(ranks) if n in weapons),default=20)
        i,v=min(fresh,key=utility)
        game.collect(i)
        party=[h for h in game.party if h<9]
    found=candidates(game)
    choices=[]
    if p.o["equipment"]=="Progressive" or p.o["progressive_items"]:
        choices=[i for i,c,v in found if v=="Progressive Gear"][:max(0,16-game.event_data[181])]
    else:
        for order in [PRIORITY[h] for h in party]+[ARMOR,EXTRA]:
            pool=sorted((order.index(ALL_ITEMS[v]),i) for i,c,v in found if ALL_ITEMS.get(v) in order)
            choices.extend(i for rank,i in pool[:len(party) if order in (ARMOR,EXTRA) else 1])
    for i in sorted(set(choices)):game.collect(i)
    game.deck()

def equip(game):
    game.deck()
    use_equipment(lambda:snapshot(game.pad,game.profile),game.key,game.pick,
                  lambda name:game.pad("@"+name),game.log,time.sleep)

def use_equipment(snap,key,pick,shot,log,delay):
    """Read the real inventory, then change gear using the normal Equip menu."""
    r=snap()
    party=[h for h in r[0x9cbdc:0x9cbdf] if h<9]
    if not party:raise ValueError("No active crew")
    def rec(slot):return 0x9c738+132*slot
    def current(h,n):
        value=r[rec(h)+28+n]
        return (128,256,288)[n]+value if value!=255 else -1
    for position,h in enumerate(party):
        key("Triangle")
        delay(1.3)
        pick(3)
        pick(position)
        delay(.8)
        shot("equip-"+str(h))
        for n,rank in enumerate([PRIORITY[h],ARMOR,EXTRA]):
            if n:key("Down")
            if n==0:
                starts=(128,160,144,190,176,215,229,242,201)
                valid=range(starts[h],(144,176,160,201,190,229,242,255,215)[h])
            else:valid=range(256,288) if n==1 else range(288,320)
            options=[a for a,_qty in inventory(r) if a in valid]
            desired=next((i for i in rank if i in options or current(h,n)==i),None)
            if desired is None or desired==current(h,n):continue
            key()
            shot("select-"+str(h)+"-"+str(n))
            pick(options.index(desired))
            delay(.15)
            r=snap()
            if current(h,n)!=desired:
                shot("misfit-"+str(h)+"-"+str(n))
                raise RuntimeError(f"Equipment mismatch for {h}/{n} wanted {desired}, got {current(h,n)}, {options}")
        log("equipped",hero=h,loadout=[current(h,n) for n in range(3)])
        for _ in range(3):key("Cross")
        delay(.9)
    shot("geared")
