"""The same graph is used to generate the world, field conditions and companion manifest."""
from dataclasses import dataclass,asdict
from .data import *
from .rooms import original,title
from .settings import active_areas, require, stream

@dataclass(frozen=True)
class Check:
    id:str
    area:str
    room:int
    kind:str
    label:str
    needs:tuple=()
    guardian:int=0
    origin:str=""
    hidden:bool=False

@dataclass(frozen=True)
class Route:
    origin:str
    target:str
    needs:tuple
    trick:str=""
    shortcut:bool=False
    back:str="Highwind"

    def open(self,owned):
        return self.shortcut or all(k in owned for k in self.needs)

@dataclass(frozen=True)
class Reward:
    name:str
    kind:str
    qty:int=1

    def label(self):
        if self.kind=="gil":return str(self.qty)+" gil"
        return (str(self.qty)+"x " if self.qty>1 else "")+self.name

def reward(name,qty=1):
    if name in KEYS or name in VEHICLES or name in RELICS or name in ("Vehicle","Planet Shard","Silver Feather","Figurine"):kind="key"
    elif name in HEROES or name in SUPPORTS:kind="hero"
    elif name in ALL_ITEMS or name in ("Chair","Dis Pair","Excalibur","Progressive Gear"):kind="item"
    elif name in MATERIA:kind="materia"
    elif name=="Gil":kind="gil"
    elif name=="Empty":kind="empty"
    else:raise ValueError("Récompense inconnue.")
    return Reward(name,kind,qty)

def requirements(area,options):
    keys=AREAS[area].needs
    if options["keycards"]=="Grouped":keys=tuple("Keycard 60" if k in CARDS else k for k in keys)
    return keys

def route_map(o,seed):
    areas=active_areas(o)
    shuffle=o["entrances"]
    fixed=set(o["fixed_entrances"])
    if o["keep_final"]:fixed.add("crater")
    mapping=dict(o["plando"].get("entrances",{}))
    require(set(mapping)<=set(areas) and set(mapping.values())<=set(areas),"Entrée plando absente.")
    require(len(mapping)==len(set(mapping.values())),"Deux entrées plando visent la même destination.")
    require(not fixed.intersection(set(mapping)|set(mapping.values())),"Une entrée plando est fixée.")
    for k in areas:
        if k in fixed:mapping[k]=k
    pools={}
    def pool(k):
        a=AREAS[k]
        town=a.shop is not None
        if shuffle=="Vanilla":return "all"
        if shuffle=="Towns" and not town or shuffle=="Dungeons" and town:return "fixed-"+k
        if shuffle=="Regional":return a.group
        if shuffle=="By type" and not o["mix_groups"]:return "town" if town else "dungeon"
        return "all"
    for k in areas:pools.setdefault(pool(k),[]).append(k)
    if shuffle=="Vanilla":
        # Complete explicit permutations without changing unrelated routes.
        for k in areas:
            if k not in mapping and k not in mapping.values():mapping[k]=k
    for name,group in pools.items():
        slots=[k for k in group if k not in mapping]
        remain=[k for k in group if k not in mapping.values()]
        require(len(slots)==len(remain),"Les entrées du plando ne respectent pas les groupes du mélange.")
        stream(seed,"route/"+name).shuffle(remain)
        mapping.update(zip(slots,remain,strict=True))
    if shuffle!="Vanilla" and o["safe_start"] and not any(not AREAS[k].needs and AREAS[mapping[k]].level==1 for k in areas):
        options=[k for k in areas if k not in fixed and k not in o["plando"].get("entrances",{})]
        swaps=[(x,y) for x in options for y in options if not AREAS[x].needs and AREAS[mapping[y]].level==1 and pool(x)==pool(y)]
        require(swaps,"Aucune destination de départ sûre dans ces groupes.")
        x,y=stream(seed,"safe").choice(swaps)
        mapping[x],mapping[y]=mapping[y],mapping[x]
    backs=list(areas)
    if shuffle=="Decoupled":
        free=[k for k in areas if k not in fixed]
        targets=list(free)
        stream(seed,"backs").shuffle(targets)
        reverse=dict(zip(free,targets))
        backs=[reverse.get(k,k) for k in areas]
    result={}
    for i,k in enumerate(areas):
        trick=AREAS[k].glitch
        allowed=bool(trick and o["logic"]=="Glitch" and trick in o["tricks"])
        result[mapping[k]]=Route(k,mapping[k],requirements(k,o),trick,allowed,backs[i] if shuffle=="Decoupled" else "Highwind")
    return result

