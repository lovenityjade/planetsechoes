"""Optional integration test. No disc or derived artifacts are checked in."""
import hashlib, os, struct
from pathlib import Path
import pytest
from psx import combat,title
from psx.archive import Kernel,Scenes
from psx.disc import Disc,check_sectors,sha
from psx.merge import identify_inputs,merge,CLIPS,MOVIE_TABLE

@pytest.mark.skipif(os.getenv('PE_RETAIL')!='1',reason='private FFVII disc needed')
def test_original_field_gateways():
    """Identify lost side doors even if a second path still reaches the room."""
    from engine.dungeons import COPIES
    from engine.plan import generate
    from engine.rooms import borders,locations,ship_rooms
    from psx.layout import Layout
    from psx.paths import links
    from psx.terrain import Mesh,gates

    p=generate("Passages",dict(entrances="Vanilla",dungeon_layout="Original"))
    where=locations(p.routes,p.o)
    rooms=(*where,*ship_rooms(p.o))
    # The Nibelheim interiors share two versions of the village square.
    # Mideel's shops belong to the town, never to its Weapon Hunt variant.
    def floor(room):
        source=COPIES.get(room,room)
        return {282:284,714:712}.get(source,source)

    routes={(floor(n),floor(m)) for n in rooms for m in links(p,n,where.get(n)) if m>0}
    for x,y in borders(p.routes,p.o):
        routes.update(((floor(x),floor(y)),(floor(y),floor(x))))
    with Disc(".tmp/pristine/ff7-3.bin") as disc:
        layout=Layout(disc)
        sources={COPIES.get(n,n) for n in rooms}
        # The world table and scripted sequences have their own tests.
        retail={(floor(n),floor(dest)) for n in sources
                for _,dest,_ in gates(layout[n]) if dest>=65}
        assert len(where)>=588 and len(retail)>=759
        # The plate panorama and the aerial approach to the raid have
        # no visible floor. Join the wall to the tower on foot and land
        # directly on the first walkable screen of the raid.
        assert not Mesh(layout[225]).view and not Mesh(layout[731]).view
        assert retail-routes=={(224,225),(227,225),(732,731)}
        assert {(224,227),(227,224)}<=routes
        assert 0 in links(p,732,"raid")
    assert all((b,a) in routes for a,b in routes)


@pytest.mark.skipif(os.getenv('PE_RETAIL')!='1',reason='requires three user-supplied US discs')
def test_retail(tmp_path):
    paths=identify_inputs(Path('.tmp/pristine').glob('ff7-?.bin'))
    track=tmp_path/'test.bin'
    assert merge(paths,track)==357495
    with Disc(track,scratch=True) as d:
        assert d.read('SYSTEM.CNF').startswith(b'BOOT = cdrom:\\SCUS_941.63;1')
        # The field loader probes one row of the US font before deciding
        # whether the menu sheet and party portraits need to be restored.
        icons,letters,widths=Kernel(d.read("INIT/WINDOW.BIN")).parts
        assert len(icons)<0x10000 and len(widths)>0
        assert struct.unpack_from("<4H",letters,536)==(896,256,64,252)
        assert sum(struct.unpack_from("<32I",letters,544+44*128))&0xffffffff==0x7cb71700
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
        menu=d.read(title.MENU)
        icons=title.apply(d,seed)
        assert icons==title.icon_numbers(seed)
        patched=d.read(title.MENU)
        image=title.title_texture(menu)
        assert struct.unpack_from('<I4H',image,532)==(len(image)-532,0,0,100,200)
        assert patched[title.TIM:title.TIM+len(image)]==image
        assert len(image)<=0xa000
        assert patched[title.TIM+len(image):title.ROOM]==menu[title.TIM+len(image):title.ROOM]
        with pytest.raises(ValueError,match='title texture'):
            title.title_texture(patched)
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


