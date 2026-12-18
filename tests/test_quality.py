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

def test_no_diagnostic_download(tmp_path):
    (tmp_path/"disc.json").write_text(json.dumps({"debug_navigation":True}))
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
