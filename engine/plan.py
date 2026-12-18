"""Seed construction with forward placement and an independent full closure check."""
from collections import Counter
from dataclasses import dataclass,asdict,field
import hashlib,math
from .data import *
from .goals import GOALS,requirements as goal_requirements
from .settings import Invalid,resolve,require,allowed_materia,active_areas,stream,fingerprint,canonical
from .logic import (Check,Route,Reward,checks_for,reward,route_map,can_collect,reachable,grant,
                    PUZZLES,GAMES)

@dataclass
class Plan:
    seed:str
    digest:str
    o:dict
    start:str
    party:list
    routes:dict
    checks:list
    rewards:dict
    bosses:dict
    traps:dict
    costs:dict
    spheres:list
    rumors:dict
    secrets:dict
    puzzles:dict
    arena:list
    ceilings:dict
    references:dict=field(default_factory=dict,repr=False,compare=False)

    @property
    def seal(self):return self.digest[:8].upper()

    @property
    def race_routes(self):
        return self.o["race"] and (self.o["entrances"]!="Vanilla" or bool(self.o["plando"].get("entrances")))

    def targets(self,goal):
        return goal_requirements(self.o,goal,len(self.checks))

    def manifest(self):
        # Strict projection. No placements, rumors, hidden locations, or mystery weights.
        opt=self.o
        # A shuffled race exports departure requirements in departure order.
        # An actual arrival is the only source of its destination for the UI.
        routes=[asdict(r) for r in self.routes.values()]
        if self.race_routes:
            routes=[r|dict(target=r["origin"],back=None) for r in routes]
        return dict(version=VERSION,hash=self.seal,icons=[int(self.digest,16)//12**i%12 for i in range(5)],
            dungeon_layout=opt["dungeon_layout"],total=len(self.checks),logic=opt["logic"],required=opt["required"],reward=opt["reward"],
            goals={k:self.targets(k) for k in opt["goals"]},
            start=self.start,party=self.party,inventory=opt["inventory"],race=opt["race"],
            trackers={k:opt[k] for k in ("map_tracker","character_tracker","boss_tracker","minimap")},
            excluded=opt["excluded_characters"],
            routes=routes,**({"discover":True} if self.race_routes else {}),
            checks=[asdict(c) for c in self.checks if not c.hidden])

    def spoiler(self):
        if self.o["race"]:return None
        o=self.o
        result={"version":VERSION,"seed":self.seed,"hash":self.seal}
        if o["spoilers"]!="Off":
            groups=o["spoiler_types"]
            entries=[(c.id,r.kind,r.label()) for c in self.checks if (r:=self.rewards[c.id])]
            entries+=list((k,"boss",BOSSES[i]) for k,i in self.bosses.items())
            entries+=list((v.origin,"entrance",k) for k,v in self.routes.items())
            if groups:entries=[x for x in entries if x[1] in groups]
            if o["spoilers"]=="Partial":
                entries=stream(self.digest,"partial").sample(entries,math.ceil(len(entries)*o["reveal"]/100))
            result["placements"]=entries
            if o["spoilers"]=="Full":
                result.update(answers=self.puzzles,secrets=self.secrets,traps=self.traps,costs=self.costs)
        if o["spheres"]:
            from .walkthrough import sphere_details
            result["spheres"]=self.spheres
            result["sphere_details"]=list(sphere_details(self))
        if o["playthrough"]:
            from .walkthrough import walkthrough
            route=walkthrough(self)
            result["playthrough"]=route
            result["path"]=[[a["check"]["id"],a["check"]["reward"]] for a in route["actions"] if a["action"]=="collect"]
            result["turn_in"]=[(GOALS[g].npc,GOALS[g].area,self.targets(g)) for g in route["goals"]]
        return result if len(result)>3 else None

def starters(o,seed):
    pool=[h for h in HEROES if h not in o["excluded_characters"]+o["restricted_characters"]]
    if o["solo"] and not o["legends"] and "Aerith" in pool:pool.remove("Aerith")
    rng=stream(seed,"start")
    lead=o["start"] if o["start"]!="Random" else rng.choice(pool)
    pool.remove(lead)
    return [lead]+rng.sample(pool,o["start_count"]-1)

def assign_bosses(o,checks,seed):
    available={c.id:c.guardian for c in checks if c.guardian}
    names={v:k for k,v in BOSSES.items()}
    fixed=o["plando"].get("bosses",{})
    require(set(fixed)<=set(available) and set(fixed.values())<=set(names),"Boss du plando absent ou incompatible.")
    result={k:names[name] for k,name in fixed.items()}
    require(len(set(result.values()))==len(result) and set(result.values())<=set(available.values()),"Boss du plando exclu ou en double.")
    unfilled=[k for k in available if k not in result]
    pool=[v for v in available.values() if v not in result.values()]
    rng=stream(seed,"bosses")
    if o["bossmizer"]:rng.shuffle(pool)
    else:
        for k in list(unfilled):
            if available[k] in pool:
                result[k]=available[k]
                unfilled.remove(k)
                pool.remove(available[k])
    result.update(zip(unfilled,pool,strict=True))
    if o["all_weapons"]:
        for k in available:
            if k not in fixed and (result[k] not in JENOVA or "jenova" not in o["goals"]):result[k]=rng.choice(WEAPONS)
        # Preserve one of each for Weapon Hunt.
        if "weapons" in o["goals"]:
            unlocked=[k for k in available if k not in fixed and result[k] in WEAPONS]
            for k,i in zip(unlocked,WEAPONS):result[k]=i
    return result

def eligible(o,c,r,initial=False):
    if r.name in o["restricted_characters"] and AREAS[c.area].level<3:return False
    if c.kind=="shop":
        if r.kind=="hero":return o["character_shops"] and r.name in HEROES
        if r.kind=="key":return o["key_shops"]
        return True
    if r.kind=="hero" and r.name in HEROES:
        if c.kind=="recruit":return o["random_characters"] or c.origin==r.name
        if o["recruitment"]=="Locations":return False
        return c.kind=="chest"
    if c.kind=="recruit" and r.kind=="key":return False
    if o["pacifist"] and c.kind in ("boss","arena") and initial:return False
    return True

def key_pool(o,checks,routes):
    required=set()
    for r in routes.values():required.update(r.needs)
    for c in checks:required.update(c.needs)
    if "vehicles" in o["goals"] or o["progressive_vehicles"]:required.update(VEHICLES)
    if "keys" in o["goals"]:
        required.update(k for k in KEYS if k!="Black Materia" and k not in HUGE and (o["keycards"]=="Separate" or k not in CARDS[1:]))
    if o["reward"]!="Black Materia":required.add("Black Materia")
    keys=[k for k in (*KEYS,*VEHICLES) if k in required and k not in o["inventory"]]
    if o["progressive_vehicles"]:keys=["Vehicle" if k in VEHICLES else k for k in keys]
    return keys

def required_loot(o,goals,keys,party,seed):
    stuff=[]
    heroes=[h for h in HEROES if h not in party and h not in o["excluded_characters"]]
    stuff.extend(heroes)
    stuff.extend(keys)
    if o["avalanche"]:stuff.extend(SUPPORTS)
    if (o["enemy_skills"] or o["skill_locations"]) and "Enemy Skill" not in o["inventory"]:
        stuff.append("Enemy Skill")
    if o["silver"]:stuff.append("Silver Feather")
    if o["sephiroth"]:stuff.extend(["Figurine"]*5+["Dis Pair"])
    if o["chair"] and not o["chair_only"]:stuff.append("Chair")
    if o["excalibur"]:stuff.append("Excalibur")
    if "huge" in goals:stuff.extend(k for k in HUGE if k not in o["inventory"] and k not in keys)
    if "keys" in goals:
        # The four Huge Materia are valid distinct keys even when the
        # player has not selected Bugenhagen's separate collection goal.
        present=(set(stuff)|set(o["inventory"]))&set(KEYS)
        extra=max(0,goals["keys"]-len(present))
        stuff.extend([k for k in HUGE if k not in present][:extra])
    if "relics" in goals:stuff.extend(RELICS)
    if "shards" in goals:stuff.extend(["Planet Shard"]*math.ceil(goals["shards"]*1.35))
    if "summons" in goals:
        available=[k for k in SUMMONS if k in allowed_materia(o)]
        n=goals["summons"]
        require(n<=len(available),"Quota d’invocations trop élevé avec les exclusions actuelles.")
        stuff.extend(stream(seed,"summons").sample(available,n))
    if "materia" in goals:
        pool=allowed_materia(o)
        require(pool,"Collection impossible sans matéria disponible.")
        stuff.extend(stream(seed,"collection").choices(pool,k=max(0,goals["materia"]-sum(x in MATERIA for x in stuff))))
    if o["duplicates"]!="Off":
        candidates=[h for h in HEROES if h not in o["excluded_characters"]]
        stuff.extend(stream(seed,"copies").choices(candidates,k=3))
    return [reward(x) for x in stuff]

def explicit(o,checks,stuff):
    placements={}
    byid={c.id:c for c in checks}
    for group in ("items","characters"):
        for cid,name in o["plando"].get(group,{}).items():
            require(cid in byid and cid not in placements,"Emplacement du plando indisponible ou en double.")
            c=byid[cid]
            try:r=reward(name)
            except ValueError as e:raise Invalid(str(e)) from e
            require(group!="characters" or name in HEROES,"Le plando de personnages doit désigner un héros.")
            require(eligible(o,c,r,True),"Emplacement du plando incompatible avec sa récompense.")
            if r in stuff:stuff.remove(r)
            else:require(name in ALL_ITEMS or name in allowed_materia(o),"Récompense du plando absente du pool.")
            placements[cid]=r
    return placements


def place_progression(o,checks,routes,owned,stuff,pre,rng):
    """Place reachable unlocks first, then constrained heroes, then collectibles."""
    remaining=list(stuff)
    rng.shuffle(remaining)
    result=pre.copy()
    excepted=set()
    # Vehicle progression has to be considered as four distinct grants. A pre-placement
    # is granted only once, even if the same location is still available on a later pass.
    def absorb():
        while True:
            live=[c for c in checks if can_collect(o,c,owned,routes)]
            grants=[c.id for c in live if c.id in result and c.id not in excepted]
            if not grants:return live
            for k in grants:
                grant(owned,result[k].name)
                excepted.add(k)
    while True:
        live=absorb()
        needed={k for r in routes.values() if not r.open(owned) for k in r.needs if k not in owned}
        needed.update(k for c in checks for k in c.needs if k not in owned and k not in HEROES)
        choices=[r for r in remaining if r.name in needed or (r.name=="Vehicle" and needed.intersection(VEHICLES))]
        if not choices:break
        slots=[c for c in live if c.id not in result]
        if not slots:return None
        pick=choices[0]
        # Open a whole new region before spending the final slots on a partial unlock.
        if len(slots)<=3:
            pick=max(choices,key=lambda v:sum(v.name in r.needs and set(r.needs)-owned=={v.name} for r in routes.values()))
        free=[c for c in slots if eligible(o,c,pick,True) and not c.needs]
        if not free:free=[c for c in slots if eligible(o,c,pick,True)]
        if not free:return None
        c=rng.choice(free)
        result[c.id]=pick
        remaining.remove(pick)
    absorb()
    if any(not r.open(owned) for r in routes.values()):return None
    while remaining:
        remaining.sort(key=lambda r:0 if r.name in o["restricted_characters"] else 1 if r.name in HEROES else 2 if r.kind=="key" else 3)
        r=remaining.pop(0)
        choices=[c for c in checks if c.id not in result and eligible(o,c,r,True)
                 and can_collect(o,c,owned,routes)]
        if not choices:return None
        if r.name in HEROES:
            natural=[c for c in choices if c.origin==r.name]
            if natural and not o["random_characters"] and o["recruitment"]!="Chests":choices=natural
        c=rng.choice(choices)
        result[c.id]=r
        if r.name in HEROES:grant(owned,r.name)
    return result

def fill(o,checks,placements,seed):
    rng=stream(seed,"loot")
    mat=allowed_materia(o)
    consumables=("Potion","Hi-Potion","X-Potion","Ether","Turbo Ether","Elixir","Megalixir",
                 "Phoenix Down","Remedy","Grenade","Spider Web","Lunar Curtain","Tent","Power Source","Guard Source")
    ultimate=[x for x in ULTIMATES if not (x=="Ultima Weapon" and o["excalibur"])]
    if o["healing_items"]:
        accessible=[c.id for c in checks if not c.needs and c.id not in placements and c.kind in ("ground","chest","npc")]
        if accessible:placements[accessible[0]]=reward("Hi-Potion",5)
    for c in checks:
        if c.id in placements:continue
        a=AREAS[c.area]
        roll=rng.randrange(100)
        if c.kind=="chest" and o["empty_chests"] and roll<8:r=reward("Empty")
        elif c.kind=="chest" and o["gil_chests"] and roll<22:r=reward("Gil",rng.randint(1,1000*a.level))
        elif c.kind=="game" and c.area=="fort" and not o["fort_rewards"]:r=reward("Hi-Potion",5)
        elif mat and roll<39:r=reward(rng.choice(mat))
        elif roll<72 or c.kind=="boss":
            gear=list(EQUIPMENT)
            style=o["equipment"]
            if style=="Vanilla tier":gear=[k for k in gear if (EQUIPMENT[k]%16)//4<=a.level]
            if style=="Unrestricted" or a.level>=4 or (style=="Balanced" and a.level>=3):
                if c.kind!="shop" or not o["exclude_ultimates"]:gear.extend(ultimate)
            if o["progressive_items"] or style=="Progressive":r=reward("Progressive Gear")
            else:r=reward(rng.choice(gear))
        else:r=reward(rng.choice(consumables),rng.randint(1,3))
        placements[c.id]=r

def challenges(o,checks,seed):
    rng=stream(seed,"chests")
    chests=[c for c in checks if c.kind=="chest"]
    rng.shuffle(chests)
    m=round(len(chests)*o["monster_box"]/100)
    b=min(len(chests)-m,round(len(chests)*o["boss_box"]/100))
    traps={}
    for i,c in enumerate(chests[:m+b]):
        if i<m:
            x=rng.choice(BATTLE_LOBBY) if o["enemizer"] else (300,310,512,604)[AREAS[c.area].level-1]
            if o["tonberries"]:x=738
        else:
            x=rng.choice([k for k in BOSSES if k not in WEAPONS and k not in (908,456,460,856)])
        traps[c.id]=x
    return traps

PRICES={"Free":(0,0),"Cheap":(1,50),"Affordable":(60,400),"Vanilla":(500,500),
        "Expensive":(1000,5000),"Extorsion":(15000,60000)}
def prices(o,checks,seed):
    low,high=PRICES[o["shopsanity"]]
    rng=stream(seed,"special-stock")
    return {c.id:rng.randint(low,high) for c in checks if c.kind=="shop"}

def events(o,seed,routes,placements,checks):
    puzzles={}
    rng=stream(seed,"puzzles")
    for p in PUZZLES:
        if o[p]:
            pool={"safe":[str(i) for i in range(5,100)],"piano":["Do","Re","Mi","Fa","Sol","La","Si"],
                  "password":["Mako","Reactor","Core","Midgar","Hojo","President"],
                  "rocket_code":["Circle","Square","Cross","Triangle"],"dig":["North","South","East","West"]}[p]
            puzzles[p]=rng.choices(pool,k=4 if p in ("safe","piano","rocket_code") else 1)
    cities=[k for k in routes if AREAS[k].shop is not None]
    rng=stream(seed,"secrets")
    secrets={}
    if o["sephiroth"] or o["turks"]:require(len(cities)>=4*o["turks"]+int(o["sephiroth"]),"Trop peu de villes pour les rencontres secrètes.")
    rng.shuffle(cities)
    if o["sephiroth"]:secrets["Sephiroth"]=cities.pop()
    if o["turks"]:
        for name in TURKS:secrets[name]=cities.pop()
    if o["silver"]:secrets["Silver Chocobo"]=rng.choice(list(routes))
    if o["zack_prayer"]:
        secrets["Zack"]="mount"
        if not o["legends"]:secrets["Ghost"]="church"
    r=stream(seed,"rumors")
    clues=[]
    if o["rumors"]:
        for target,area in secrets.items():
            source=AREAS[routes[area].origin]
            clues.append(f"{target}? Try the {source.group}\nflight routes.")
    if o["hints"]:
        found=set()
        for c in checks:
            x=placements[c.id]
            if x.kind!="key" or x.name in found:continue
            found.add(x.name)
            origin=AREAS[routes[c.area].origin]
            clues.append(f"{x.name}...\nFollow a {origin.group} route.")
    r.shuffle(clues)
    fallback="Pilots always know a way\nback to the Highwind."
    rumors={k:clues[i%len(clues)] if clues else fallback for i,k in enumerate(routes)}
    return secrets,rumors,puzzles


def ceilings(o,checks,owned,placements,routes,bosses,live):
    completed=[c for c in checks if c.id in live]
    kinds=Counter(c.kind for c in completed)
    names=Counter(placements[k].name for k in live)
    defeated={i for k,i in bosses.items() if k in live}
    return {
        "shards":names["Planet Shard"],"huge":len(set(HUGE)&owned),
        "roster":len(set(HEROES)&owned),"checks":len(live),"bosses":kinds["boss"],
        "weapons":len(set(WEAPONS)&defeated),"visits":len(routes),"chests":kinds["chest"],
        "ground":kinds["ground"],"summons":len(set(SUMMONS)&owned),"relics":len(set(RELICS)&owned),
        "jenova":len(set(JENOVA)&defeated),
        "pagoda":sum(c.guardian in PAGODA for c in completed),
        "reactors":sum(c.guardian in (324,364) for c in completed),
        "midgar":sum(c.area=="raid" and c.kind=="boss" for c in completed),
        "vehicles":len(set(VEHICLES)&owned),"keys":len(set(KEYS)&owned),
        "materia":sum(placements[k].kind=="materia" for k in live),
        "games":kinds["game"],"battle":kinds["arena"],"rumors":len(routes) if o["rumors"] else 0,
        "northern":sum(AREAS[k].group=="North" for k in routes),"reports":kinds["npc"],
        "heart":int("Black Materia" in owned),
    }

def generate(seed,settings=None):
    o=resolve(seed,{} if settings is None else settings)
    digest=fingerprint(seed,o)
    party=starters(o,digest)
    routes=route_map(o,digest)
    checks=checks_for(o)
    require(checks,"Aucun check actif.")
    initial=set(party)|set(o["inventory"])
    opened=[k for k,r in routes.items() if r.open(initial)]
    require(opened,"Aucune destination de départ accessible.")
    start=stream(digest,"landing").choice(opened) if o["random_start"] else o["start_area"]
    require(start=="Highwind" or start in opened,"La région de départ exige une clé manquante.")
    if o["healing_shop"]:require(any(AREAS[k].shop is not None for k in opened),"Aucune boutique de soins accessible.")
    bosses=assign_bosses(o,checks,digest)
    goals={}
    for g in o["goals"]:
        for key,n in goal_requirements(o,g,len(checks)).items():goals[key]=max(goals.get(key,0),n)
    keys=key_pool(o,checks,routes)
    stuff=required_loot(o,goals,keys,party,digest)
    fixed=explicit(o,checks,stuff)
    require(len(checks)>=len(fixed)+len(stuff),"Trop de récompenses obligatoires pour les checks actifs.")
    for attempt in range(12):
        placements=place_progression(o,checks,routes,initial.copy(),stuff,fixed,stream(digest,"fill/"+str(attempt)))
        if placements is None:continue
        fill(o,checks,placements,digest)
        owned,spheres,unseen=reachable(o,checks,routes,initial,placements)
        if any(c.kind not in ("boss","arena") or not o["pacifist"] for c in unseen):continue
        if not all(route.open(owned) for route in routes.values()):continue
        break
    else:raise Invalid("Aucune progression valide. Vérifie le plando, les accès et les lieux des recrues.")
    live={i for sphere in spheres for i in sphere}
    maxima=ceilings(o,checks,owned,placements,routes,bosses,live)
    for g,n in goals.items():
        require(n<=maxima[g],f"{GOALS[g].fr} demande {n}. Maximum atteignable dans cette configuration, {maxima[g]}.")
    if o["showdown"]:require("Cloud" in owned,"Cloud est inaccessible.")
    traps=challenges(o,checks,digest)
    costs=prices(o,checks,digest)
    secrets,rumors,puzzles=events(o,digest,routes,placements,checks)
    arena=stream(digest,"arena").sample(BATTLE_LOBBY,8) if o["battle_square"] else [95,100,107,310,331,367,426,512]
    plan=Plan(seed,digest,o,start,party,routes,checks,placements,bosses,traps,costs,spheres,rumors,secrets,puzzles,arena,maxima)
    from .quality import verify
    verify(plan)
    return plan

