"""Strict settings contracts shared by CLI, server, tests and Web form."""
from copy import deepcopy
import base64, hashlib, json, random, re, zlib
from .catalog import DEFAULTS, FIELDS, SECTIONS
from .data import VERSION, AREAS, HEROES, MATERIA, ALL_ITEMS, KEYS, VEHICLES, SUMMONS, BOSSES
from .goals import GOALS

FORMAT="planets-echoes/2"
RACE_PRIVATE=("spoilers","reveal","spoiler_types","playthrough","spheres")
COSMETIC=("cosmetic_seed","palettes","random_music")
DISPLAY=("map_tracker","character_tracker","boss_tracker","minimap")
DIFFICULTIES=("Débutant","Facile","Moyen","Difficile","Hardcore")
LENGTHS=("Sprint","Standard","Épopée","Marathon")
HOURS=("1–2 h","2–4 h","4–8 h","8 h et plus")
INVENTORY=sorted(set(ALL_ITEMS)|set(MATERIA)|set(KEYS)|set(VEHICLES))
IDENTIFIER=re.compile(r"[\w .@+'#-]{1,64}",re.UNICODE)

class Invalid(ValueError):
    """Displayable configuration error. Do not return any untrusted markup."""

def require(condition,message):
    if not condition:raise Invalid(message)

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)

def stream(seed,key):
    data=hashlib.sha256(f"{seed}::{key}".encode()).digest()
    return random.Random(int.from_bytes(data,"big"))

def preset(difficulty,length):
    d=DIFFICULTIES.index(difficulty)
    t=LENGTHS.index(length)
    settings=deepcopy(DEFAULTS)
    settings.update(
        exp=(300,200,150,100,75)[d], ap=(250,200,125,100,75)[d], gil=(250,175,125,100,80)[d],
        drop_rate=(200,150,125,100,90)[d], starting_gil=(4000,2500,1200,600,250)[d],
        # A full party starts Beginner with mastered Ice and Lightning.
        # Use the real fight settings so exports and custom rules can replay it.
        scaling="Hybrid" if d==0 else "Location",scale_bias=5 if d==0 else 0,
        boss_hp=(100,75,100,125,150)[d], enemy_hp=(55,75,100,115,135)[d],
        starting_level=(16,12,9,7,5)[d], start_count=(3,2,1,1,1)[d],
        shared_exp=d<=2, boss_sense=d<=1, free_sense=d<=1, healing_shop=d<=2,
        free_escape=d<=1, materia_level=("Instant","Fast","Vanilla","Vanilla","Slow")[d],
        random_shops=True,
        shopsanity=("Cheap","Affordable","Vanilla","Expensive","Extorsion")[d],
        equipment=("Unrestricted","Unrestricted","Balanced","Balanced","Progressive")[d],
        monster_box=(0,0,5,12,18)[d], boss_box=(0,0,0,2,5)[d], bossmizer=d>0, enemizer=d>=3,
        fast_results=t==0,fast_battle=t==0,short_supernova=True,instant_text=True,
        entrances=("Vanilla","Vanilla","Regional","By type","All")[d],
        minigames="None" if t==0 else "Optional",
        inventory=({"Potion":10,"Phoenix Down":4,"Restore":1,"All":1},
                   {"Potion":5,"Restore":1},{"Potion":3},{},{})[d],
        goals=(["shards"],["shards","roster","bosses"],["shards","roster","bosses","huge","visits"],
               ["shards","roster","bosses","huge","visits","jenova","weapons","checks"])[t],
        targets={"shards":(6,12,20,32)[t],"roster":(3,5,7,9)[t],"bosses":(2,5,12,24)[t],
                 "visits":(6,12,20,36)[t],"checks":(20,45,95,180)[t],"jenova":4,"weapons":4},
        required=(1,2,4,7)[t],reward="Black Materia" if t>=2 else "Victory",
    )
    return typed(settings)

def as_sparse(options):
    return {k:v for k,v in options.items() if k in DEFAULTS and (k in ("auto_save","dungeon_layout") or v!=DEFAULTS[k])}

def seed_id(seed):
    require(isinstance(seed,str) and IDENTIFIER.fullmatch(seed) and seed==seed.strip(),"Numéro de seed invalide. Utilise 1 à 64 caractères.")
    return seed

def envelope(seed,settings):
    return {"format":FORMAT,"version":VERSION,"seed":seed_id(seed),"settings":as_sparse(typed(settings))}

