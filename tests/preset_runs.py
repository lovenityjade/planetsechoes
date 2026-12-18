"""Play the twenty standard presets on the real player disc, one at a time.

Only controller input is sent. Like trials.py this requires private tracks.
Results include the CD fingerprint as well as the shorter settings seal, so
a boot from an older build is distinguishable even with the same settings.
"""
import argparse
import json
import re
import subprocess
import sys

from engine.plan import generate
from engine.settings import DIFFICULTIES,LENGTHS,parse_envelope
from psx.disc import sha
from trials import PRESETS,ROOT,recipe

# Difficulty rows, length columns. These are controller strategies only.
# A zero means play straight from New Game without any crew practice.
TRAIN=((0,0,75,95),(0,36,80,95),(0,65,95,95),(0,75,95,95),(0,80,95,95))
ORDER=tuple(f"{i}{j}" for j in range(len(LENGTHS)) for i in range(len(DIFFICULTIES)))

def strategy(case):
    d,t=map(int,case)
    target=TRAIN[d][t]
    args=["--witness"]
    if target:args.extend(["--train",str(target)])
    if t>=2:args.append("--summon")
    return args

def outcome(lines,plan,returncode):
    """A clean controller exit alone doesn't imply victory or even a boot."""
    events=[json.loads(line) for line in lines if line.startswith('{"action":')]
    def matching(action):return [e for e in events if e["action"]==action]
    start=matching("start")
    ends=matching("complete")
    last=events[-1] if events else {}
    n=last.get("checks",0)
    total=len(plan.checks)
    reports=[e["goal"] for e in matching("approval")]
    awarded=[e["location"] for e in matching("received")]
    ok=(returncode==0 and len(start)==1 and start[0].get("seal")==plan.seal
        and start[0]["checks"]==0 and len(ends)==1 and ends[0]==last
        and last.get("room")==72 and last.get("seal")==plan.seal
        and last.get("total")==total and n==len(set(awarded))==len(awarded)
        and set(awarded)<={c.id for c in plan.checks}
        and last.get("reports")==plan.o["required"]==len(set(reports))==len(reports)
        and set(reports)<=set(plan.o["goals"])
        and last.get("percent")==((n*10000+total//2)//total)/100
        and last.get("counters",{}).get("checks")==n and bool(last.get("time")))
    return dict(ok=ok,last=last.get("action"),room=last.get("room"),checks=n,total=total,
                reports=len(reports),training=len(matching("training")),frames=last.get("frame"),
                game_time=last.get("time"),returncode=returncode)

def validate(folder,case):
    # Reuse is explicit. Reject other seeds, debug discs and stale metadata.
    plan=generate(*recipe(case))
    actual=generate(*parse_envelope(json.loads((folder/"seed.json").read_text())))
    info=json.loads((folder/"disc.json").read_text())
    if (plan.digest!=actual.digest or info["hash"]!=plan.seal or info.get("debug_navigation")
        or not info["quality"]["physical_exits"] or info["checks"]!=len(plan.checks)):
        raise ValueError("Expected a player disc with the selected rules")
    track,=folder.glob("*.bin")
    cue,=folder.glob("*.cue")
    cue_text=f'FILE "{track.name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n'
    if (track.stat().st_size!=info["sectors"]*2352 or track.stem!=cue.stem
        or cue.read_text(encoding="ascii")!=cue_text
        or sha(track)!=info["sha256"]):
        raise ValueError("Unexpected player CD")
    return plan,info

def run_case(prefix,case,existing=None):
    name=prefix+case
    logs=ROOT/".tmp"/"logs"
    logs.mkdir(mode=0o700,exist_ok=True)
    folder=ROOT/".tmp"/"trial"/((existing or prefix)+case)
    d,t=map(int,case)
    args=strategy(case)
    row=dict(case=case,profile=name,difficulty=DIFFICULTIES[d],length=LENGTHS[t],args=args)
    if (ROOT/".tmp"/"retro"/name).exists():raise FileExistsError(name)
    out=logs/(name+".out")
    err=logs/(name+".err")
    if out.exists() or err.exists():raise FileExistsError(name)
    if not existing:
        subprocess.run([sys.executable,"-u","tests/trials.py",prefix,case],cwd=ROOT,check=True,
                       stdout=sys.stderr)
    plan,info=validate(folder,case)
    row.update(hash=plan.seal,sha256=info["sha256"],sectors=info["sectors"],margin=info["margin"])
    with out.open("xb") as stdout,err.open("xb") as stderr:
        result=subprocess.run([sys.executable,"-u","tests/traverse.py",str(folder),name,*args],
                              cwd=ROOT,stdout=stdout,stderr=stderr)
    with out.open() as lines:
        return row|outcome(lines,plan,result.returncode)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("profile",help="Unused prefix for new profiles and logs")
    ap.add_argument("cases",nargs="*",help="Two digits per case, e.g. 00 10 40")
    ap.add_argument("--existing",help="Reuse discs made by trials.py with this prefix")
    args=ap.parse_args()
    for value in (args.profile,args.existing):
        if value is not None and not re.fullmatch("[A-Za-z0-9_-]+",value):ap.error("Invalid prefix")
    cases=args.cases or ORDER
    if len(set(cases))!=len(cases) or not set(cases)<=set(PRESETS):ap.error("Invalid or repeated case")
    failures=[]
    for case in cases:
        try:row=run_case(args.profile,case,args.existing)
        except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as e:
            row=dict(ok=False,case=case,error=str(e))
        if not row["ok"]:failures.append(case)
        print(json.dumps(row,ensure_ascii=False),flush=True)
    print(json.dumps(dict(requested=len(cases),passed=len(cases)-len(failures),failed=failures)),flush=True)
    if failures:raise SystemExit(1)

if __name__=="__main__":main()
