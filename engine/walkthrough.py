"""Optional private logs for a particular adventure, reconstructed from the live graph.

A progression sphere is the set available before collecting any reward in it.
The witness path additionally removes unneeded checks, then spells out visits,
rumors, objective reports and the final route. Combat difficulty is not simulated.
"""
from collections import Counter

from .data import AREAS,BOSSES
from .goals import GOALS
from .rooms import contact,entry,title,walk
from .logic import grant,reachable


def origin(plan,key):
    route=plan.routes[key]
    src=AREAS[route.origin]
    return dict(area=key,destination=AREAS[key].name,entrance=route.origin,
                flight=src.name,group=src.group,requires=list(route.needs),
                shortcut=route.trick if route.shortcut else None)


def pickup(plan,check):
    reward=plan.rewards[check.id]
    detail=dict(id=check.id,room=check.room,
                location=title(check.room,plan.o),action=check.label,
                category=check.kind,needs=list(check.needs),reward=reward.label())
    if check.kind=="boss":detail["boss"]=BOSSES[plan.bosses[check.id]]
    if check.kind=="arena":detail["formation"]=plan.arena[int(check.id.rsplit(".",1)[1])-1]
    if check.id in plan.traps:detail["ambush"]=BOSSES.get(plan.traps[check.id],plan.traps[check.id])
    if check.kind=="shop":detail["price"]=plan.costs[check.id]
    if check.kind=="puzzle":detail["answer"]=plan.puzzles[check.id.rsplit(".",1)[1]]
    if check.kind=="game":detail["skip"]=plan.o["minigames"]!="Required"
    return detail


def sphere_details(plan):
    known=set(plan.party)|set(plan.o["inventory"])
    lookup={c.id:c for c in plan.checks}
    opened=set()
    for i,sphere in enumerate(plan.spheres):
        new=[k for k,r in plan.routes.items() if k not in opened and r.open(known)]
        opened.update(new)
        places=[]
        for key in sphere:
            c=lookup[key]
            data=pickup(plan,c)
            item=grant(known,plan.rewards[key].name)
            if item!=plan.rewards[key].name:data["unlocks"]=item
            places.append(dict(area=c.area,**data))
        yield dict(sphere=i,opened=[origin(plan,k) for k in new],checks=places)


def qualifying(plan,checks):
    """Recompute reachability after a removal. No spoiling via tracker metadata."""
    from .plan import ceilings
    opts=plan.o
    initial=set(plan.party)|set(opts["inventory"])
    owned,spheres,_=reachable(opts,checks,plan.routes,initial,plan.rewards)
    final=opts["reward"]=="Black Materia" or "heart" in opts["goals"]
    open_areas={k:v for k,v in plan.routes.items() if v.open(owned)}
    if final and "crater" not in open_areas:return
    if opts["showdown"] and "Cloud" not in owned:return
    live={k for sphere in spheres for k in sphere}
    counts=ceilings(opts,checks,owned,plan.rewards,open_areas,plan.bosses,live)
    goals=[g for g in opts["goals"] if GOALS[g].area in open_areas
           and all(counts[k]>=n for k,n in plan.targets(g).items())]
    if len(goals)<opts["required"]:return
    return spheres,goals[:opts["required"]],open_areas


def reduce_path(plan):
    """Prefer to discard fights and paid checks. This need not be a shortest path."""
    keep={c.id:c for c in plan.checks}
    def costly(c):
        return (c.kind in ("boss","arena") or c.id in plan.traps,
                c.kind in ("game","shop","puzzle"),AREAS[c.area].level,
                plan.rewards[c.id].kind not in ("key","hero"))
    for c in sorted(plan.checks,key=costly,reverse=True):
        remaining=[v for k,v in keep.items() if k!=c.id]
        if qualifying(plan,remaining):del keep[c.id]
    return qualifying(plan,list(keep.values()))


def walkthrough(plan):
    """Construct a reproducible route from the start through the final NPC."""
    if plan.o["race"]:raise ValueError("No private route in race mode")
    spheres,goals,accessible=reduce_path(plan)
    actions=[]
    visited=set()
    if plan.start in plan.routes:visited.add(plan.start)
    current=plan.start
    room=entry(current,plan.o) if current in AREAS else 72
    def step(action,area,**values):
        nonlocal current,room
        destination=values["check"]["room"] if action=="collect" else values["room"]
        departure=[]
        if current!=area:
            if current in AREAS:departure=walk(current,room,entry(current,plan.o),plan.o)+[0]
            room=entry(area,plan.o)
        directions=dict(departure=[title(n,plan.o) for n in departure],fly=current!=area,
                        exits=[title(n,plan.o) for n in walk(area,room,destination,plan.o)])
        actions.append(dict(step=len(actions)+1,action=action,**origin(plan,area),**directions,**values))
        visited.add(area)
        current,room=area,destination
    lookup={c.id:c for c in plan.checks}
    known=set(plan.party)|set(plan.o["inventory"])
    for index,sphere in enumerate(spheres):
        for k in sphere:
            c=lookup[k]
            item=grant(known,plan.rewards[k].name)
            step("collect",c.area,sphere=index,check=pickup(plan,c),obtained=item)
    quotas=Counter()
    for goal in goals:
        quotas|=Counter(plan.targets(goal))
    # Visits to the turn-in locations count on arrival. Include them before
    # any validation so the contract can never depend on a later report.
    def by_cost(k):
        return (k not in visited,k not in {GOALS[g].area for g in goals},AREAS[k].level,k)
    def visit(k,kind):
        room=contact(k,plan.o) if kind=="rumor" else entry(k,plan.o)
        step(kind,k,room=room,npc=AREAS[k].npc if kind=="rumor" else None)
    northern=[k for k in sorted(accessible,key=by_cost) if AREAS[k].group=="North"]
    for k in northern[:quotas["northern"]]:
        if k not in visited:visit(k,"visit")
    for k in sorted(accessible,key=by_cost)[:quotas["rumors"]]:visit(k,"rumor")
    for k in sorted(accessible,key=by_cost)[:quotas["visits"]]:
        if k not in visited:visit(k,"visit")
    for i,g in enumerate(goals):
        goal=GOALS[g]
        last=i==len(goals)-1
        reward="Final battle" if g=="heart" else plan.o["reward"]
        step("report",goal.area,goal=g,name=goal.name,requirements=plan.targets(g),
             room=contact(goal.area,plan.o),
             npc=goal.npc,number=i+1,reward=reward if last else None)
    if plan.o["reward"]=="Black Materia" or goals==["heart"]:
        step("final", "crater",npc=AREAS["crater"].npc,room=contact("crater",plan.o),
             boss="Safer-Sephiroth",solo=plan.o["showdown"],immediate=goals==["heart"])
    return dict(start=plan.start,dungeon_layout=plan.o["dungeon_layout"],party=plan.party,inventory=plan.o["inventory"],goals=goals,
                required=plan.o["required"],actions=actions)