@pytest.mark.skipif(os.getenv('PE_RETAIL')!='1',reason='private FFVII disc needed')
def test_terrain():
    from engine.data import AREAS
    from engine.plan import generate
    from psx.layout import Layout
    from psx.terrain import Terrain
    from psx.models import Cast,CHEST,ORB,POTION
    from psx.compress import compress,unpack
    from psx.travel import edit_script
    p=generate("Map coverage",{"dungeon_layout":"Compact"})
    with Disc(".tmp/pristine/ff7-3.bin") as d:
        layout=Layout(d)
        terrain=Terrain(layout,p.routes,p.o)
        assert len(terrain.meshes)==sum(len(a.rooms) for a in AREAS.values())==175
        for i,mesh in terrain.meshes.items():
            mim=unpack(d.read("FIELD/"+layout[i].name+".MIM"))
            assert len(mim)<=0x1b0000-0x128000
            r,x,y,t,face=terrain.points[i]
            assert i==r and 0<=face<=255 and t in mesh.components
            assert mesh.area[t]>0
            dest=mesh.target((x,y,t,face),[(x,y)],layout[i].ev.scale)
            assert dest[2] in mesh.components[t]
        assert len(terrain.world_table(p.routes))==1536
        refs=[(438,i) for i in range(9)]+[CHEST,ORB,POTION,(541,8)]
        data,models=Cast(layout).compose(refs,512)
        assert len(data)==4+8*len(refs)
        raw=unpack(models)
        assert len(raw)==int.from_bytes(raw[:4],'little')
        for j in "0123456789A":
            for tag in ("","S"):
                src=d.read(f"WORLD/WM{j}{tag}.TXZ")
                raw=unpack(src)
                start,end=struct.unpack_from("<II",raw,20)
                edit_script(raw,start+4,end-start-4,p.o)
                from psx.approach import inject
                inject(raw,start+4,end-start-4,b"")
                ev=dict(struct.iter_unpack("<HH",raw[start+4:start+1028]))
                step=start+1028+2*ev[0x4302]
                assert struct.unpack_from("<HH",raw,step+18)==(0x30d,0x203)
                assert len(compress(raw))<=len(src)
        wm=bytearray(d.read("WORLD/WM0.EV"))
        inject(wm,0,len(wm),b"")
        ev=dict(struct.iter_unpack("<HH",wm[:1024]))
        assert struct.unpack_from("<HH",wm,1024+2*ev[0x4302]+26)==(0x30d,0x203)



@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="private US discs")
def test_guarantees_and_zero_rate():
    from engine.data import BOSSES
    from psx.combat import RARE
    with Disc(identify_inputs(Path(".tmp/pristine").glob("ff7-?.bin"))[0]) as d:
        scenes=Scenes(d.read("BATTLE/SCENE.BIN"))
    combat.edit_enemies(scenes,dict(drop_rate=0,steals=True,rare_steal=100,
            steal_rate="Guaranteed",boss_rewards="Guaranteed"),"test",BOSSES)
    bosses=combat.enemy_ids(scenes,BOSSES)
    found=set()
    for _,n,e in scenes.enemies():
        for j,rate in enumerate(e[136:140]):
            item=struct.unpack_from("<H",e,140+j*2)[0]
            if rate==255 or item==65535:continue
            if rate>=128:
                assert rate==191 and item in RARE
            else:
                assert n in bosses and rate==63
                found.add(n)
    assert found==bosses



@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="requires US disc data")
def test_skill_and_summon_distribution():
    from engine.plan import generate
    from engine.data import BATTLE_LOBBY
    from psx.study import mappings
    p=generate("study",dict(enemy_skills=True,skill_locations=True,
                            summons=True,banned_materia=["Shiva"]))
    with Disc(identify_inputs(Path(".tmp/pristine").glob("ff7-?.bin"))[0]) as d:
        scenes=Scenes(d.read("BATTLE/SCENE.BIN"))
        kernel=Kernel(d.read("INIT/KERNEL.BIN"))
    data=mappings(p,scenes)
    training=[n for n in BATTLE_LOBBY if n not in (313,374)]
    subjects=combat.enemy_ids(scenes,training)
    assert {data[k] for k in subjects}==set(range(72,96))
    assert set(data[384:])==set(range(72,96))
    assert "Enemy Skill" in [x.name for x in p.rewards.values()]
    before=kernel.parts[8][74*20+14:90*20:20]
    combat.edit_equipment(kernel,p.o,p.digest)
    after=kernel.parts[8][74*20+14:90*20:20]
    assert sorted(before)==sorted(after) and before!=after and before[1]==after[1]