PUZZLES={"safe":("nibel",299,"Safe"),"piano":("nibel",287,"Piano"),
         "password":("tower",238,"Password"),"rocket_code":("rocket",564,"Launch code"),
         "dig":("bone",617,"Excavation")}
GAMES={"Bike":0,"Chocobo Race":1,"Fort Condor":3,"Submarine":4,"Speed Square":5,"Snowboard":6}
def checks_for(o,*,unfiltered=False):
    checks=[]
    def add(kind,n,room,label,**kwargs):
        checks.append(Check(f"{key}.{kind}.{n}",key,room,kind,label,**kwargs))
    for key in active_areas(o):
        a=AREAS[key]
        for i,(room,text) in enumerate(a.rooms):
            # Alternate the visible treasure model and the pickup type.
            kind="chest" if i%2 else "ground"
            extra=()
            if key=="tower" and o["keycards"]=="Separate" and i>1:extra=(CARDS[min(i-1,4)],)
            if o["character_gating"] and i==2 and a.recruit and a.recruit not in o["excluded_characters"]:
                extra=extra+(a.recruit,)
            add(kind,TREASURE_IDS.get(room,room),room,title(room,o) if original(o) else text,needs=extra)
        add("npc",0,a.entry,"Help "+a.npc)
        for i,n in enumerate(a.bosses):
            # Logical boss slot follows the local room. A shuffled boss retains its own identity.
            room=a.rooms[min(len(a.rooms)-1,max(0,len(a.rooms)-len(a.bosses)+i))][0]
            if key=="pagoda":room=586
            if n in WEAPONS:
                room=a.rooms[{287:3,980:0,982:1,984:2}[n]][0]
            add("boss",n,room,"Guardian "+str(i+1) if len(a.bosses)>1 else "Guardian",guardian=n)
        if a.recruit and o["recruitment"]!="Chests" and (o["random_characters"] or a.recruit not in o["excluded_characters"]):
            add("recruit",0,a.entry,"Rendezvous",origin=a.recruit)
        if a.shop is not None and not o["no_shops"] and (o["key_shops"] or o["character_shops"]):
            add("shop",0,a.entry,"Special stock")
        if a.game and o["minigames"]!="None":
            games=[a.game] if a.game!="Gold Saucer" else ["Chocobo Race","Speed Square"]
            for game in games:add("game",GAMES[game],a.entry,game)
        if key=="saucer" and ("battle" in o["goals"] or o["battle_square"]):
            for i in range(1,9):add("arena",i,500,"Battle Square "+str(i))
        for name,(key2,room,label) in PUZZLES.items():
            if key==key2 and o[name]:add("puzzle",name,room,label)
    if unfiltered:return checks
    require(set(o["exclude_checks"])<={c.id for c in checks},"Une exclusion vise un check déjà désactivé ou inconnu.")
    return [c for c in checks if c.id not in o["exclude_checks"]]

def grant(owned,name):
    if name=="Vehicle":
        for k in VEHICLES:
            if k not in owned:
                owned.add(k)
                return k
    else:owned.add(name)
    return name

def status(c,routes,owned,cleared,scouted=()):
    if c.id in cleared:return "done"
    route=routes[c.area]
    if not all(k in owned for k in c.needs):return "locked"
    if all(k in owned for k in route.needs):
        if c.id in scouted:return "seen"
        if c.kind in ("boss","arena"):return "combat"
        if c.kind=="shop":return "cost"
        return "available"
    if route.shortcut:return "glitch"
    return "locked"

def can_collect(o,c,owned,routes):
    return (routes[c.area].open(owned) and all(k in owned for k in c.needs)
            and not (o["pacifist"] and c.kind in ("boss","arena")))

def reachable(o,checks,routes,inventory,placements):
    owned=set(inventory)
    unseen=list(checks)
    spheres=[]
    while unseen:
        sphere=[c.id for c in unseen if can_collect(o,c,owned,routes)]
        if not sphere:break
        spheres.append(sphere)
        for key in sphere:
            if key in placements:grant(owned,placements[key].name)
        found=set(sphere)
        unseen=[c for c in unseen if c.id not in found]
    return owned,spheres,unseen

