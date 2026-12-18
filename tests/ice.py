"""Level 17 Beginner regression on the actual PS1 battle screen.

Use tests/trials.py with the ice recipe. Each formation starts a new process
and a fresh memory card. Only the test pilot's opening spell is prescribed.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from engine.data import BOSSES
from engine.plan import generate
from engine.settings import parse_envelope
from psx.disc import Disc
from retro import Probe,ROOT
from traverse import Journey
from trials import recipe

# Initial maximum HP of the first enemy in each reference formation.
EXPECTED={288:2645,324:2045,364:2245,386:2545,488:3645}
COST=52

def opener(g,boss):
    g.start()
    index,=[i for i,c in enumerate(g.plan.checks) if g.plan.bosses.get(c.id)==boss]
    c=g.plan.checks[index]
    assert g.available(c.area)
    g.travel(c.room)
    actor,choice=g.host(index)
    g.actor(actor)
    if choice is not None:g.pick(choice)
    g.pick(delay=640)
    # Offsets from native/actors.h. Snapshot only the active combat records.
    def hp(i):return g.read(0xf83e0+104*i+44,"I")
    def mp():return g.read(0xf83e0+40,"H")
    def cursor():return g.read(0xf3896,"h")
    def cloud():return g.read(0xf38a0)==0
    def ready():
        return g.read(0xd24f0+50)==1 and g.read(0xf83cc,"H")==boss and 0<hp(4)<10000000
    for _ in range(220):
        if ready():break
        g.g.run(5)
    assert ready(),f"Never entered {BOSSES[boss]}"
    assert [g.read(0xf83e0+104*i+8,"BB") for i in range(3)]==[(0,17),(2,17),(7,17)]
    level=g.read(0xf83e0+104*4+9)
    maximum=g.read(0xf83e0+104*4+48,"I")
    assert maximum==EXPECTED[boss],(boss,level,maximum)
    g.g.shot("ready")
    for _ in range(500):
        if g.read(0xf514d)==2 and cursor()==1:
            if cloud():break
            g.press("Triangle",23)
        else:g.g.run(8)
    else:raise RuntimeError("Cloud's command menu did not open")
    assert list(g.g.memory(0x9d954,24)[::8])==[30,31,32],"Expected Ice / Ice2 / Ice3"
    balance=mp()
    g.press("Down",18)
    g.press(delay=27)
    g.press("Right",18)
    g.press("Right",18)
    g.g.shot("ice3")
    g.press(delay=22)
    g.g.shot("target")
    before=hp(4)
    # Never queue a basic attack before the damage from the spell registers.
    for _ in range(450):
        if balance-mp()==COST and hp(4)<before:break
        if mp()==balance:before=hp(4)
        if cloud() and cursor()==0 and g.read(0xf514d)==2:g.press(delay=12)
        else:g.g.run(5)
    else:raise RuntimeError(f"Ice 3 never landed on {BOSSES[boss]}")
    left=hp(4)
    g.g.shot("damage")
    g.event("ice",seal=g.plan.seal,boss=BOSSES[boss],formation=boss,level=level,
            maximum=maximum,before=before,left=left,cost=balance-mp())
    assert 0<left<before<=maximum,(boss,before,left)
    # Let the enemy act without pressing Attack. Measure a new HP change
    # separately from any damage the party took before casting.
    previous=[hp(i) for i in range(3)]
    for _ in range(720):
        g.g.run(6)
        current=[hp(i) for i in range(3)]
        if not hp(4) or g.read(0xf83cc,"H")!=boss:break
        losses=[a-b for a,b in zip(previous,current)]
        if max(losses)>0:
            g.g.shot("response")
            g.event("response",boss=BOSSES[boss],loss=losses,hp=current)
            return
        previous=current
    raise RuntimeError(f"No retaliation measured for {BOSSES[boss]}")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder",type=Path)
    ap.add_argument("profile")
    ap.add_argument("--battle",type=int,choices=EXPECTED)
    args=ap.parse_args()
    if args.battle is None:
        for n in EXPECTED:
            subprocess.run([sys.executable,"-u",str(Path(__file__).resolve()),str(args.folder),
                            args.profile+str(n),"--battle",str(n)],check=True)
        print(json.dumps(dict(passed=len(EXPECTED),level=17,spell="Ice 3")))
        return
    base=args.folder.resolve()
    p=generate(*parse_envelope(json.loads((base/"seed.json").read_text())))
    info=json.loads((base/"disc.json").read_text())
    assert p.digest==generate(*recipe("ice")).digest and info["hash"]==p.seal
    assert p.o["materia_level"]=="Instant" and not info.get("debug_navigation")
    with Disc(ROOT/".tmp/pristine/ff7-3.bin") as disc:
        core=Probe(base,args.profile)
        try:opener(Journey(core,p,disc),args.battle)
        except Exception:
            core.shot("stopped")
            raise
        finally:core.close()

if __name__=="__main__":main()
