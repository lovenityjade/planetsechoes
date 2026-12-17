"""Non-destructive disc census. Reports metadata only, no game content."""
import argparse, collections, json, hashlib, re
from pathlib import Path
from .disc import Disc, RAW, LIMIT, sha, check_sectors

SIZES=(747435024,732657408,659561952)
def identify(path):
    with Disc(path) as disc:
        boot=disc.read('SYSTEM.CNF')
        match=re.search(rb'SCUS_941\.6([345])',boot.upper())
        if not match:raise ValueError('Only FFVII NTSC-U is supported')
        n=int(match.group(1))-2
        if disc.count*RAW!=SIZES[n-1]:raise ValueError(f'Unexpected track size for CD {n}')
        for name in (match[0].decode(),'INIT/KERNEL.BIN','BATTLE/SCENE.BIN','FIELD/MD1STIN.DAT'):
            disc[name]
    return n

def census(path,verify):
    bypath={}
    with Disc(path) as disc:
        groups=collections.Counter()
        for name,extent in disc.files.items():
            start=extent.lba*RAW
            n=extent.n
            if extent.lba+n>disc.count:
                raise ValueError(f'Extent outside disc: {name} ({extent})')
            raw=memoryview(disc.mm)[start:start+n*RAW]
            digest=hashlib.sha256()
            if n:
                # Remove addresses, EDC & ECC so the same content at two LBAs compares equal.
                for pos in range(0,len(raw),RAW):
                    digest.update(raw[pos+16:pos+(2348 if raw[pos+18]&32 else 2072)])
            del raw
            bypath[name]=[extent.lba,extent.size,n,digest.hexdigest()]
            groups[name.split('/')[1]]+=n
        result=dict(volume=disc.volume,sha256=sha(path),sectors=disc.count,remaining=LIMIT-disc.count,
                   files=len(disc.files),by_folder=groups,movies={k:v[2] for k,v in bypath.items()
                   if k.startswith('/MOVIE') or k.endswith('.MOV') or k.endswith('.STR')})
        if verify:
            errors=check_sectors(path)
            result['integrity']=dict(error_count=len(errors),first=errors[:5])
    return result,bypath

def audit(paths,verify=True):
    indexed={identify(p):p for p in paths}
    if set(indexed)!={1,2,3} or len(paths)!=3:raise ValueError('One distinct image per disc required')
    discs={}
    hashes={}
    seen=collections.Counter()
    for n in (1,2,3):
        report,files=census(indexed[n],verify)
        for name,(start,size,sectors,key) in files.items():
            hashes[key]=sectors
            seen[name]+=1
        discs[n]=report
    return dict(discs=discs,deduplicated_file_sectors=sum(hashes.values()),
                common_paths=sum(v==3 for v in seen.values()),limit=LIMIT)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('discs',nargs=3,type=Path)
    cli.add_argument('--no-verify',action='store_true')
    args=cli.parse_args()
    print(json.dumps(audit(args.discs,not args.no_verify),indent=2))

