"""Replay private hints from scratch, without the path generator's closure helper."""
from collections import Counter
import pytest

from engine.data import AREAS,HEROES,HUGE,JENOVA,KEYS,PAGODA,RELICS,SUMMONS,VEHICLES,WEAPONS
from engine.goals import GOALS
from engine.logic import grant
from engine.plan import generate
from engine.walkthrough import walkthrough


def replay(plan):
    log=plan.spoiler()
    route=log["playthrough"]
    known=set(plan.party)|set(plan.o["inventory"])
    checks={c.id:c for c in plan.checks}
    picked=set()
    visited={plan.start} if plan.start in plan.routes else set()
    heard=set()
    defeated=set()
    reports=[]
    counts=Counter()
    for i,action in enumerate(route["actions"],1):
        key=action["area"]
        assert action["step"]==i
        assert plan.routes[key].origin==action["entrance"]
        assert set(action["requires"])<=known or action["shortcut"]
        visited.add(key)
        kind=action["action"]
        if kind=="collect":
            entry=action["check"]
            c=checks[entry["id"]]
            assert c.id not in picked and c.area==key and c.room==entry["room"]
            assert set(c.needs)<=known
            picked.add(c.id)
            reward=plan.rewards[c.id]
            assert reward.label()==entry["reward"]
            assert grant(known,reward.name)==action["obtained"]
            counts["checks"]+=1
            counts["shards"]+=reward.name=="Planet Shard"
            counts["materia"]+=reward.kind=="materia"
            for k,v in dict(chests="chest",ground="ground",games="game",bosses="boss",battle="arena",reports="npc").items():
                counts[k]+=c.kind==v
            if c.kind=="boss":
                defeated.add(plan.bosses[c.id])
                counts["reactors"]+=c.guardian in (324,364)
                counts["midgar"]+=c.area=="raid"
                counts["pagoda"]+=c.guardian in PAGODA
            if plan.o["pacifist"]:
                assert c.kind not in ("boss","arena") and "ambush" not in entry
        elif kind=="rumor":
            assert plan.o["rumors"] and key not in heard
            heard.add(key)
        elif kind=="report":
            g=action["goal"]
            assert g in plan.o["goals"] and g not in reports
            reports.append(g)
            assert action["number"]==len(reports)
            assert GOALS[g].area==key and GOALS[g].npc==action["npc"]
            if key=="cosmo":assert action["room"]==541
            counts["rumors"]=len(heard)
            counts["visits"]=len(visited)
            counts["northern"]=sum(AREAS[k].group=="North" for k in visited)
            counts["heart"]=int("Black Materia" in known)
            for name,items in dict(roster=HEROES,vehicles=VEHICLES,summons=SUMMONS,keys=KEYS,
                                   huge=HUGE,relics=RELICS).items():
                counts[name]=len(set(items)&known)
            counts["weapons"]=len(set(WEAPONS)&defeated)
            counts["jenova"]=len(set(JENOVA)&defeated)
            for counter,n in plan.targets(g).items():
                assert counts[counter]>=n,(counter,counts[counter],n)
            assert bool(action["reward"])==(len(reports)==plan.o["required"])
            if action["reward"]=="Black Materia":known.add("Black Materia")
        elif kind=="final":
            assert key=="crater" and "Black Materia" in known
            assert not action["solo"] or "Cloud" in known
        else:assert kind=="visit"
    assert reports==route["goals"] and len(reports)==plan.o["required"]
    finale=plan.o["reward"]=="Black Materia" or "heart" in reports
    assert route["actions"][-1]["action"]==("final" if finale else "report")
    assert [k for k,_ in log["path"]]==[a["check"]["id"] for a in route["actions"] if a["action"]=="collect"]
    assert len(log["turn_in"])==plan.o["required"]
    known=set(plan.party)|set(plan.o["inventory"])
    seen=set()
    for i,s in enumerate(log["sphere_details"]):
        assert i==s["sphere"]
        assert [r["id"] for r in s["checks"]]==plan.spheres[i]
        for q in s["opened"]:
            assert q["area"] not in seen and plan.routes[q["area"]].open(known)
            seen.add(q["area"])
        for entry in s["checks"]:
            assert entry["area"] in seen and set(entry["needs"])<=known
        for entry in s["checks"]:grant(known,plan.rewards[entry["id"]].name)
    return route


