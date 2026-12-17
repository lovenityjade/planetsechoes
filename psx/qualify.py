"""Exercise all preset pairs on a disposable, authenticated CD. No emulator claims."""
from pathlib import Path
import argparse,json,shutil,sys,tempfile,time
from engine.plan import generate
from engine.settings import DIFFICULTIES,LENGTHS,preset,canonical
from engine.goals import GOALS
from .merge import identify_inputs,merge
from .disc import Disc,sha,check_sectors,LIMIT
from .build import edit

def tests(seed,extended=False):
    for level in DIFFICULTIES:
        for length in LENGTHS:
            yield level+" / "+length,preset(level,length)
    if extended:
        for k in GOALS:yield "objective "+k,dict(goals=[k])
        yield "iron",dict(permadeath=True,last_standing=True,ironman=True,no_saving=True)
        yield "limits",dict(random_limits=True,maximum_knowledge=True,character_stats=True,exp=0,ap=0,gil=0)
        yield "chaos",dict(stat_variance=60,enemy_hp=500,boss_hp=500,weaknesses=True,
             resistances=True,status_immunities=True,drops=True,steals=True,morphs=True,
             materia_slots=True,materia_growth=True,random_mp=True,shopsanity="Expensive",
             limited_stock=True,random_shops=True,character_stats=True,random_music=True)
        yield "secrets",dict(avalanche=True,turks=True,sephiroth=True,sapphire=True,red_army=True,
             silver=True,test_zero=True,chair=True,excalibur=True,entrances="Decoupled",logic="Glitch")
        yield "prayers",dict(showdown=True,zack_prayer=True,reward="Black Materia",goals=["hybrid"])
        yield "race",dict(mystery=True,race=True,spoilers="Full")
        yield "24 reports",dict(goals=[k for k in GOALS if k!="heart"],required=24,reward="Black Materia")
        yield "blind",dict(map_tracker=False,character_tracker=False,boss_tracker=False,minimap=False)
        yield "20 report race",dict(goals=[k for k in GOALS if k!="heart"],required=20,race=True,
             shopsanity="Extorsion",gil=0,key_shops=True,character_shops=True,
             random_shops=True,limited_stock=True,character_gating=True,progressive_vehicles=True,
             entrances="All",battle_square=True,safe=True,piano=True,dig=True,password=True,
             rocket_code=True,keycards="Separate",random_start=True)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed",default="Planet 7")
    cli.add_argument("--extended",action="store_true")
    cli.add_argument("--match",default="")
    cli.add_argument("disc",type=Path,nargs=3)
    args=cli.parse_args()
    paths=identify_inputs(args.disc)
    fails=0
    with tempfile.TemporaryDirectory(dir=".tmp") as folder:
        source=Path(folder)/"base.bin"
        merge(paths,source)
        for label,options in tests(args.seed,args.extended):
            if args.match.lower() not in label.lower():continue
            start=time.monotonic()
            record=dict(name=label)
            destination=Path(folder)/"seed.bin"
            try:
                p=generate(args.seed,options)
                shutil.copyfile(source,destination)
                with Disc(destination,scratch=True) as d:record.update(edit(d,p))
                assert record["sectors"]<=LIMIT
                assert not check_sectors(destination)
                record.update(sha256=sha(destination),ok=True)
            except Exception as exc:
                record.update(ok=False,error=str(exc))
                fails+=1
            finally:
                destination.unlink(missing_ok=True)
            record["seconds"]=round(time.monotonic()-start,3)
            print(canonical(record),flush=True)
    sys.exit(int(bool(fails)))

if __name__=="__main__":main()
