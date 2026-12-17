"""Optional integration test. No disc or derived artifacts are checked in."""
import hashlib, os, struct
from pathlib import Path
import pytest
from psx import combat,title
from psx.archive import Kernel,Scenes
from psx.disc import Disc,check_sectors,sha
from psx.merge import identify_inputs,merge,CLIPS,MOVIE_TABLE

@pytest.mark.skipif(os.getenv('PE_RETAIL')!='1',reason='requires three user-supplied US discs')
def test_retail(tmp_path):
    paths=identify_inputs(Path('.tmp/pristine').glob('ff7-?.bin'))
    track=tmp_path/'test.bin'
    assert merge(paths,track)==357495
    with Disc(track,scratch=True) as d:
        assert d.read('SYSTEM.CNF').startswith(b'BOOT = cdrom:\\SCUS_941.63;1')
        table=d.read(MOVIE_TABLE)
        for key,(source,_,index) in CLIPS.items():
            target=next(e for n,e in d.files.items() if n.startswith('/MOVIE/'+key+'.'))
            assert target.lba==struct.unpack_from('<I',table,20*index)[0]
            with Disc(paths[source-1]) as src:
                old=src[target.name]
                assert old.size==target.size
                for i in range(old.n):
                    # Addresses change. All XA subheaders, audio, video and parity stay intact.
                    a=(old.lba+i)*2352
                    b=(target.lba+i)*2352
                    assert src.mm[a+16:a+2352]==d.mm[b+16:b+2352]
        seed=hashlib.sha256(b'RETAIL').hexdigest()
        icons=title.apply(d,seed)
        assert len(icons)==5
        original=Scenes(d.read('BATTLE/SCENE.BIN'))
        combat.apply(d,dict(gil=200,exp=0,drop_rate=50,ap=150,enemy_hp=75,starting_gil=351),seed,[0,1])
        kernel=Kernel(d.read('INIT/KERNEL.BIN'))
        updated=Scenes(d.read('BATTLE/SCENE.BIN'))
        assert list(kernel.parts[2][0xf1c:0xf1c+len(updated.starts)])==updated.starts
        assert kernel.parts[3][0x4a4:0x4a7]==b'\0\x01\xff'
        assert struct.unpack_from('<I',kernel.parts[3],0xb28)[0]==351
        for (_,a,left),(_,b,right) in zip(original.enemies(),updated.enemies(),strict=True):
            assert a==b
            assert struct.unpack_from('<I',right,0xa8)[0]==0
            assert struct.unpack_from('<I',right,0xac)[0]==min(999999,2*struct.unpack_from('<I',left,0xac)[0])
        d.finish()
    assert check_sectors(track)==[]
    assert identify_inputs(paths)==paths

