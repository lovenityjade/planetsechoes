"""Check many actual seed numbers without any game files or emulator.
This verifies reachability, quota arithmetic, and each native tracker layout.
"""
import argparse
import collections
import itertools
from multiprocessing import Pool
import time

from engine.settings import DIFFICULTIES,LENGTHS,Invalid,canonical,preset
from engine.plan import generate
from psx.ledger import index
from psx.state import tracked
from test_logic import prove


def check(job):
    d,t,start,end,prefix=job
    opts=preset(d,t)
    counts=collections.Counter()
    example={}
    depths=collections.Counter()
    for i in range(start,end):
        try:
            p=generate(prefix+" "+str(i),opts)
            prove(p)
            # Exercise the actual index encoder even without disc textures.
            # Unknown requirements, disabled flags and width limits fail here.
            encoded=index(p,{})
            items,crew,bosses=tracked(p)
            assert int.from_bytes(encoded[4:6],"little")==len(p.checks)
            assert int.from_bytes(encoded[6:8],"little")==len(items)
            assert int.from_bytes(encoded[8:10],"little")==len(crew)
            assert int.from_bytes(encoded[10:12],"little")==len(bosses)
            depths[len(p.spheres)]+=1
        except Invalid as err:
            counts[str(err)]+=1
            example.setdefault(str(err),i)
    return dict(level=d,duration=t,start=start,end=end,passed=sum(depths.values()),
                failed=sum(counts.values()),errors=counts,examples=example,depths=depths)


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--count",type=int,default=100)
    cli.add_argument("--processes",type=int,default=1)
    cli.add_argument("--seed",default="Highwind")
    a=cli.parse_args()
    if min(a.count,a.processes)<1:cli.error("Positive count and processes required")
    pairs=list(itertools.product(DIFFICULTIES,LENGTHS))
    jobs=[(d,t,i,min(i+25,a.count),a.seed) for i in range(0,a.count,25) for d,t in pairs]
    start=time.monotonic()
    total=failed=0
    with Pool(a.processes) as pool:
        for result in pool.imap(check,jobs):
            print(canonical(result),flush=True)
            total+=result["passed"]+result["failed"]
            failed+=result["failed"]
    print(canonical(dict(total=total,failed=failed,seconds=round(time.monotonic()-start,1),
                         seed=a.seed,per_preset=a.count)))
    if failed:raise SystemExit(1)


if __name__=="__main__":main()
