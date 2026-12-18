"""Room reachability is independent of the item solver and its check counts."""
import base64
import json
import zlib

import pytest
from engine.catalog import DEFAULTS
from engine.data import AREAS
from engine.dungeons import TRAILS,TRANSIT,COPIES
from engine.logic import checks_for
from engine.plan import generate
from engine.rooms import borders,entry,fields,locations,neighbors,original,title,walk,contact,ship_rooms
from engine.settings import (DIFFICULTIES,LENGTHS,Invalid,envelope,parse_envelope,flags,
                             parse_flags,preset,typed)
from psx.ff7.ff7text import encode
from psx.native import MODULES,ROWS,FIELD_BASE
from psx.paths import links,OUTDOORS

def test_default_and_legacy_tournaments():
    assert original(typed({}))
    for level in DIFFICULTIES:
        for length in LENGTHS:assert original(preset(level,length))
    for mode in ("Original","Compact"):
        settings=typed({"dungeon_layout":mode})
        seed=envelope("Replay",settings)
        assert seed["settings"]["dungeon_layout"]==mode
        assert parse_envelope(seed)==("Replay",settings)
        assert parse_flags(flags(settings))==settings
    del seed["settings"]["dungeon_layout"]
    assert parse_envelope(seed)[1]["dungeon_layout"]=="Compact"
    old={k:seed[k] for k in ("settings","version")}
    token="PE2."+base64.urlsafe_b64encode(zlib.compress(json.dumps(old).encode())).decode().rstrip("=")
    assert parse_flags(token)==settings
    assert generate("Replay").seal!=generate("Replay",settings).seal
    with pytest.raises(Invalid):typed({"dungeon_layout":"Empty"})

@pytest.mark.parametrize("mode",["Original","Compact"])
def test_highwind_cabins(mode):
    p=generate("Crew",{"dungeon_layout":mode})
    ship=ship_rooms(p.o)
    assert set(ship)==({66,72,73,74,76} if mode=="Original" else {72,74})
    assert not set(ship).intersection(locations(p.routes,p.o))
    assert set(links(p,74,None))==set(ship)-{74}
    for room in ship:
        if room!=74:assert links(p,room,None)==[74]

def test_new_rooms_never_become_random_extra_checks():
    def signatures(mode):
        return [(c.id,c.room,c.area,c.kind,c.needs) for c in checks_for(typed({
            "dungeon_layout":mode,"keycards":"Separate","character_gating":True,"key_shops":True,
            "fort_rewards":True,"battle_square":True}))]
    assert signatures("Original")==signatures("Compact")
    short=locations(AREAS,typed({"dungeon_layout":"Compact"}))
    full=locations(AREAS,DEFAULTS)
    assert len(short)==175 and short.items()<=full.items()
    assert full.keys()-short.keys()==set(TRANSIT)
    assert set(COPIES)<=TRANSIT.keys()
    n=len(set(full)|{0,*ship_rooms(DEFAULTS),116,768})
    assert ROWS+8*n<=MODULES["directory"][0]-FIELD_BASE

@pytest.mark.parametrize("mode",["Original","Compact"])
def test_every_room_reachable_both_ways_from_world(mode):
    p=generate("Real entrances",{"dungeon_layout":mode,"entrances":"Decoupled","logic":"Glitch"})
    seen=set()
    for k in p.routes:
        graph=neighbors(k,p.o)
        start=entry(k,p.o)
        assert fields(k,p.o)[0][0]==start
        assert not seen.intersection(graph)
        seen.update(graph)
        assert contact(k,p.o) in graph
        for n,exits in graph.items():
            assert n not in exits and all(n in graph[dest] for dest in exits)
            assert len(set(exits))==len(exits)
            targets=links(p,n,k)
            assert (0 in targets)==(n==start or original(p.o) and n in OUTDOORS)
            assert 0<len(targets)<=12
            labels=[title(dest,p.o) for dest in targets]
            assert len(set(labels))==len(labels)
            assert all(len(encode("☐ "+label,True,False))<=18 for label in labels)
            if n!=start:
                assert walk(k,start,n,p.o)[-1]==n
                assert walk(k,n,start,p.o)[-1]==start

def test_adjacent_regions_keep_their_gates_and_disappear_with_shuffle():
    p=generate("Doorways",{"entrances":"Vanilla"})
    linked=set(borders(p.routes,p.o))
    assert len(linked)==18 and {(300,301),(224,227),(534,546),(695,700)}<=linked
    where=locations(p.routes,p.o)
    for src,dst in linked:
        assert where[src]!=where[dst]
        assert not (src in neighbors(where[dst],p.o) or dst in neighbors(where[src],p.o))
    for settings in ({"entrances":"All"},{"entrances":"Towns"},{"dungeon_layout":"Compact"}):
        alt=generate("Doorways",settings)
        assert not borders(alt.routes,alt.o)
    for settings in ({"exclude":["basement"]},{"exclude":["nibel"]},
                     {"plando":{"entrances":{"basement":"fort","fort":"basement"}}}):
        alt=generate("Doorways",settings)
        assert set(borders(alt.routes,alt.o))==linked-{(300,301)}

def test_marsh_and_sister_ray_are_walkable_side_routes():
    assert walk("mine",348,352,DEFAULTS)==[350,349,352]
    assert walk("junon",402,416,DEFAULTS)==[414,415,413,416]
    assert walk("junon",416,402,DEFAULTS)==[413,415,414,402]
    for mode in ("Original","Compact"):
        settings=typed({"dungeon_layout":mode})
        assert {348,413,414,415,416}.isdisjoint(locations(["kalm","fort"],settings))
        assert (348 in neighbors("mine",settings))==(mode=="Original")

def test_crater_forks_basement_and_entrance_exclusions():
    p=generate("Explore",{"exclude":["tower","mine"],"goals":["heart"]})
    assert not set(locations(p.routes,p.o)).intersection(n for k in ("tower","mine") for t in TRAILS[k] for n in t)
    assert entry("crater",p.o)==744 and contact("crater",p.o)==767
    graph=neighbors("crater",p.o)
    assert set(graph[751])=={749,752,756}
    assert set(graph[756])=={751,757,760}
    assert {755,759,762}<=set(graph[764])
    assert "Basement Key" in p.routes["basement"].needs
    assert 301 not in neighbors("nibel",p.o)
    assert walk("mine",351,352,p.o)==[350,349,352]
    assert len(walk("crater",744,767,p.o))>10
    assert walk("crater",745,767,typed({"dungeon_layout":"Compact"}))==[748,752,761,767]