def flags(settings):
    payload=canonical({"version":VERSION,"settings":as_sparse(typed(settings))}).encode()
    return "PE2."+base64.urlsafe_b64encode(zlib.compress(payload,9)).rstrip(b"=").decode()

def parse_flags(value):
    require(isinstance(value,str) and value.startswith("PE2.") and len(value)<65536,"Flag String invalide.")
    try:
        data=base64.b64decode(value[4:]+"="*(-len(value)%4),altchars=b"-_",validate=True)
        dec=zlib.decompressobj()
        obj=json.loads(dec.decompress(data,65537))
        require(dec.eof and not dec.unused_data and not dec.unconsumed_tail,"Configuration trop grande ou corrompue.")
    except (ValueError,zlib.error,RecursionError) as exc:
        raise Invalid("Flag String illisible.") from exc
    require(isinstance(obj,dict) and obj.get("version")==VERSION and "settings" in obj,"Version incompatible.")
    return imported(obj["settings"])

def imported(settings):
    # Early PE2 exports omitted Auto Save when it was off. Keep their
    # rules and identifying hash while new exports carry the explicit bit.
    result=typed(settings)
    if "auto_save" not in settings:result["auto_save"]=False
    # Every PE2 seed written before the layout selector used short routes.
    if "dungeon_layout" not in settings:result["dungeon_layout"]="Compact"
    return result

def parse_envelope(obj):
    require(type(obj) is dict and obj.get("format")==FORMAT and obj.get("version")==VERSION,"Fichier de tournoi ou version incompatible.")
    return seed_id(obj.get("seed")),imported(obj.get("settings"))

def typed(given):
    require(type(given) is dict and given.keys()<=FIELDS.keys(),"Réglage inconnu ou fichier incomplet.")
    result=deepcopy(DEFAULTS)
    for key,value in given.items():
        cfg=FIELDS[key]
        kind=cfg["kind"]
        error="Valeur invalide pour "+cfg["label"]+"."
        if kind=="bool":require(type(value) is bool,error)
        elif kind=="choice":require(type(value) is str and value in cfg["options"],error)
        elif kind=="number":require(type(value) is int and cfg["min"]<=value<=cfg["max"] and (value-cfg["min"])%cfg["step"]==0,error)
        elif kind=="text":require(value=="" or (type(value) is str and bool(IDENTIFIER.fullmatch(value))),error)
        elif kind in ("set","goals"):
            require(isinstance(value,list) and len(value)<=600 and all(isinstance(x,str) and 0<len(x)<=96 for x in value) and len(set(value))==len(value),error)
            if not cfg.get("dynamic"):
                options=list(GOALS) if kind=="goals" else cfg["options"]
                require(set(value)<=set(options),error)
                value=sorted(value,key=options.index)
            else:value=sorted(value)
        else:
            require(type(value) is dict and all(type(x) is str for x in value),error)
            if kind=="targets":
                for goal,n in value.items():
                    require(goal in GOALS and type(n) is int and 1<=n<=GOALS[goal].maximum,error)
            elif kind=="inventory":
                require(len(value)<=96,error)
                for name,n in value.items():
                    limit=1 if name in KEYS or name in VEHICLES else 5 if name in MATERIA else 99
                    require(name in INVENTORY and type(n) is int and 1<=n<=limit,error)
                require(sum(n for name,n in value.items() if name in MATERIA)<=80,error)
            elif kind=="plando":
                require(value.keys()<={"items","entrances","bosses","characters"},error)
                for entries in value.values():
                    require(type(entries) is dict and len(entries)<=400 and all(
                        type(a) is str and type(b) is str and 0<len(a)<=80 and 0<len(b)<=80 for a,b in entries.items()),error)
            elif kind=="weights":
                for name,choices in value.items():
                    require(name in FIELDS and FIELDS[name]["kind"] in ("choice","number","bool")
                            and name not in ("mystery","race",*RACE_PRIVATE) and type(choices) is dict and 0<len(choices)<=64,error)
                    for k,w in choices.items():
                        require(type(k) is str and len(k)<=64 and type(w) is int and 0<=w<=10000,error)
                        typed({name:unbox(name,k)})
                    require(any(choices.values()),error)
            else:raise AssertionError(kind)
        result[key]=deepcopy(value)
    return result

