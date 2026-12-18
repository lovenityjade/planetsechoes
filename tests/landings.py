"""Boot a new private disc at each starting location and try both ways home.

Each child gets a fresh BIOS profile and card. Keep captures and controller
logs but only one temporary player disc at a time.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from engine.data import AREAS,HEROES
from engine.plan import generate
from engine.rooms import entry
from engine.settings import parse_envelope
from psx import state as st
from psx.build import build
from psx.disc import Disc
from psx.qualify import tests as configurations
from retro import Probe,ROOT
from traverse import Journey,EV

def cases(seed):
    rules={name.removeprefix("landing "):opts for name,opts in configurations(seed,landings=True)
           if name.startswith("landing ")}
    assert set(rules)==set(AREAS)
    for layout in ("Original","Compact"):
        rules["random-"+layout.lower()]=dict(random_start=True,start="Random",entrances="Decoupled",
                                            dungeon_layout=layout)
    return rules

def play(folder,profile):
    plan=generate(*parse_envelope(json.loads((folder/"seed.json").read_text())))
    report=json.loads((folder/"disc.json").read_text())
    assert report["hash"]==plan.seal and not report.get("debug_navigation")
    area=plan.start
    room=entry(area,plan.o)
    party=[HEROES.index(n) for n in plan.party]
    with Disc(ROOT/".tmp/pristine/ff7-3.bin") as disc:
        pad=Probe(folder,profile)
        try:
            w=Journey(pad,plan,disc,True)
            def verify(target):
                assert w.room()==target and not w.window() and not w.read(0x9ac26)
                assert not w.checked() and not w.done and not w.read(EV+st.REPORTS)
                assert w.flag(st.VISITED[area]) and w.read(EV+st.COUNTS["visits"],"H")==1
                assert w.party==party+[255]*(3-len(party))
                assert w.g.memory(EV+st.SEAL,6)==b"PE"+bytes.fromhex(plan.seal)
            w.start()
            w.wait_for(room)
            verify(room)
            pad.shot("origin")
            w.deck()
            verify(72)
            pad.shot("bridge")
            w.pilot()
            w.fly(area)
            verify(room)
            pad.shot("return")
            w.rescue()
            verify(72)
            pad.shot("rescued")
            w.event("complete",seal=plan.seal,area=area,origin=room,party=party)
        except Exception:
            pad.shot("stopped")
            raise
        finally:
            pad.close()

def run(seed,profile,settings):
    logs=ROOT/".tmp/logs"
    logs.mkdir(mode=0o700,exist_ok=True)
    out=logs/(profile+".out")
    err=logs/(profile+".err")
    if (ROOT/".tmp/retro"/profile).exists() or out.exists() or err.exists():
        raise FileExistsError(profile)
    plan=generate(seed,settings)
    with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as work:
        folder=Path(work)/"player"
        info=build(sorted((ROOT/".tmp/pristine").glob("ff7-?.bin")),folder,seed,settings)
        with out.open("xb") as stdout,err.open("xb") as stderr:
            result=subprocess.run([sys.executable,"-u",__file__,profile,"--boot",str(folder)],
                                  cwd=ROOT,stdout=stdout,stderr=stderr)
    events=[json.loads(s) for s in out.read_text().splitlines() if s.startswith('{"action":')]
    last=events[-1] if events else {}
    actions=[v["action"] for v in events if v["action"] in ("start","depart","flight","approach","complete")]
    ok=(result.returncode==0 and actions==["start","depart","flight","approach","complete"]
        and last.get("action")=="complete" and last["seal"]==info["hash"]==plan.seal
        and last["area"]==plan.start and last["origin"]==entry(plan.start,plan.o)
        and last["room"]==72 and last["checks"]==last["reports"]==0)
    return dict(ok=ok,area=plan.start,hash=plan.seal,sha256=info["sha256"],
                room=last.get("room"),frame=last.get("frame"),party=last.get("party"))

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("profile")
    cli.add_argument("areas",nargs="*")
    cli.add_argument("--seed",default="Planet 7")
    cli.add_argument("--boot",type=Path,help=argparse.SUPPRESS)
    args=cli.parse_args()
    if not re.fullmatch("[a-zA-Z0-9_-]+",args.profile):cli.error("Invalid profile")
    if args.boot:return play(args.boot.resolve(),args.profile)
    rules=cases(args.seed)
    selected=args.areas or list(rules)
    if len(selected)!=len(set(selected)) or not set(selected)<=rules.keys():
        cli.error("Invalid or repeated area")
    failed=[]
    for k in selected:
        name=args.profile+"-"+k
        try:row=run(args.seed,name,rules[k])
        except (ValueError,KeyError,OSError,AssertionError) as exc:
            row=dict(ok=False,error=str(exc))
        if not row["ok"]:failed.append(k)
        print(json.dumps(dict(case=k,profile=name,**row)),flush=True)
    print(json.dumps(dict(requested=len(selected),failed=failed)),flush=True)
    if failed:raise SystemExit(1)

if __name__=="__main__":main()
