"""Private end-to-end test. Only synthetic tests can run on a clean checkout."""
import json,os,zipfile,struct
from pathlib import Path
import pytest
from engine.plan import generate,PRICES
from psx import shops
from psx.build import build,package
from psx.disc import Disc,sha,LIMIT

pytestmark=pytest.mark.skipif(os.getenv('PE_RETAIL')!='1',reason='requires US game supplied privately')
ROOT=Path('.tmp/pristine')

@pytest.mark.parametrize("profile",PRICES)
def test_shop(profile):
    settings=dict(shopsanity=profile,random_shops=True,limited_stock=True,unique_shops=True,
                  healing_shop=True,exclude_ultimates=True,no_summons=True,sell_price="12.5")
    p=generate('Private store',settings)
    with Disc(ROOT/'ff7-1.bin') as d:src=d.read(shops.PATH)
    raw,items=shops.transform(src,p)
    assert len(items)==len({tuple(sorted(v)) for v in items.values()})==18
    assert raw==shops.transform(src,p)[0]
    assert all(len(v)==len(set(v)) for v in items.values())
    assert all(ident not in range(74,91) for v in items.values() for t,ident in v if t)
    assert any((0,0) in v and p.routes[k].open(set(p.party)) for k,v in items.items())
    for pos,n in ((shops.PRICE,320),(shops.MAT,96)):
        if profile=="Vanilla":
            assert src[pos:pos+n*4]==raw[pos:pos+n*4]
        else:
            a,b=PRICES[profile]
            assert all(a<=v<=b for v in struct.unpack_from(f"<{n}I",raw,pos))

def test_generate_and_package(tmp_path):
    progress=[]
    output=tmp_path/"secret"
    source=list(ROOT.glob("ff7-?.bin"))
    o=dict(race=True,spoilers="Full",limited_stock=True,shopsanity="Cheap")
    report=build(source,output,"Jade",o,lambda s,p:progress.append(p))
    assert report["sectors"]<=LIMIT
    assert report["sha256"]==sha(next(output.glob("*.bin")))
    assert report["hash"]==generate("Jade",o).seal
    assert not (output/"seed.json").exists() and not (output/"spoiler.json").exists()
    assert "rewards" not in json.loads((output/"tracker.json").read_text())
    with pytest.raises(FileExistsError):build(source,output,"Jade",o)
    z=tmp_path/"package.zip"
    package(output,z,lambda s,p:progress.append(p))
    assert all(a<=b for a,b in zip(progress,progress[1:]))
    with zipfile.ZipFile(z) as pack:
        assert not pack.testzip()
        assert len([p for p in pack.namelist() if p.endswith(".bin")])==1
        assert set(pack.namelist())=={p.name for p in output.iterdir()}
