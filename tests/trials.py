"""Build reproducible private field-test discs with normal player controls.

All output remains inside the project's ignored .tmp directory. Changing a
preset changes the test case. The build report contains its actual hash.
"""
import argparse,json,re
from pathlib import Path
from engine.data import HEROES
from engine.settings import DIFFICULTIES,LENGTHS,preset
from psx.build import build
from retro import ROOT

# One fixed seed number per difficulty (row) and length (column).
NUMBERS=((1,2,8,4),(2,5,6,1),(1,2,9,2),(1,1,7,15),(3,4,12,11))
PRESETS=tuple(f"{d}{t}" for d in range(5) for t in range(4))

LEADERS={f"leader{i}":name for i,name in enumerate(HEROES)}

def recipe(name):
    if name in LEADERS:
        seed,o=recipe("explore")
        # Exercise the field bank with both ordinary and costume models.
        return seed,dict(o,start=LEADERS[name],legends=True,outfits=name in ("leader2","leader3"),
                         sephiroth=True)
    if name in PRESETS:
        d,t=map(int,name)
        return "Highwind "+str(NUMBERS[d][t]),preset(DIFFICULTIES[d],LENGTHS[t])
    if name=="explore":
        from engine.data import KEYS,VEHICLES
        # Only public startup settings. Visit even optional branches without
        # needing to interrupt the route for a randomized key or plot scene.
        return "Every path",dict(goals=["shards"],opening=False,ending=False,
            always_run=True,instant_text=True,start_area="Highwind",start_count=3,
            keycards="Separate",inventory={n:1 for n in (*KEYS,*VEHICLES) if n!="Black Materia"})
    if name in ("returns","shortreturns"):
        return "Return passage",dict(goals=["shards"],entrances="Decoupled",opening=False,
            ending=False,instant_text=True,always_run=True,
            dungeon_layout="Original" if name=="returns" else "Compact")
    if name=="compact":
        return "Highwind 1",dict(preset(DIFFICULTIES[0],LENGTHS[0]),dungeon_layout="Compact")
    if name=="ice":
        # Same three heroes as the level-17 reference on the short routes.
        return "Highwind 74",dict(preset(DIFFICULTIES[0],LENGTHS[0]),starting_level=17)
    if name=="all":
        from expedition import qualification
        return "Jade 100",qualification()
    if name=="heart":
        return "Jade Heart",dict(goals=["heart"],starting_level=88,start_count=3,
            boss_hp=15,enemy_hp=20,monster_box=0,boss_box=0,no_limits=True,
            opening=False,ending=False,instant_text=True,short_supernova=True)
    raise ValueError(name)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("prefix",help="Unused local trial prefix")
    ap.add_argument("cases",nargs="+",choices=(*PRESETS,*LEADERS,"all","heart","presets","explore","compact","ice","returns","shortreturns"))
    opt=ap.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]+",opt.prefix):ap.error("Invalid prefix")
    inputs=sorted((ROOT/".tmp/pristine").glob("ff7-?.bin"))
    cases=(*PRESETS,*[n for n in opt.cases if n!="presets"]) if "presets" in opt.cases else opt.cases
    for case in dict.fromkeys(cases):
        folder=ROOT/".tmp"/"trial"/(opt.prefix+case)
        seed,options=recipe(case)
        r=build(inputs,folder,seed,options)
        assert r["quality"]["physical_exits"] and not r.get("debug_navigation")
        print(json.dumps(dict(folder=folder.name,seed=seed,seal=r["hash"],checks=r["checks"],
                              sectors=r["sectors"],margin=r["margin"])),flush=True)

if __name__=="__main__":main()