@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="requires the user's game")
def test_costumes_and_weapons():
    from psx.outfits import COSTUMES, costume, dress
    from psx.mesh import Skeleton
    from psx.layout import Layout
    from psx.compress import unpack
    from psx.models import Source,u32
    from psx.equipment import EXTRA,chair,edit
    from psx.ff7.ff7text import decodeField
    from engine.settings import typed
    with Disc(identify_inputs(Path(".tmp/pristine").glob("ff7-?.bin"))[0]) as d:
        layout=Layout(d)
        scene=Source(layout,209)
        for name,(index,_) in COSTUMES.items():
            model=scene.models[index]
            field=unpack(costume(unpack(d.read(f"FIELD/{name}.BCX")),scene,model))
            h=u32(field,4)
            assert u32(field,0)==len(field)<=0x4000
            assert field[h+2:h+5]==bytes((model.header[23],model.header[35],3))
            assert u32(field,h+28)==0x80000000+h+36
        for name in (*COSTUMES,"HICLOUD"):
            source=d.read(f"ENEMY6/{name}.LZS")
            sk=Skeleton(source)
            original=unpack(source)
            assert unpack(sk.encode())==original
            dress(sk,scene,"CLOUD" if name=="HICLOUD" else name)
            result=sk.encode()
            assert len(result)<=len(source)
            fresh=Skeleton(result)
            assert fresh.data[fresh.hi:]==original[sk.hi:]
            assert fresh.data[sk.lo:sk.hi]!=original[sk.lo:sk.hi]
            if name=="EARITH":
                n=u32(sk.data,0)
                assert u32(sk.data,4*(n-5))-u32(sk.data,4*(n-6))>=len(chair())
        kernel=Kernel(d.read("INIT/KERNEL.BIN"))
        saved=kernel.parts[5][-88:-44]
        edit(kernel,typed(dict(chair=True,excalibur=True,sephiroth=True)))
        assert kernel.parts[5][-88:-44]==saved
        for name,item in EXTRA.items():
            table=kernel.parts[20]
            pos=struct.unpack_from("<H",table,(item-128)*2)[0]
            assert decodeField(table[pos:])==name


@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="requires a user-supplied US kernel")
def test_unequipped_heroes():
    from psx.equipment import reserved,bare_start
    from psx.party import START_WEAPONS,initial
    from psx.battle import loot_table
    from engine.plan import generate
    p=generate("No gear",{"starting_equipment":"None","materia_slots":True})
    with Disc(".tmp/pristine/ff7-1.bin") as d:
        k=Kernel(d.read("INIT/KERNEL.BIN"))
    combat.edit_equipment(k,p.o,p.digest)
    bare_start(k,p.o)
    initial(k,p)
    for i,w in enumerate(START_WEAPONS):
        rec=k.parts[3][132*i:132*(i+1)]
        assert rec[28:31]==bytes([w,0,255])
        assert rec[64:128]==b"\xff"*64
        assert not k.parts[5][44*w+4]
        assert not any(k.parts[5][44*w+28:44*w+36])
    assert not any(k.parts[6][2:6])
    n,m,*items=struct.unpack("<512H",loot_table(p.o))
    assert not set(items[:n+m])&reserved(p.o)

@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="requires North American scene data")
@pytest.mark.parametrize("mode,restricted,diamond,ruby",[
    ("Location",{},True,True),("Player",{},True,True),("Hybrid",{},True,True),
    ("Vanilla",{},False,False),("Vanilla",{"permadeath":True},False,True),
    ("Vanilla",{"no_materia":True},True,True)])
