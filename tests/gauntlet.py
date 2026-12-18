"""Run each shuffled formation in isolation, using a real DuckStation pad.
PYTHONPATH=. python tests/gauntlet.py --prefix cycle1 .tmp/pristine/ff7-?.bin
The generated discs are disposable. Only private states and captures survive.
"""
import argparse,json,re,shutil,struct,tempfile,time,sys
from pathlib import Path
from compression import zstd
from duck import launch,ROOT,wait
from psx.merge import identify_inputs,merge
from psx.base import make_cue
from psx.disc import Disc,check_sectors,LIMIT
from psx.build import edit
from psx.state import COUNTS,BOSSES_WON,done,offset
from engine.data import BOSSES
from engine.plan import generate
from engine.settings import canonical

def read_state(path):
    data=path.read_bytes()
    pos=int.from_bytes(data[0xd4:0xd8],"little")
    raw=zstd.decompress(data[pos:])
    start=raw.index(b"battle.x\0")-0x10014
    assert 0<start<200000 and len(raw)>=start+0x200000, "Unsupported DuckStation state layout"
    return memoryview(raw)[start:start+0x200000]

def snapshot(pad,profile):
    save=profile/"duckstation/savestates/savestate_1.sav"
    prev=save.stat().st_mtime_ns if save.exists() else 0
    # DuckStation declines F1 during a card write. A single write logs
    # 128 sectors, enough to push the refusal out of a small log tail.
    log=profile/"run.log"
    missed=0
    for attempt in range(8):
        start=log.stat().st_size if log.is_file() else 0
        # A very short key pulse may fall between two host input polls.
        pad("F1:.080" if attempt else "F1:.045")
        for _ in range(35):
            try:
                if save.stat().st_mtime_ns!=prev:return read_state(save)
            except (FileNotFoundError,zstd.ZstdError,ValueError,IndexError):
                pass  # The state can be renamed or compressed during this read.
            wait(.1)
        if not log.is_file():break
        with log.open("rb") as stream:
            stream.seek(start)
            feedback=stream.read()
        if b"Cannot save state while memory card is being saved" in feedback:
            wait(.4)
            continue
        if b"Saving state to" in feedback:break
        missed+=1
        if missed>=3:break
    raise RuntimeError("Could not read new state in "+str(profile))

def inspect(r,boss,index):
    def flag(triple):
        bank,byte,bit=triple
        return bool(r[0x9c6e4+offset(bank,byte)]&(1<<bit))
    def count(key):return struct.unpack_from("<H",r,0x9d388+COUNTS[key])[0]
    actors=0xf83e0
    def health(i):return struct.unpack_from("<I",r,actors+104*i+44)[0]
    battle=r[0x9d388+218]
    record=dict(in_battle=battle,cleared=flag(done(index)),defeated=flag(BOSSES_WON[boss]),
                bosses=count("bosses"),checks=count("checks"))
    if battle:record["hp"]=[health(i) for i in range(10) if r[actors+104*i+8]!=255]
    return record

def play(cue,slug,boss,index):
    profile=ROOT/".tmp"/"duck"/slug
    if profile.exists():raise FileExistsError("Choose an unused prefix for "+slug)
    with launch(cue,slug=slug,speed=7) as pad:
        def steps(s):
            for step in s.split():pad(step)
        steps("6 @title Start:.04 2.2 Up:.023 .3 Circle:.024 3.1 @entry "
              "Square:.065 .25 Down:.02 Circle:.024 .25 Down:.02 Circle:.024 2.45 "
              "Square:.065 .25 Circle:.037 .22 Down:.02 Circle:.024 .3 @challenge "
              "Circle:.037 3.25 @battle")
        start=inspect(snapshot(pad,profile),boss,index)
        if start["in_battle"]!=1:return dict(ok=False,start=start,error="Battle did not start")
        for n in range(4):
            for _ in range(24):pad("Circle:.034")
            pad("@result"+str(n))
            result=inspect(snapshot(pad,profile),boss,index)
            if result["cleared"] and result["defeated"] and result["bosses"]==result["checks"]==1:
                return dict(ok=True,start=start,finish=result)
        return dict(ok=False,start=start,finish=result,error="No victory after repeated basic attacks")

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("disc",type=Path,nargs=3)
    cli.add_argument("--prefix",required=True)
    cli.add_argument("--seed",default="Jade")
    cli.add_argument("--only",type=int,nargs="+",choices=BOSSES)
    cli.add_argument("--options",type=json.loads,default={})
    args=cli.parse_args()
    if not re.fullmatch("[A-Za-z0-9_-]{1,32}",args.prefix):cli.error("Invalid prefix")
    paths=identify_inputs(args.disc)
    failures=0
    with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as folder:
        base=Path(folder)/"base.bin"
        merge(paths,base)
        for boss in args.only or BOSSES:
            name=BOSSES[boss]
            slug=args.prefix+"-"+str(boss)
            stamp=time.monotonic()
            record=dict(profile=slug,boss=name,formation=boss,ok=False)
            destination=Path(folder)/"seed.bin"
            try:
                options=dict(opening=False,start_area="reactor",starting_level=90,start_count=3,
                    plando={"bosses":{"reactor.boss.324":name}},no_intro=True,show_hp=True,
                    scaling="Location",boss_hp=20,fast_results=True,fast_battle=True,no_materia=True)
                p=generate(args.seed,options|args.options)
                assert p.bosses["reactor.boss.324"]==boss
                index=next(i for i,c in enumerate(p.checks) if c.id=="reactor.boss.324")
                shutil.copyfile(base,destination)
                with Disc(destination,scratch=True) as d:report=edit(d,p)
                assert report["sectors"]<=LIMIT and not check_sectors(destination)
                record.update(hash=p.seal,sectors=report["sectors"])
                record.update(play(make_cue(destination),slug,boss,index))
            except Exception as e:
                record["error"]=repr(e)
            finally:
                destination.unlink(missing_ok=True)
            record["seconds"]=round(time.monotonic()-stamp,2)
            print(canonical(record),flush=True)
            failures+=int(not record["ok"])
    sys.exit(int(bool(failures)))

if __name__=="__main__":main()