def unbox(name,text):
    kind=FIELDS[name]["kind"]
    if kind=="bool":return {"true":True,"false":False}.get(text)
    if kind=="number":return int(text) if re.fullmatch("-?[0-9]{1,8}",text) else None
    return text

def active_areas(o):
    pick=set(o["include"] or AREAS)-set(o["exclude"])
    return [k for k in AREAS if k in pick]

def allowed_materia(o):
    if o["no_materia"]:return []
    return [m for m in MATERIA if m not in o["banned_materia"] and
            not (o["no_summons"] and (m in SUMMONS or m in ("W-Summon","Master Summon")))]

def resolve(seed,raw):
    seed=seed_id(seed)
    o=typed(raw)
    if o["mystery"]:
        selectable=o["weights"] or {
            "bossmizer":{"true":3,"false":1},"enemizer":{"true":1,"false":2},
            "entrances":{"Regional":3,"By type":2,"Vanilla":1},
            "equipment":{"Unrestricted":4,"Progressive":1,"Balanced":2},
        }
        for key,choices in sorted(selectable.items()):
            names=sorted(choices)
            picked=stream(seed,"mystery/"+key).choices(names,[choices[x] for x in names])[0]
            o[key]=unbox(key,picked)
    # Derived mode fields are encoded in the rules and shown on the review page.
    if o["last_standing"]:o["permadeath"]=True
    if o["chair_only"]:o.update(start="Aerith",chair=True,solo=True,legends=True)
    if o["solo"]:o.update(party_size=1,start_count=1,permanent_party=True)
    if o["no_saving"]:o["save_anywhere"]=False
    if o["ironman"] or o["no_saving"]:o["auto_save"]=False
    if o["no_shops"]:o["no_selling"]=True
    if o["race"]:o.update(spoilers="Off",playthrough=False,spheres=False)
    if o["goals"]==["heart"]:o.update(reward="Victory",required=1)
    require(o["goals"],"Choisis au moins un objectif.")
    require("heart" not in o["goals"] or (len(o["goals"])==1 and not o["random_goals"]),"Heart of the Crater se joue seul, hors tirage aléatoire.")
    if o["random_goals"]:
        require(o["goal_count"]<=len(o["goals"]),"Le tirage demande plus d’objectifs que la sélection.")
        picks=stream(seed,"goals").sample(o["goals"],o["goal_count"])
        o["goals"]=[g for g in GOALS if g in picks]
    require(o["required"]<=len(o["goals"]),"Le nombre de validations dépasse le nombre d’objectifs.")
    require(not (o["permadeath"] and o["character_gating"]),"Permadeath et Character Gating sont incompatibles.")
    require(not (o["progressive_materia"] and o["materia_level"]=="Never Level"),"Progressive Materia et Never Level sont incompatibles.")
    require(not (o["no_escape"] and o["free_escape"]),"Free Escape et No Escape sont incompatibles.")
    require(not o["no_shops"] or not any(o[k] for k in ("key_shops","character_shops","healing_shop")),"No Shops interdit les achats obligatoires et les boutiques garanties.")
    require(o["monster_box"]+o["boss_box"]<=100,"La somme des pièges dépasse 100 % des coffres.")
    require(o["start_count"]<=o["party_size"],"L’équipe initiale dépasse la limite active.")
    require(o["starting_level"]<=o["level_cap"],"Le niveau de départ dépasse le plafond.")
    require(not o["maximum_knowledge"] or o["random_limits"],"Maximum Knowledge nécessite Random Limit Breaks.")
    require(not o["zack_prayer"] or o["showdown"],"La prière de Zack requiert Final Showdown.")
    require(not o["showdown"] or not o["sephiroth"],"Sephiroth recrutable est incompatible avec Final Showdown.")
    require(not o["showdown"] or o["reward"]=="Black Materia" or "heart" in o["goals"],"Final Showdown nécessite une finale contre Sephiroth.")
    require(not o["showdown"] or "Cloud" not in o["excluded_characters"],"Cloud doit pouvoir être recruté pour Final Showdown.")
    require(not o["showdown"] or not o["solo"] or o["start"]=="Cloud","Un défi solo avec Final Showdown impose Cloud au départ.")
    require(not o["solo"] or o["legends"] or o["start"]!="Aerith","Le défi solo avec Aerith requiert Legends Never Die.")
    require(not o["materia_addict"] or (not o["no_magic"] and not o["no_materia"] and "Fire" in allowed_materia(o)),"Materia Addict requiert la magie, les matérias et Fire.")
    require(not o["no_materia"] or not any(o[k] for k in ("free_sense","progressive_materia","skill_locations","enemy_skills","summons")),"No Materia exclut les pouvoirs et techniques liés aux matérias.")
    require(not (o["enemy_skills"] or o["skill_locations"]) or "Enemy Skill" in allowed_materia(o),"Les techniques ennemies requièrent la matéria Enemy Skill.")
    require(not o["summons"] or len(set(SUMMONS)&set(allowed_materia(o)))>=2,"Il faut deux invocations disponibles pour les mélanger.")
    require(not o["free_sense"] or "Sense" in allowed_materia(o),"Free Sense nécessite Sense.")
    require(not o["pacifist"] or not any(GOALS[g].combat or g=="heart" or (g=="hybrid" and o["hybrid_bosses"]) for g in o["goals"]),"Pacifist interdit les objectifs de combat.")
    require(not o["pacifist"] or o["reward"]=="Victory","Pacifist nécessite une victoire directe.")
    if o["pacifist"]:o.update(monster_box=0,boss_box=0,encounters="Off",sapphire=False,red_army=False)
    require(not o["pacifist"] or not o["all_checks"] or "checks" not in o["goals"],"100 % Locations avec boss requiert des combats.")
    require(not o["pacifist"] or o["minigames"]!="Required","Pacifist nécessite des mini-jeux facultatifs ou désactivés.")
    require(not ("hybrid" in o["goals"] and not any(o["hybrid_"+k] for k in ("bosses","checks","roster"))),"Hybrid doit avoir au moins un quota positif.")
    require(not ("games" in o["goals"] and o["minigames"]=="None"),"Les épreuves d’arcade sont désactivées.")
    require(not ("rumors" in o["goals"] and not o["rumors"]),"Les rumeurs sont désactivées.")
    require(not o["progressive_vehicles"] or not set(o["inventory"]).intersection(VEHICLES),"Un véhicule de départ individuel est incompatible avec la série progressive.")
    require(not (set(o["inventory"])&set(MATERIA))-set(allowed_materia(o)),"Une matéria de départ est interdite.")
    require(not (set(o["inventory"])&{"Black Materia"}),"La Matéria noire doit être trouvée ou remise par le dernier PNJ.")
    require(not (set(o["excluded_characters"])&set(o["restricted_characters"])),"Un héros exclu ne peut être réservé.")
    require(not set(o["include"])&set(o["exclude"]),"Une même région est incluse et exclue.")
    allowed=[h for h in HEROES if h not in o["excluded_characters"]+o["restricted_characters"]]
    if o["solo"] and not o["legends"] and "Aerith" in allowed:allowed.remove("Aerith")
    require(len(allowed)>=o["start_count"] and (o["start"]=="Random" or o["start"] in allowed),"Personnages insuffisants ou exclus pour le départ.")
    areas=active_areas(o)
    require(areas,"Aucune région active.")
    require(o["random_start"] or o["start_area"]=="Highwind" or o["start_area"] in areas,"Le départ est exclu de cette seed.")
    require(o["reward"]!="Black Materia" or "crater" in areas,"La finale nécessite Northern Cave.")
    for g in o["goals"]:
        require(GOALS[g].area in areas,"La région de validation de "+GOALS[g].fr+" est exclue.")
    for name in ("safe","piano","dig","password","rocket_code","date","battle_square","fort_rewards"):
        area={"safe":"nibel","piano":"nibel","dig":"bone","password":"tower","rocket_code":"rocket","date":"saucer","battle_square":"saucer","fort_rewards":"fort"}[name]
        require(not o[name] or area in areas,"La région de "+FIELDS[name]["label"]+" est exclue.")
    if o["zack_prayer"]:
        require("mount" in areas and (o["legends"] or {"altar","church"}<=set(areas)),"Prière de Zack sans les lieux requis.")
        require(o["legends"] or "Aerith" not in o["excluded_characters"],"La prière commune nécessite Aerith.")
    return o

def fingerprint(seed,options):
    rules={k:v for k,v in options.items() if k not in (*COSMETIC,*RACE_PRIVATE,*DISPLAY,"race","mystery","weights")}
    if rules.get("dungeon_layout")=="Compact":del rules["dungeon_layout"]
    return hashlib.sha256(canonical([VERSION,seed,rules]).encode()).hexdigest()