def test_early_guardian_scripts(mode,restricted,diamond,ruby):
    from psx.guards import adjust
    with Disc(Path(".tmp/pristine/ff7-1.bin")) as d:
        scenes=Scenes(d.read("BATTLE/SCENE.BIN"))
    previous=[bytes(b) for b in scenes.entries]
    adjust(scenes,dict(scaling=mode,**restricted))
    changed={i for i,b in enumerate(scenes.entries) if previous[i]!=b}
    assert changed=={71,103,115,120,195}|({245} if ruby else set())
    for formation,actor,attack in ((412,0,0x15c),(480,0,0x142),(780,1,0x2ee),(780,2,0x2ea)):
        def read_turn(data):
            base=0xe80+struct.unpack_from("<H",data,0xe80+2*actor)[0]
            return data[base+struct.unpack_from("<H",data,base+2)[0]:]
        old=read_turn(previous[formation//4])
        turn=read_turn(scenes.entries[formation//4])
        assert turn[0]==0x72
        offset=struct.unpack_from("<H",turn,1)[0]
        assert turn[offset:offset+3]==bytes.fromhex("02a020")
        assert turn[offset+14]==0x70
        resume=struct.unpack_from("<H",turn,offset+15)[0]
        assert turn[resume-5:resume]==b"\x61"+struct.pack("<H",attack)+b"\x92\x73"
        assert turn[resume:resume+6]==old[:3]+b"\x72\x03\x00"
        assert turn[3:offset]==old[3:offset]
    for n in (287,460,461):
        b=scenes.entries[n//4]
        assert struct.unpack_from("<H",b,0x120+96*(n%4))[0]==1
    c=scenes.entries[71]
    actor=0xe80+struct.unpack_from("<H",c,0xe84)[0]
    assert c[actor+32]==c[actor+355+16]==0x73
    assert c[actor+97:actor+100]==b"\x72\xc9\x00"
    b=scenes.entries[245]
    assert len(b)==0x1e80
    d,r,empty=struct.unpack_from("<HHH",b,0xe80)
    assert r==542+36*diamond and empty==0xffff
    pre=0xe80+d+419
    if diamond:
        cmd=b[pre+0x3f:pre+0x3f+35]
        from psx.ff7.ff7text import decodeKernel
        from psx.archive import Kernel
        with Disc(Path(".tmp/pristine/ff7-1.bin")) as disc:
            labels=Kernel(disc.read("INIT/KERNEL.BIN")).parts[17]
        assert [decodeKernel(labels[struct.unpack_from("<H",labels,2*i)[0]:])
                for i in cmd[4::7]]==["Attack","Slash-All","2x-Cut","Flash","4x-Cut"]
        for i in range(0,len(cmd),7):
            assert cmd[i:i+4]==bytes.fromhex("01002060") and cmd[i+5:i+7]==b"\x40\x51"
        assert b[pre+0x97]==0x73
        for branch in (0x69,0x8e):
            assert b[pre+branch:pre+branch+3]==bytes.fromhex("709700")
    else:assert b[pre+0x74]==0x73
    data=b[0xe80+r:]
    assert [data[i+5] for i in (0x6b3,0x709,0x813)]==([3,4,3] if ruby else [1,2,1])
    assert data[0x71c:0x720]==previous[245][0xe80+542+0x71c:0xe80+542+0x720]


@pytest.mark.skipif(os.getenv('PE_RETAIL')!='1',reason='requires three user-supplied US discs')
def test_progressive_armory_and_inventory():
    from engine.data import HEROES,ALL_ITEMS
    from psx.equipment import progression,WEAPON_KITS,EXTRA
    from psx.party import START_WEAPONS
    from psx.ff7.ff7text import decodeKernel
    with Disc(".tmp/pristine/ff7-1.bin") as disc:
        k=Kernel(disc.read("INIT/KERNEL.BIN"))
    for label,n in ALL_ITEMS.items():
        part,start=next((p,b) for p,b in ((22,288),(21,256),(20,128),(19,0)) if n>=b)
        table=k.parts[part]
        pos=struct.unpack_from("<H",table,2*(n-start))[0]
        retail=decodeKernel(bytes(table[pos:table.index(255,pos)+1])).strip()
        assert retail.casefold()=={"Tough Ring":"Touph Ring"}.get(label,label).casefold()
    w=k.parts[5]
    for h,series in enumerate(zip(START_WEAPONS,*WEAPON_KITS,strict=True)):
        now=w[44*series[0]+4]
        for i in series[1:]:
            assert i not in EXTRA.values()
            offset=(i-128)*44
            assert struct.unpack_from("<H",w,offset+14)[0]&(1<<h)
            assert w[offset+4]>now
            now=w[offset+4]
    for index,name in enumerate(HEROES):
        solo=progression({"excluded_characters":[x for x in HEROES if x!=name]})
        assert [solo[i][1] for i in (5,8,11)]==[(t[index],) for t in WEAPON_KITS]
        assert all(ids and all(n in ALL_ITEMS.values() for n in ids) for _,ids in solo)


@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="requires private US discs")
def test_overworld_weights_scaling_and_special_slots():
    from engine.data import BATTLE_LOBBY
    from engine.plan import generate
    from psx.layout import Overlay,WORLD
    from psx.travel import random_battles,OVERWORLD_TABLE
    with Disc(".tmp/pristine/ff7-1.bin") as d:
        src=Overlay(d,WORLD).data
        scenes=Scenes(d.read("BATTLE/SCENE.BIN"))
    def make(**settings):
        buf=src.copy()
        random_battles(buf,generate("Planet",settings),scenes)
        return buf
    easy=make(frequency=50)
    blind=make(frequency=0)
    chaos=make(enemizer=True,frequency=400)
    assert chaos==make(enemizer=True,frequency=400)
    tons=make(tonberries=True)
    levels=set()
    for at in range(OVERWORLD_TABLE,OVERWORLD_TABLE+2048,32):
        assert blind[at]==0
        if not src[at]:
            assert chaos[at:at+32]==src[at:at+32]
            continue
        assert easy[at+1]==min(255,src[at+1]*2)
        assert easy[at+2:at+32]==src[at+2:at+32]
        assert chaos[at+1]==max(1,round(src[at+1]/4))
        assert chaos[at+22:at+30]==tons[at+22:at+30]==src[at+22:at+30]
        for i in range(at+2,at+22,2):
            a,b,c=(struct.unpack_from("<H",data,i)[0] for data in (src,chaos,tons))
            assert a>>10==b>>10==c>>10
            if a>>10:
                assert b&1023 in BATTLE_LOBBY
                assert c&1023==738
            else:assert a==b==c
        assert 1<=chaos[at+30]==tons[at+30]<=99
        levels.add(chaos[at+30])
    assert len(levels)>=10

@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="private US disc")
def test_large_map_patch_is_optional_and_preserves_small_map():
    from psx.layout import Overlay,WORLD
    from psx import chart
    from engine.plan import generate
    from psx.ff7.ff7text import decodeField
    with Disc(".tmp/pristine/ff7-3.bin") as d:
        original=Overlay(d,WORLD).data
        raw=original.copy()
        chart.apply(d,raw,generate("Atlas",dict(map_tracker=False,minimap=True)))
        assert raw==original
        chart.apply(d,raw,generate("Atlas",dict(map_tracker=True,minimap=False)))
        assert raw[:chart.HOOK]==original[:chart.HOOK]
        assert raw[chart.HOOK+20:chart.MESSAGES]==original[chart.HOOK+20:chart.MESSAGES]
        assert raw[chart.TABLE:]==original[chart.TABLE:]
        assert len(raw)==len(original)
        for i in range(62):
            loc=chart.MESSAGES+struct.unpack_from("<H",raw,chart.MESSAGES+2+2*i)[0]
            assert chart.MESSAGES+126<=loc<chart.MODULES["chart"][0]-0x800a0000
            if i<49:assert decodeField(raw[loc:])==decodeField(original[loc:])
        assert struct.unpack_from("<H",raw,chart.INDEX)[0]>20

@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="private FFVII disc needed")
def test_physical_highwind_approaches():
    from engine.data import AREAS
    from engine.plan import generate
    from psx import approach
    from psx.terrain import Terrain
    from psx.layout import Layout
    from psx.ff7.ff7text import encode
    p=generate("Landmarks")
    with Disc(".tmp/pristine/ff7-3.bin") as d:
        t=Terrain(Layout(d),p.routes,p.o)
        assert d.read("WORLD/FIELD.TBL")[-12:]==bytes(12)
        raw=approach.data(d,p,t)[approach.MODULES["approach"][1]:]
        assert raw[0]==len(AREAS)==41
        locations=set()
        for i,r in enumerate(p.routes.values()):
            x,z,text,face,u,v,tri,room=struct.unpack_from("<4H2h2H",raw,4+i*16)
            assert 0<x<36*1024 and 0<z<28*1024
            assert all((x-dx)**2+(z-dz)**2>250**2 for dx,dz in locations)
            locations.add((x,z))
            assert raw[text:].startswith(encode("☐  "+AREAS[r.origin].name,True,False))
            assert (room,u,v,tri,face)==t.points[t.entry(r.target)]
