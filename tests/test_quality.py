"""Deliberately break valid seeds. A checker that only accepts good seeds is not enough."""
from dataclasses import replace
import json
import os
import pytest
from engine.plan import generate
from engine.quality import verify
from engine.settings import Invalid
from psx.build import package
from psx.safety import reversible

def test_progression_order_cannot_borrow_a_later_pickup():
    plan=generate("Backtracking")
    assert len(plan.spheres)>1
    plan.spheres[0].extend(plan.spheres.pop(1))
    with pytest.raises(Invalid,match="circulaire"):verify(plan)

def test_duplicate_pickup_and_unreachable_return():
    plan=generate("Duplicate")
    plan.spheres[0].append(plan.spheres[0][0])
    with pytest.raises(Invalid,match="répété"):verify(plan)
    plan.spheres[0].pop()
    plan.routes["kalm"]=replace(plan.routes["kalm"],back="lost")
    with pytest.raises(Invalid,match="orpheline"):verify(plan)

def test_broken_report_and_shortcut():
    plan=generate("Empty report",{"goals":["shards"]})
    plan.o["targets"]["shards"]=plan.ceilings["shards"]+1
    with pytest.raises(Invalid,match="impossible"):verify(plan)
    plan.routes["kalm"]=replace(plan.routes["kalm"],shortcut=True)
    with pytest.raises(Invalid,match="raccourci"):verify(plan)

def test_world_cannot_lose_black_materia():
    from engine.logic import reward
    plan=generate("Missing reward",{"goals":["heart"]})
    loc=next(k for k,v in plan.rewards.items() if v.name=="Black Materia")
    plan.rewards[loc]=reward("Potion")
    with pytest.raises(Invalid):verify(plan)

def test_no_one_way_mesh():
    assert reversible(0,[{1},{0,2},{3},{2}])=={0,1}

@pytest.mark.parametrize("flag", ["debug_navigation", "diagnostic"])
def test_no_diagnostic_download(tmp_path, flag):
    (tmp_path/"disc.json").write_text(json.dumps({flag:True}))
    with pytest.raises(ValueError,match="Diagnostic"):package(tmp_path,tmp_path/"bad.zip")
    assert not (tmp_path/"bad.zip").exists()

@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="private US disc required")
def test_physical_safety_is_independent_of_rescue(monkeypatch):
    from psx.disc import Disc
    from psx.layout import Layout
    from psx import world, state
    from psx.safety import audit
    from psx.models import Cast
    from psx.terrain import Terrain
    from psx.vm import bit,jump
    p=generate("Escape",{"goals":["shards"],"race":True,"dungeon_layout":"Compact"})
    with Disc(".tmp/pristine/ff7-3.bin") as disc:
        layout=Layout(disc)
        layout.walking=True
        monkeypatch.setattr(layout,"install",lambda *a,**kw:None)
        t=Terrain(layout,p.routes,p.o)
        cast=Cast(layout)
        songs=[world.theme(layout[335])]
        world.crew(layout,t,p,cast,songs)
        for n,key in t.locations.items():
            idx=[i for i,c in enumerate(p.checks) if c.area==key]
            world.destination(layout,t,p,n,key,idx,cast,songs)
        assert audit(t,p)==dict(fields=177,checks=len(p.checks),progression=True,objectives=1,
                                return_routes=41,rescue=True,physical_exits=True)
        with monkeypatch.context() as m:
            m.setitem(t.doors,330,[r for r in t.doors[330] if r[0]!=335])
            with pytest.raises(ValueError,match="exits|one-way"):audit(t,p)
        for n,token,error in [(335,jump(*t.points[72]),"rescue"),
                              (541,bit(*state.VALIDATED["shards"]),"NPC report"),
                              (335,jump(45,0,0,0,0),"world exit")]:
            with monkeypatch.context() as m:
                scripts=layout[n].scripts
                m.setitem(scripts,(0,0),scripts[0,0].replace(token,bytes(len(token))))
                with pytest.raises(ValueError,match=error):audit(t,p)
        with monkeypatch.context() as m:
            rows=t.doors[335][:]
            a,b=rows[1],rows[2]
            rows[1]=(b[0],*a[1:])
            rows[2]=(a[0],*b[1:])
            m.setitem(t.doors,335,rows)
            with pytest.raises(ValueError,match="absent exit command"):audit(t,p)
        data=layout[335].map.sections[4]
        data[548]^=1
        with pytest.raises(ValueError,match="arrow"):audit(t,p)

