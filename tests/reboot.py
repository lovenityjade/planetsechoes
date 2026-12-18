"""Private cold-boot checks for Auto Save and Rescue.

Use separate emulator processes for play and verification. The only
shared game state is a real raw card created by the first run.
"""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
from engine.plan import generate
from engine.settings import parse_envelope,preset,DIFFICULTIES,LENGTHS
from engine.data import MATERIA
from psx import state as st
from psx.disc import Disc
from retro import Probe,ROOT
from traverse import Journey,EV
from tactics import socket

def progress(g):
    # Active party, equipment, HP/MP and XP, stock, materia and gil.
    # Exclude the clock, position and other fields that change on travel.
    items=g.g.memory(0x9cbe0,640+800)
    heroes=[0x9c738+132*h for h in g.party if h<9]
    gear=b"".join(g.g.memory(base+28,3)+g.g.memory(base+64,64) for base in heroes)
    return dict(seal=g.plan.seal,bits=hex(g.done),shards=g.read(EV+st.SHARDS,"H"),
                gil=g.read(0x9d260,"I"),stock=hashlib.sha256(items).hexdigest(),
                gear=hashlib.sha256(gear).hexdigest(),party=g.party,
                stats=[list(g.read(base+44,"4HI2HI")) for base in heroes])

def recover(g,locations,new):
    """Cancel Rescue, accept it, then revisit each pickup after a cold boot."""
    indices={c.id:i for i,c in enumerate(g.plan.checks)}
    order=[indices[n] for n in locations]
    assert len(set(order))==len(order)
    for i in order:
        c=g.plan.checks[i]
        assert c.kind in ("chest","ground") and c.id not in g.plan.traps
    if new:
        g.start()
        for i in order:
            g.collect(i)
            g.idle()
        g.g.shot("last-pickup")
        saved=progress(g)
        origin=g.room(),g.entity(g.player())
        g.steps("Triangle 160 Up Up Circle 210 Up Circle 44 @cancel Cross 60 Start 360")
        assert (g.room(),g.entity(g.player()))==origin and not g.window() and not g.read(0x9ac26)
        assert progress(g)==saved
        g.event("cancelled")
        g.rescue()
        assert progress(g)==saved
        g.g.shot("rescued")
    else:g.resume()
    assert g.room()==72 and g.flag(st.AUTOSAVE)
    assert not g.flag(st.SAVE_ERROR) and not g.flag(st.DIRTY)
    assert g.done==sum(1<<i for i in order) and g.checked()==len(order)
    g.event("verified",**progress(g))
    if not new:
        saved=progress(g)
        for i in order:
            g.travel(g.plan.checks[i].room)
            actor,_=g.host(i)
            assert g.read(0x74ea4+132*actor+0x5b),"Claimed reward is still interactive"
            g.g.shot("revisit-"+str(g.room()))
            assert progress(g)==saved
            g.event("revisited",location=g.plan.checks[i].id)

def check(g):
    assert g.room()==72 and not g.checked()
    assert g.flag(st.HEARD["kalm"]) and g.read(EV+st.COUNTS["rumors"],"H")==1
    assert g.flag(st.AUTOSAVE) and not g.flag(st.SAVE_ERROR) and not g.flag(st.DIRTY)
    assert g.read(0x9c738+64)==MATERIA["Restore"]
    g.event("verified",seal=g.plan.seal,heard="kalm",materia="Restore",xp=g.read(0x9c738+60,"I"))

def play(g):
    def card():
        g.g.save_card()
        return (g.g.out/"save"/"card.mcd").read_bytes()
    def cycle():
        g.door(74)
        g.door(72)
        return card()
    def toggle(on):
        g.steps("Triangle 180 Up Up Circle 230 Up Up Circle 60")
        g.g.shot("auto-"+("on" if on else "off"))
        assert g.flag(st.AUTOSAVE)==on and not g.flag(st.SAVE_ERROR)
        g.press("Start",360)
    g.start()
    g.rumor("kalm")
    before=card()
    g.rescue()
    assert g.flag(st.HEARD["kalm"]) and not g.flag(st.DIRTY)
    first=card()
    assert first!=before,"Hearing one rumor should trigger the next checkpoint"
    assert cycle()==first,"An empty round trip should not wear the card"
    g.event("saved",change="rumor")
    socket(g,0,MATERIA["Restore"])
    second=cycle()
    assert second!=first,"The Materia menu alone should dirty the card"
    assert cycle()==second
    g.event("saved",change="materia")
    toggle(False)
    g.door(74)
    g.actor(9)
    g.pick()
    g.pick()
    xp=g.read(0x9c738+60,"I")
    overlay=g.g.memory(0xa0000,16)
    g.pick(0,delay=820)
    g.wait(lambda:g.g.memory(0xa0000,16)==overlay and g.read(0x9c738+60,"I")>xp,400)
    g.g.run(260)
    g.idle()
    g.door(72)
    assert card()==second,"Auto Save off must leave card contents intact"
    toggle(True)
    third=cycle()
    assert third!=second
    assert cycle()==third
    g.event("saved",change="re-enabled")
    check(g)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    ap.add_argument("profile")
    ap.add_argument("--card",type=Path)
    ap.add_argument("--recover",nargs="+",metavar="CHECK",help="Visit untrapped pickups before testing Rescue")
    opt=ap.parse_args()
    base=opt.folder.resolve()
    p=generate(*parse_envelope(json.loads((base/"seed.json").read_text())))
    if opt.recover:
        assert p.start=="Highwind" and p.o["auto_save"] and not p.o["remember_cursor"]
    else:assert p.seal==generate("Highwind 2",preset(DIFFICULTIES[1],LENGTHS[0])).seal
    assert not json.loads((base/"disc.json").read_text()).get("debug_navigation")
    if not opt.card:
        records=[]
        for suffix in ("play","boot"):
            args=[sys.executable,str(Path(__file__).resolve()),str(base),opt.profile+"-"+suffix]
            if opt.recover:args.extend(["--recover",*opt.recover])
            if suffix=="boot":
                args.extend(["--card",str(ROOT/".tmp"/"retro"/(opt.profile+"-play")/"save/card.mcd")])
            else:args.extend(["--card","new"])
            result=subprocess.run(args,stdout=subprocess.PIPE,text=True)
            print(result.stdout,flush=True)
            result.check_returncode()
            entry,=[json.loads(row) for row in result.stdout.splitlines() if row.startswith('{"action": "verified"')]
            entry.pop("frame")
            records.append(entry)
        assert records[0]==records[1],records
        return
    with Disc(ROOT/".tmp/pristine/ff7-3.bin") as disc:
        new=opt.card==Path("new")
        core=Probe(base,opt.profile,None if new else opt.card)
        try:
            g=Journey(core,p,disc)
            if opt.recover:recover(g,opt.recover,new)
            elif new:play(g)
            else:
                g.resume()
                check(g)
        except Exception:
            core.shot("stopped")
            raise
        finally:core.close()
if __name__=="__main__":main()
