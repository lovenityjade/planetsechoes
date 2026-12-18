"""Private PE3 test pack. Do not publish patches, which can contain game data."""
import hashlib, json, struct, sys, zlib
from pathlib import Path
import numpy as np
from psx.merge import identify_inputs
from psx.disc import Disc, RAW, LIMIT, check_sectors
from contextlib import ExitStack

def pack(folder, paths, output):
    paths=identify_inputs(paths)
    report=json.loads((folder/"disc.json").read_bytes())
    seal=report["hash"]
    target=folder/f"Planets-Echoes-{seal}.bin"
    size=target.stat().st_size
    if size%RAW or size>LIMIT*RAW or check_sectors(target):
        raise ValueError("Invalid output track")
    with ExitStack() as stack:
        original=[stack.enter_context(Disc(p)) for p in paths]
        end=stack.enter_context(Disc(target))
        # Compare sectors without the MSF address, which changes when movies move.
        def key(mm,i):
            a=i*RAW
            return mm[a+16:a+72]+mm[a+1216:a+1248]+mm[a+2304:a+2352]
        index={}
        for disc in (0,1,2):
            src=original[disc]
            for j in range(src.count):
                index[key(src.mm,j)]=(disc,j)
        digest=hashlib.sha256()
        temp=output.with_suffix(".part")
        with temp.open("xb") as out:
            out.write(b"PE3A"+seal.encode()+struct.pack(">I",size)+bytes.fromhex(report["sha256"]))
            i=0
            while i<end.count:
                disc,pos=index.get(key(end.mm,i),(2,i%original[2].count))
                if i<original[2].count and key(end.mm,i)==key(original[2].mm,i):
                    disc,pos=2,i
                take=min(256,end.count-i,original[disc].count-pos)
                data=end.mm[i*RAW:(i+take)*RAW]
                digest.update(data)
                src=original[disc].mm[pos*RAW:(pos+take)*RAW]
                delta=b"" if src==data else zlib.compress(np.bitwise_xor(np.frombuffer(src,"u1"),np.frombuffer(data,"u1")).tobytes(),3)
                out.write(struct.pack(">IIII",disc,pos*RAW,len(data),len(delta)))
                out.write(delta)
                i+=take
        if digest.hexdigest()!=report["sha256"]:raise ValueError("SHA mismatch")
        temp.replace(output)
        print(seal,output.stat().st_size,digest.hexdigest())

if __name__=="__main__":
    folder,output,*paths=map(Path,sys.argv[1:])
    if output.exists():raise FileExistsError(output)
    pack(folder,paths,output)
