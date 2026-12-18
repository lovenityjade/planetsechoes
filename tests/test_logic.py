import json
import pytest
from engine.data import AREAS,KEYS,VEHICLES,HEROES
from engine.settings import (VERSION,DIFFICULTIES,LENGTHS,Invalid,flags,parse_flags,
    preset,envelope,parse_envelope,resolve)
from engine.goals import GOALS
from engine.logic import grant,status
from engine.plan import generate

def prove(plan):
    known=set(plan.party)|set(plan.o["inventory"])
    checked=set()
    rows={c.id:c for c in plan.checks}
    for sphere in plan.spheres:
        for loc in sphere:
            assert loc not in checked
            c=rows[loc]
            assert status(c,plan.routes,known,checked)!="locked"
        checked.update(sphere)
        for loc in sphere:grant(known,plan.rewards[loc].name)
    assert all(r.open(known) for r in plan.routes.values())
    assert checked==set(rows) or plan.o["pacifist"]
    assert set(plan.rewards)==set(rows)
    assert set(plan.routes)=={r.origin for r in plan.routes.values()}
    assert sum(r.name=="Black Materia" for r in plan.rewards.values())==int(plan.o["reward"]!="Black Materia")
    for g in plan.o["goals"]:
        for k,n in plan.targets(g).items():assert plan.ceilings[k]>=n

@pytest.mark.parametrize("level",DIFFICULTIES)
@pytest.mark.parametrize("length",LENGTHS)
def test_presets(level,length):
    o=preset(level,length)
    assert o["random_shops"] is True
    assert parse_flags(flags(dict(o,random_shops=False)))["random_shops"] is False
    assert parse_flags(flags(o))==o
    seed,options=parse_envelope(json.loads(json.dumps(envelope("Tournoi 17",o))))
    p=generate(seed,options)
    assert p==generate("Tournoi 17",o)
    prove(p)

@pytest.mark.parametrize("length",LENGTHS)
def test_beginner_keeps_instant_materia_with_hybrid_bosses(length):
    o=preset("Débutant",length)
    assert (o["scaling"],o["scale_bias"],o["boss_hp"])==("Hybrid",5,100)
    assert (o["materia_level"],o["equipment"],o["bossmizer"])==("Instant","Unrestricted",False)
    assert o["starting_level"]==16 and o["start_count"]==3
    assert preset("Facile",length)["scaling"]=="Location"

def test_pre_balance_beginner_export_keeps_original_placements_and_card_id():
    old=preset("Débutant","Sprint")|dict(scaling="Location",scale_bias=0,boss_hp=50,dungeon_layout="Compact",random_shops=False)
    saved=envelope("Highwind 1",old)
    del saved["settings"]["dungeon_layout"]
    assert "scaling" not in saved["settings"] and "scale_bias" not in saved["settings"]
    p=generate(*parse_envelope(saved))
    assert p.seal=="803DEE65"
    assert p.o==parse_flags(flags(old))
    assert generate("Highwind 1",preset("Débutant","Sprint")).seal!=p.seal

@pytest.mark.parametrize("g",list(GOALS))
def test_single_objectives(g):
    p=generate("Jade",{"goals":[g]})
    prove(p)
    if g!="heart":prove(generate("Jade",{"goals":[g],"reward":"Black Materia"}))

@pytest.mark.parametrize("cfg",[
    {"permadeath":True,"character_gating":True},
    {"progressive_materia":True,"materia_level":"Never Level"},
    {"goals":["heart","bosses"]},{"goals":["heart"],"random_goals":True},
    {"no_shops":True,"key_shops":True},{"showdown":True,"reward":"Black Materia","excluded_characters":["Cloud"]},
    {"boss_box":41,"monster_box":60},{"goals":["games"],"minigames":"None"},
    {"party_size":1,"start_count":2},{"frequency":True},{"unknown":True},
    {"goals":["shards"],"exclude":["cosmo"]},{"start":"Cloud","excluded_characters":["Cloud"]},
    {"plando":{"items":{"temple.ground.600":"Keystone"}}},
    {"mystery":True,"weights":{"race":{"true":1}}},
    {"inventory":{"Potion":100}},{"goals":["visits"],"targets":{"visits":42}},
    {"start_area":"altar"},{"targets":{"shards":0}},{"required":3},
])
def test_invalid(cfg):
    with pytest.raises(Invalid):generate("negative",cfg)

@pytest.mark.parametrize("mode",["Vanilla","Towns","Dungeons","Regional","By type","All","Decoupled"])
def test_entrances(mode):
    for i in range(4):
        p=generate("Map "+str(i),{"entrances":mode,"logic":"Glitch","keycards":"Separate","character_gating":True,
                                 "progressive_vehicles":True,"random_start":True,"recruitment":"Chests",
                                 "restricted_characters":["Yuffie","Vincent"]})
        assert p.routes["crater"].origin=="crater"
        prove(p)
        assert any(x.shortcut for x in p.routes.values())

