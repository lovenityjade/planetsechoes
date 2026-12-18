"""Compile one private, reusable scenario with empty reward sites for the PPU."""
import hashlib
import json
import struct
from pathlib import Path
from unittest.mock import patch
from engine.plan import generate
from psx import actions, state, title, ledger
from psx.disc import Disc
from psx.compress import unpack
from psx.vm import Script,setb
from psx.ff7.ff7text import encode
from psx.build import build
from psx.fields import Field
from .prepare import pack

ROOT=Path(".tmp/ps3")
PROFILE="Offline v1"
OPTIONS=dict(hints=False, random_shops=True)
CODE=96
TEXT=64

def marker(i,part):
    return b"\xf7PE3"+struct.pack(">HB",i,part)

def scenario():
    plan=generate(PROFILE,OPTIONS)
    data=[]
    for i,c in enumerate(plan.checks):
        r=plan.rewards[c.id]
        script=Script([])
        refs=[]
        def link(value):
            refs.append(len(script.buf)+2)
            script.texts.append(encode(value,True,False))
            return 0
        script.string=link
        actions.give(script,plan,r)
        compiled=script.build()
        assert 1<=len(refs)<=2 and all(len(t)<=TEXT for t in script.texts)
        assert all(compiled[o-2:o+1]==b"\x40\0\0" for o in refs)
        assert len(compiled)+3<=CODE
        compiled+=b"\x11"+struct.pack("<H",CODE-len(compiled)-1)
        stage=next(k for k,s in enumerate(plan.spheres) if c.id in s)
        data.append((stage,r.kind,compiled.ljust(CODE,b"\0"),refs,script.texts))
    return plan,data

def compile_layout(folder,paths):
    p,data=scenario()
    original=Field.binary
    ids={}
    def slot(s,plan,r):
        if not ids:ids.update((id(plan.rewards[c.id]),i) for i,c in enumerate(plan.checks))
        i=ids[id(r)]
        indices=[]
        for j in range(len(data[i][3])):
            indices.append(len(s.texts))
            s.texts.append(marker(i,j+1).ljust(TEXT,b"\xff"))
        assert len(s.texts)<=256
        s.emit((marker(i,0)+bytes(indices)).ljust(CODE,b"\0"))
    def reserve(field):
        raw=original(field)
        if any(tag in unpack(raw) for tag in patterns(p)):
            raw+=bytes(2048)
        return raw
    with patch.object(actions,"give",slot),patch.object(Field,"binary",reserve):
        report=build(paths,folder,PROFILE,OPTIONS)
        assert report['hash']==p.seal
    return report

def seal_code(p):
    return b''.join(setb(3,state.SEAL+2+i,v) for i,v in enumerate(bytes.fromhex(p.seal)))

def patterns(p):
    return [b"\xf7PE3",seal_code(p),encode(p.seal,True,False)[:-1]]

def emit(folder,header):
    p,data=scenario()
    seen=set()
    rows=[]
    with Disc(folder/f"Planets-Echoes-{p.seal}.bin") as d:
        for name,e in d.files.items():
            if not name.startswith('/FIELD/') or not name.endswith('.DAT') or e.lba<55266:continue
            raw=unpack(d.read(name))
            if not any(tag in raw for tag in patterns(p)):continue
            for i,(_,_,_,refs,_) in enumerate(data):
                if marker(i,0) not in raw:continue
                assert i not in seen and all(raw.count(marker(i,j))==1 for j in range(len(refs)+1)),(name,i)
                seen.add(i)
            rows.append((e.lba,e.size))
        assert len(seen)==len(data),set(range(len(data)))-seen
        from psx import shops
        from engine.data import AREAS
        from engine.plan import PRICES
        shop=d[shops.PATH]
        vendors=sorted(set(AREAS[k].shop for k in p.routes if AREAS[k].shop is not None))
        raw=d.read(shops.PATH)
        slots=[(shops.START+84*v+4,len(shops.stock(raw,v)[1])) for v in vendors]
        menu=d[title.MENU].lba
        tracker,tracker_size=struct.unpack_from("<II",d.read("SCUS_941.63"),0x39760+9*8)
        print("Fields",len(rows),"rewards",len(data),"tracker",tracker,flush=True)
    def arr(z):return "{"+",".join(map(str,z))+"}"
    groups=sorted({(stage,kind) for stage,kind,*_ in data})
    assert all(len({len(row[3]) for row in data if row[1]==kind})==1 for _,kind in groups)
    with header.open("w") as f:
        print(f'#define SHOP_LBA {shop.lba}\n#define SHOP_LEN {shop.size}\n#define PRICE {shops.PRICE}\n#define MAT_PRICE {shops.MAT}',file=f)
        print('static const unsigned vendors[][2]={'+','.join(map(arr,slots))+'};',file=f)
        print('static const unsigned ranges[][2]={'+','.join(arr(PRICES[k]) for k in ['Free','Cheap','Affordable','Vanilla','Expensive','Extorsion'])+'};',file=f)
        print("static const unsigned char base_digest[]="+arr(bytes.fromhex(json.loads((folder/"disc.json").read_bytes())["sha256"]))+";",file=f)
        print(f'#define MENU_LBA {menu}\n#define TRACKER_LBA {tracker}\n#define TABLE {ledger.DATA}\n#define TRACKER_SIZE {tracker_size}',file=f)
        print(f'#define TITLE_BASE {title.ROOM}\n#define NREWARDS {len(data)}',file=f)
        print('static const unsigned char oldseal[]='+arr(patterns(p)[2])+';',file=f)
        print('static const unsigned char startseal[]='+arr(seal_code(p))+';',file=f)
        print('static const unsigned fields[][2]={'+','.join(map(arr,rows))+'};',file=f)
        print('static const struct reward rewards[]={',file=f)
        for stage,kind,code,refs,texts in data:
            print('{'+str(groups.index((stage,kind)))+','+arr(code)+','+arr(refs)+',{'+','.join(map(arr,texts))+'}},',file=f)
        print('};',file=f)

if __name__=="__main__":
    folder=ROOT/"scenario"
    paths=sorted(Path(".tmp/pristine").glob("ff7-?.bin"))
    if not (folder/"disc.json").is_file():compile_layout(folder,paths)
    emit(folder,ROOT/"profile.h")
    if not (ROOT/"offline.pek").exists():pack(folder,paths,ROOT/"offline.pek")