# The explanations are in the language of the configurator. Area names,
# commands and items match the US game so players can find them in menus.
def flight(action):
    path=action["group"]+" / "+action["flight"]
    if action["entrance"]!=action["area"]:path+=" → "+action["destination"]
    if action["requires"]:
        gate=", ".join(action["requires"])
        if action["shortcut"]:gate+=" ou "+action["shortcut"]
        path+="   ["+gate+"]"
    return path


def describe(check):
    verb={"ground":"Ramasser","chest":"Ouvrir le coffre","shop":"Acheter le stock spécial",
          "npc":"Accomplir la mission locale","recruit":"Rencontrer le voyageur",
          "arena":"Remporter "+check["action"],"game":"Jouer à "+check["action"],
          "boss":"Battre "+check.get("boss",""),"puzzle":"Résoudre "+check["action"]}[check["category"]]
    if check.get("skip"):verb+=" ou choisir Skip"
    if "answer" in check:verb+=" ("+"  ".join(check["answer"])+")"
    if "price" in check:verb+=f' ({check["price"]} gils)'
    if "ambush" in check:verb+=" (piège, "+str(check["ambush"])+")"
    if check["needs"]:verb+=" avec "+", ".join(check["needs"])
    return check["location"]+" · "+verb+" → "+check["reward"]


def readable_route(log):
    route=log["playthrough"]
    lines=["PLANET’S ECHOES    /    "+log["hash"],"ITINÉRAIRE DE VICTOIRE    ·    SPOILERS","",
           "Équipe de départ    "+", ".join(route["party"]),
           "Départ    "+(AREAS[route["start"]].name if route["start"] in AREAS else "Highwind"),
           "Objectifs choisis    "+"  /  ".join(GOALS[k].name for k in route["goals"]),"",
           "Parle au pilote avec Rond et choisis Take the helm. Vole avec Rond et les flèches.",
           "Appuie sur Carré au nom de l’entrée, puis près de chaque flèche de sortie.",
           "Interagis avec Rond. Triangle → Echoes ouvre le tracker et la commande Rescue.",
           "Le trajet suppose que tu gagnes les combats indiqués. Prévois du temps pour les soins et l’équipement."]
    for a in route["actions"]:
        key=a["area"]
        if a["departure"]:lines.append("       Retour   "+" → ".join(a["departure"]))
        if a["fly"]:lines+=["","◆ "+flight(a)]
        if a["exits"]:lines.append("       Sorties  "+" → ".join(a["exits"]))
        if a["action"]=="collect":
            text=describe(a["check"])
            if a["check"]["reward"]=="Vehicle":text+=" ("+a["obtained"]+")"
        else:
            room=title(a["room"],route)
            if a["action"]=="visit":text="Entrer dans la région."
            elif a["action"]=="rumor":text=room+" · Écouter la rumeur de "+a["npc"]+"."
            elif a["action"]=="report":
                text=f'{room} · Valider {a["name"]} auprès de {a["npc"]} ({a["number"]}/{route["required"]})'
                if a["reward"]:text+=" → "+a["reward"]
            else:
                text="" if a["immediate"] else room+" · Parler à "+a["npc"]+". "
                text+="Battre "+a["boss"]+(" avec Cloud seul." if a["solo"] else ".")
        lines.append(f'  {a["step"]:03}   {text}')
    return "\n".join(lines)+"\n"


def readable_spheres(log):
    lines=["PLANET’S ECHOES    /    "+log["hash"],"SPHÈRES DE PROGRESSION    ·    SPOILERS","",
           "Chaque sphère contient les checks accessibles avant de prendre ses récompenses.",
           "Les emplacements devenus accessibles grâce à ces gains figurent à l’étape suivante."]
    for group in log["sphere_details"]:
        lines+=["",f'SPHÈRE {group["sphere"]}    ·    {len(group["checks"])} checks']
        if group["opened"]:
            lines+=["Nouvelles destinations"]+["  "+flight(s) for s in group["opened"]]
        for c in group["checks"]:
            text=describe(c)
            if "unlocks" in c:text+=" ("+c["unlocks"]+")"
            lines.append("  "+AREAS[c["area"]].name+" / "+text)
    return "\n".join(lines)+"\n"


def texts(log):
    if "playthrough" in log:yield "playthrough.txt",readable_route(log)
    if "sphere_details" in log:yield "spheres.txt",readable_spheres(log)