def test_race():
    common={"sephiroth":True,"turks":True,"spoilers":"Full","playthrough":True,"spheres":True}
    p=generate("abc",common)
    q=generate("abc",common|{"race":True,"palettes":True,"cosmetic_seed":"cosmetic"})
    assert (p.seal,p.rewards,p.bosses)==(q.seal,q.rewards,q.bosses)
    assert q.spoiler() is None
    manifest=json.dumps(q.manifest())
    assert all(secret not in manifest for secret in q.secrets)
    assert "placements" not in manifest
    assert "secrets" in p.spoiler()
    r=generate("abc",common|{"spoilers":"Partial","reveal":10,"spheres":False,"playthrough":False})
    assert 1<len(r.spoiler()["placements"])<len(r.checks)

def test_mystery():
    o={"mystery":True,"weights":{"exp":{"200":1,"500":0},"bossmizer":{"false":3}},
       "goals":["visits","roster","shards","bosses"],"random_goals":True,"goal_count":3,"required":2}
    p=generate("Weighted",o)
    assert p.o["exp"]==200 and not p.o["bossmizer"] and len(p.o["goals"])==3
    assert p.o==generate("Weighted",parse_flags(flags(o))).o

def test_disabled_locations_and_plando():
    p=generate("try",{"exclude":["dachao"],"minigames":"None","exclude_checks":["farm.ground.343"],
                      "plando":{"items":{"cosmo.ground.525":"Ultima Weapon"},"bosses":{"reactor.boss.324":"Rufus"},
                                "characters":{"kalm.chest.330":"Yuffie"},"entrances":{"farm":"basement"}}})
    assert p.rewards["cosmo.ground.525"].name=="Ultima Weapon"
    assert p.routes["basement"].origin=="farm"
    assert p.bosses["reactor.boss.324"]==464
    assert "farm.ground.343" not in p.rewards
    assert not any(c.area=="dachao" or c.kind=="game" for c in p.checks)
    prove(p)

def test_all_goals_and_pacifist():
    p=generate("all",{"goals":[g for g in GOALS if g!="heart"],"required":24,"all_checks":True,"minigames":"Required"})
    prove(p)
    assert p.targets("checks")=={"checks":len(p.checks)}
    p=generate("walk",{"pacifist":True,"goals":["shards","roster"],"required":2})
    assert not p.traps
    prove(p)


def test_qualification_covers_every_control():
    from psx.qualify import tests as cases,coverage
    all_cases=list(cases("Planet 7",True,True))
    report=coverage(o for _,o in all_cases)
    assert not report["missing"] and not report["missing_choices"]
    for _,options in all_cases:prove(generate("Planet 7",options))


def test_boss_traps_use_local_reference():
    from psx.actions import encounter_reference
    from engine.data import WEAPONS
    p=generate("Kalm",dict(monster_box=0,boss_box=100))
    for c in p.checks:
        if c.guardian:assert c.guardian==encounter_reference(c)
        if c.id not in p.traps:continue
        assert encounter_reference(c) not in WEAPONS
        if c.area=="kalm":assert encounter_reference(c)==324
        if c.area=="reactor":assert encounter_reference(c)==324
        if c.area=="junon":assert encounter_reference(c)==480

def test_restricted_characters_cannot_be_bought_early_even_with_plando():
    settings={"character_shops":True,"restricted_characters":["Vincent","Yuffie"]}
    with pytest.raises(Invalid,match="incompatible"):
        generate("kalm",settings|{"plando":{"characters":{"kalm.shop.0":"Vincent"}}})
    for i in range(24):
        p=generate(f"advanced {i}",settings|{"duplicates":"Recruit copies"})
        prove(p)
        assert sum(r.name in HEROES for r in p.rewards.values())==11
        for c in p.checks:
            if p.rewards[c.id].name in settings["restricted_characters"]:
                assert AREAS[c.area].level>=3
        assert p.ceilings["roster"]==9

@pytest.mark.parametrize("cards,reward,maximum",[
    ("Separate","Victory",20),("Separate","Black Materia",19),
    ("Grouped","Victory",16),("Grouped","Black Materia",15),
])
def test_full_key_quota_without_the_huge_materia_goal(cards,reward,maximum):
    from engine.data import HUGE
    options=dict(goals=["keys"],targets={"keys":maximum},inventory={"Huge Red":1,"Keystone":1},
                 reward=reward,keycards=cards,progressive_vehicles=True)
    p=generate("All badges",options)
    prove(p)
    assert p.ceilings["keys"]==maximum
    rewards=[r.name for r in p.rewards.values()]
    assert not set(rewards)&set(options["inventory"])
    assert sum(k in HUGE for k in rewards)==3
    if maximum<20:
        with pytest.raises(Invalid,match="Maximum"):
            generate("Too many",options|dict(targets={"keys":maximum+1}))

def test_autosave_defaults_and_early_tournament_replay():
    from engine.settings import envelope,parse_envelope
    assert generate("Default").o["auto_save"]
    assert not generate("Iron",{"ironman":True}).o["auto_save"]
    assert not generate("No saves",{"no_saving":True}).o["auto_save"]
    for enabled in (True,False):
        cfg={"auto_save":enabled}
        doc=envelope("Replay",cfg)
        assert doc["settings"]["auto_save"] is enabled
        assert parse_flags(flags(cfg))["auto_save"] is enabled
        assert generate(*parse_envelope(doc)).seal==generate("Replay",cfg).seal
    old=envelope("Replay",{})
    del old["settings"]["auto_save"]
    assert generate(*parse_envelope(old)).seal==generate("Replay",{"auto_save":False}).seal