@pytest.mark.parametrize("goal",list(GOALS))
def test_witness(goal):
    p=generate("Story "+goal,dict(goals=[goal],entrances="Decoupled",logic="Glitch",progressive_vehicles=True,
                                  character_gating=True,spheres=True,playthrough=True))
    replay(p)

@pytest.mark.parametrize("options",[
    dict(goals=["shards","visits","northern","rumors"],pacifist=True,required=3,targets={"shards":1}),
    dict(goals=["weapons","rumors","roster","keys","reports"],required=2,showdown=True,reward="Black Materia",
         start="Random",fixed_entrances=["farm"],entrances="Regional",boss_box=50,monster_box=50),
    dict(goals=["checks","games","battle"],required=3,all_checks=True,safe=True,piano=True,rocket_code=True,
         key_shops=True,shopsanity="Extorsion",gil=0,progressive_vehicles=True,password=True,dig=True),
    dict(goals=["visits"],targets={"visits":1},start_area="kalm")
])
def test_mixed_witness(options):
    p=generate("Tournament",options|dict(playthrough=True,spheres=True))
    route=replay(p)
    assert route==walkthrough(p)

def test_no_route_updates_in_races():
    p=generate("Hidden",dict(playthrough=True,spheres=True,race=True))
    assert p.spoiler() is None
    with pytest.raises(ValueError):walkthrough(p)


@pytest.mark.parametrize("route,spheres",[(True,False),(False,True),(True,True)])
def test_private_text_exports(route,spheres):
    from engine.walkthrough import texts
    p=generate("Read me",dict(playthrough=route,spheres=spheres,entrances="Decoupled",
        goals=["checks"],all_checks=True,battle_square=True,monster_box=50,boss_box=30,
        key_shops=True,password=True,rocket_code=True,dig=True,safe=True,piano=True))
    logs=dict(texts(p.spoiler()))
    assert ("spheres.txt" in logs)==spheres
    assert ("playthrough.txt" in logs)==route
    for text in logs.values():
        assert p.seal in text and "SPOILERS" in text and "→" in text
        assert "piège" in text and "Résoudre" in text and "stock spécial" in text
        assert "Valider" in text if route and text==logs.get("playthrough.txt") else "SPHÈRE" in text

@pytest.mark.parametrize("start",["Highwind","cosmo","kalm"])
def test_player_instructions_follow_installed_doors(start):
    from engine.rooms import title as title_of,entry
    from engine.walkthrough import readable_route
    from psx.paths import links
    p=generate("Doorways",dict(start_area=start,playthrough=True,entrances="Decoupled",
        fixed_entrances=["cosmo","kalm"],goals=["shards","checks"],required=2,all_checks=True))
    log=p.spoiler()
    text=readable_route(log)
    assert "Take the helm" in text and "Lookout → Star lift → Observatory" in text
    assert "Inspect this room" not in text and "Explore change" not in text
    area=start
    room=72 if area=="Highwind" else entry(area,p.o)
    for step in log["playthrough"]["actions"]:
        for title in step["departure"]:
            room,=[n for n in links(p,room,area) if title_of(n,p.o)==title]
        assert step["fly"]==(step["area"]!=area)
        if step["fly"]:
            assert room in (0,72)
            area=step["area"]
            assert p.routes[area].origin==step["entrance"]
            room=entry(area,p.o)
        for title in step["exits"]:
            room,=[n for n in links(p,room,area) if title_of(n,p.o)==title]
        assert room==step.get("check",step)["room"]
        if step["action"]=="report" and step["goal"]=="shards":assert room==541
