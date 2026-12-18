"""Exercise player movement through DuckStation on a private X server.

Use the ordinary keyboard-to-pad bindings. A fresh F1 snapshot gives
read-only feedback after each command. Nothing is injected or restored.
The frame numbers here are estimates from the configured speed.
"""
import argparse,json,re
from pathlib import Path
from duck import ROOT,launch,wait
from gauntlet import snapshot
from overland import EV,Walk,shards,survey,ship
from psx.state import SEAL
from engine.plan import generate
from engine.settings import parse_envelope
from psx.disc import Disc

class DuckPad:
    def __init__(self,pad,profile,speed):
        self.pad=pad
        self.path=profile
        self.ram=None
        self.fps=60*speed
        self.frame=0
    def memory(self,a,n):
        if self.ram is None:
            self.ram=snapshot(self.pad,self.path)
        return bytes(self.ram[a:a+n])
    def run(self,frames,key=""):
        # A three-frame tap at 4x is shorter than a host frame. Hold
        # Square and the prompt selector long enough for a controller poll.
        if key:self.pad(f"{key}:{max(.080 if key in ('Square','R1') else .011,frames/self.fps):.5f}")
        else:wait(frames/self.fps)
        self.frame+=frames
        self.ram=None
    def press(self,key="Circle",delay=27):
        self.run(7,key)
        self.run(delay)
    def shot(self,name):self.pad("@"+name)
    def start_game(self):
        # Shader compilation and CD reads can substantially delay boot.
        # Wait for the seed seal and the white glove on the 640x480 output.
        def title_visible(pic):
            seal=pic.crop((28,424,160,451)).get_flattened_data()
            return sum(g>120 and b>120 and r<90 for r,g,b in seal)>28
        self.run(1300)
        for _ in range(36):
            pic=self.pad("@title")
            if title_visible(pic):break
            self.press("Start",330)
        else:raise RuntimeError("Title seal did not appear")
        for _ in range(8):
            glove=pic.crop((230,206,274,235)).convert("L")
            if sum(glove.histogram()[155:])>50:break
            self.press("Up",56)
            pic=self.pad("@title")
        else:raise RuntimeError("Could not select New Game")
        # On a busy host the title can be visible before the first
        # controller poll. Never repeat Circle once the title fades
        # (it would select Play instead of Skip at the movie prompt).
        for _ in range(6):
            self.run(14,"Circle")
            self.run(250)
            if not title_visible(self.pad("@starting")):break
        else:raise RuntimeError("New Game did not respond")
        self.run(1120)
        for _ in range(32):
            if self.memory(EV+SEAL,2)==b"PE":break
            self.run(90)
        else:raise RuntimeError("New Game never initialized the seed")

    def steps(self,seq):
        if seq[0]=="1200":
            self.start_game()
            return
        for s in seq:
            if s.isdigit():self.run(int(s))
            elif s.startswith("@"):self.shot(s[1:])
            elif s.startswith("d"):
                # The opening prompt can still be fading in on a busy host.
                # Confirm Skip only once the field VM has seen the D-pad.
                target=int(s[1:])+1
                for _ in range(45):
                    if self.memory(0x832a0,2)!=b"\x06\0":
                        self.run(60)
                        continue
                    selected=self.memory(0x75e24+240,1)[0]
                    if selected==target:break
                    if selected not in (1,2):raise RuntimeError("Unexpected opening cursor")
                    self.press("Down" if selected<target else "Up",25)
                else:raise RuntimeError("Opening prompt did not respond")
                self.shot("opening")
                self.press()
            else:self.press(s)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    ap.add_argument("profile")
    ap.add_argument("--speed",type=float,default=4)
    ap.add_argument("--walk-out",action="store_true")
    ap.add_argument("--collect",action="store_true")
    ap.add_argument("--witness",action="store_true")
    ap.add_argument("--limit",type=int,default=0)
    ap.add_argument("--train",type=int,default=0)
    ap.add_argument("--summon",action="store_true")
    ap.add_argument("--survey",help="all or comma-separated area keys")
    ap.add_argument("--approach",action="store_true")
    ap.add_argument("--ship",action="store_true")
    args=ap.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]+",args.profile):ap.error("Invalid profile")
    profile=ROOT/".tmp"/"duck"/args.profile
    if profile.exists():raise FileExistsError(profile)
    base=args.folder.resolve()
    if json.loads((base/"disc.json").read_text()).get("debug_navigation"):
        raise ValueError("Expected player build")
    plan=generate(*parse_envelope(json.loads((base/"seed.json").read_text())))
    with Disc(ROOT/".tmp/pristine/ff7-3.bin") as disc:
        with launch(next(base.glob("*.cue")),slug=args.profile,speed=args.speed) as command:
            core=DuckPad(command,profile,args.speed)
            w=Walk(core,plan,disc,True)
            try:
                if args.collect or args.witness:
                    from traverse import Journey
                    route=Journey(core,plan,disc,True)
                    if args.witness:route.witness(args.train,summon=args.summon)
                    else:route.run(args.limit)
                elif args.ship:ship(w)
                elif args.survey:survey(w,list(plan.routes) if args.survey=="all" else args.survey.split(","),args.approach)
                else:shards(w,rescue=not args.walk_out)
            except Exception:
                core.shot("stopped")
                raise
if __name__=="__main__":main()