@pytest.mark.skipif(os.getenv("PE_RETAIL")!="1",reason="private US disc required")
@pytest.mark.parametrize("entrances",["Decoupled","Vanilla"])
def test_original_passage_corruption_is_rejected(monkeypatch,entrances):
    import struct
    from psx import world,passages
    from psx.disc import Disc
    from psx.layout import Layout
    from psx.models import Cast
    from psx.safety import audit
    from psx.terrain import Terrain
    from psx.vm import jump
    from engine.rooms import locations,ship_rooms
    p=generate("Layers",dict(goals=["shards"],entrances=entrances,keycards="Separate",
        character_gating=True,sephiroth=True,remember_cursor=True))
    with Disc(".tmp/pristine/ff7-3.bin") as disc:
        from psx.outfits import flashback
        l=Layout(disc)
        l.walking=True
        monkeypatch.setattr(l,"install",lambda *args,**kw:None)
        t=Terrain(l,p.routes,p.o)
        cast=Cast(l)
        flashback(cast)
        songs=[world.theme(l[335])]
        world.crew(l,t,p,cast,songs)
        for n,key in t.locations.items():
            idx=[i for i,c in enumerate(p.checks) if c.area==key]
            world.destination(l,t,p,n,key,idx,cast,songs)
        assert audit(t,p)["fields"]==len(locations(p.routes,p.o))+len(ship_rooms(p.o))
        assert "mission" in t.actors[73] and "chocobo" in t.actors[76]
        assert {dest for dest,_,_ in t.doors[74]}=={72,66,73,76}
        if entrances=="Vanilla":
            from psx import state
            from psx.safety import check_room,routed
            world_table=t.world_table(p.routes)
            for wm,room in ((4,350),(5,349),(10,79),(14,458),(15,450),(26,629),(32,348),
                            (44,311),(46,313),(57,626),(58,630),(64,682)):
                assert t.foot_exit(room,t.locations[room])==wm
                for i in (0,1):
                    assert struct.unpack_from("<H",world_table,(2*wm-2+i)*12+6)[0]==room
                if t.entry(t.locations[room])!=room and room in t.floors:
                    door=next(p for p in t.floors[room].rows if p.target==0)
                    x,y,z,tri=door.point
                    assert struct.unpack_from("<hhh",world_table,24*(wm-1))==(x,y,tri)
            for n,dest,key in [(300,301,"Basement Key"),(534,546,"Mythril"),
                               (654,658,"Snowboard"),(654,658,"Glacier Map")]:
                row=next(p for p in t.floors[n].rows if p.target==dest)
                program=l[n].scripts[0,0]
                branch=routed(program,row.index,n)
                bank,idx,b=state.OWN[key]
                pos=len(program)-len(branch)+branch.index(bytes((0x15,bank<<4,idx,b,10)))
                for at,error in ((pos+2,"requirement"),(pos+21,"control")):
                    with monkeypatch.context() as m:
                        damaged=bytearray(program)
                        damaged[at]^=1
                        m.setitem(l[n].scripts,(0,0),bytes(damaged))
                        with pytest.raises(ValueError,match=error):check_room(t,n)
        else:
            from psx.safety import check_room,routed
            from psx.passages import BACK
            assert not any(p.target==301 for p in t.floors[300].rows)
            # A decoupled return must enforce the destination's conditions
            # while the player can still walk away on the original floor.
            tested=0
            for key,route in p.routes.items():
                if route.back in ("Highwind",key) or not p.routes[route.back].needs:continue
                n=t.entry(key)
                i,=[i for i,(dst,_,_) in enumerate(t.doors[n],1) if dst==BACK]
                program=l[n].scripts[0,0]
                pos=len(program)-len(routed(program,i,n))
                for at,error in ((pos+2,"requirement"),(pos+21,"control")):
                    with monkeypatch.context() as m:
                        damaged=bytearray(program)
                        damaged[at]^=1
                        m.setitem(l[n].scripts,(0,0),bytes(damaged))
                        with pytest.raises(ValueError,match=error):check_room(t,n)
                tested+=1
            assert tested
            for route in p.routes.values():
                wm=t.foot.get(route.origin)
                if wm:assert t.foot_exit(t.entry(route.target),route.target)==wm
        floor=t.floors[749]
        lanes=[v for v in floor.rows if v.target==750]
        assert len(lanes)==5 and len({v.arrival() for v in lanes})==5
        for v in lanes:
            assert v.mate.mate is v and v.mate.target==749
        for n in (749,123,317,604,628,665,747,766,728,729,730):
            assert any(p.motion for p in t.floors[n].rows)
        # Sister Ray starts at the top of the escape ladder. The
        # cannon deck cannot be reached directly from the chair.
        chamber=t.floors[402]
        hatch=next(p for p in chamber.rows if p.target==414)
        assert passages.root(chamber.mesh,hatch.point[3])!=chamber.main
        wall=t.floors[414]
        assert len(wall.pages())==5 and sum(p.motion=="ladder" for p in wall.rows)==16
        assert {p.target for p in wall.rows}=={402,414,415}
        assert {p.target for p in t.floors[416].rows}=={413}
        # The train is an actual crossing. Each gap is jumped in both
        # directions and the return to the cab cannot bypass the wagons.
        train=t.floors[729]
        assert len(train.pages())==4
        assert sum(v.target==729 for v in train.rows)==6
        assert len({passages.root(train.mesh,v.point[3]) for v in train.rows if v.target!=729})==2
        cart=l[728]
        assert cart.scripts[10,0].startswith(bytes((0xa1,9)))
        assert b"\xc7\1\x7e\1" in cart.scripts[10,0]
        assert cart.scripts[11,0].startswith(bytes((0xa1,10,0xa0,10)))
        assert l[210].layers[1]==4
        assert l[210].scripts[0,0].startswith(l[210].background())
        assert set(t.floors[233].panels)==set(world.paths.links(p,233,"tower"))
        assert len(t.floors[233].rows)==1
        with monkeypatch.context() as m:
            scripts=l[749].scripts
            a,b=lanes[:2]
            m.setitem(scripts,(0,0),scripts[0,0].replace(jump(*a.arrival()),jump(*b.arrival())))
            with pytest.raises(ValueError,match="absent exit command"):audit(t,p)
        for actor in (1,4,6,l[355].ev.numModels):
            with monkeypatch.context() as m:
                m.setitem(l[355].scripts,(actor,4),b"\0")
                with pytest.raises(ValueError,match="leader movement"):audit(t,p)
        # The bottom of a transfer ladder can be offscreen. The field
        # must finish climbing onto a visible triangle before releasing input.
        from psx.paths import REQUEST
        for n,dest in ((164,167),(166,168),(166,169)):
            step=next(p for p in t.floors[n].rows if p.target==dest)
            assert step.hidden and step.mate.arrival()[3]==step.hidden[3]
            assert step.point[3] in t.meshes[n].view
            with monkeypatch.context() as m:
                scripts=l[n].scripts
                start=passages.arrivals(t.floors[n].rows,REQUEST)
                m.setitem(scripts,(0,0),scripts[0,0].replace(start,bytes(len(start))))
                with pytest.raises(ValueError,match="entrance climb"):audit(t,p)
        raw=l[604].map.sections[4]
        off=struct.unpack_from("<H",raw,740+passages.HEADER.size)[0]
        raw[740+off+4]^=1
        with pytest.raises(ValueError,match="passage record"):audit(t,p)
