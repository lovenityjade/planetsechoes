"""Verify the generated reward order independently of the placement solver.

This covers progression logic. It does not assert battle balance or emulate
individual controller inputs. The separate disc audit checks field geometry.
"""
from collections import Counter
from .data import AREAS, BOSSES, HEROES, HUGE, JENOVA, KEYS, PAGODA, RELICS, SUMMONS, VEHICLES, WEAPONS
from .goals import GOALS
from .settings import require

def verify(plan):
    o=plan.o
    checks={c.id:c for c in plan.checks}
    require(len(checks)==len(plan.checks) and checks.keys()==plan.rewards.keys(),
            "Liste de récompenses incohérente.")
    require({r.origin for r in plan.routes.values()}==plan.routes.keys() and
            all(r.target==k and (r.back=="Highwind" or r.back in plan.routes) for k,r in plan.routes.items()),
            "Une entrée ou une sortie est orpheline.")
    require(all(not r.shortcut or o["logic"]=="Glitch" and r.trick in o["tricks"] for r in plan.routes.values()),
            "Un raccourci est interdit par les règles.")
    require(set(plan.bosses)=={c.id for c in plan.checks if c.kind=="boss"} and
            set(plan.bosses.values())<=BOSSES.keys(),"Gardien manquant ou invalide.")
    require(set(plan.costs)=={c.id for c in plan.checks if c.kind=="shop"} and
            all(0<=n<=65535 for n in plan.costs.values()),"Stock spécial incomplet.")
    require(all(c.area in plan.routes and c.room in dict(AREAS[c.area].rooms) for c in plan.checks),
            "Un check dépend d’une zone absente.")
    require(not o["pacifist"] or not plan.traps,"Une embuscade bloque le parcours pacifiste.")
    known=set(plan.party)|set(o["inventory"])
    def accessible(area):
        r=plan.routes[area]
        return r.shortcut or all(k in known for k in r.needs)
    require(plan.start=="Highwind" or plan.start in plan.routes and accessible(plan.start),
            "La case de départ est verrouillée.")
    seen=set()
    defeated=set()
    totals=Counter()
    kinds={"ground":"ground","chest":"chests","npc":"reports","arena":"battle",
           "game":"games","boss":"bosses"}
    for stage,ids in enumerate(plan.spheres,1):
        require(ids and len(set(ids))==len(ids) and set(ids)<=checks.keys()-seen,
                "Check répété ou absent du parcours.")
        # No pickup may unlock itself or a different check in this same sphere.
        for loc in ids:
            c=checks[loc]
            require(accessible(c.area) and all(k in known for k in c.needs),
                    f"Accès circulaire détecté à l’étape {stage}.")
            require(not o["pacifist"] or c.kind not in ("arena","boss"),
                    "Combat obligatoire en mode pacifiste.")
            if c.kind=="puzzle":
                require(bool(plan.puzzles.get(loc.rsplit(".",1)[-1])),"Indice de puzzle absent.")
        for loc in ids:
            seen.add(loc)
            c=checks[loc]
            item=plan.rewards[loc]
            if c.kind in kinds:totals[kinds[c.kind]]+=1
            if c.kind=="boss":
                defeated.add(plan.bosses[loc])
                totals["pagoda"]+=c.guardian in PAGODA
                totals["reactors"]+=c.guardian in (324,364)
                totals["midgar"]+=c.area=="raid"
            totals["shards"]+=item.name=="Planet Shard"
            totals["materia"]+=item.kind=="materia"
            if item.name=="Vehicle":
                level=len(known.intersection(VEHICLES))
                require(level<len(VEHICLES),"Véhicule progressif excédentaire.")
                known.add(VEHICLES[level])
            else:known.add(item.name)
    require(all(o["pacifist"] and checks[k].kind in ("boss","arena") for k in checks.keys()-seen),
            "Un check obligatoire n’a aucun chemin.")
    require(all(accessible(k) for k in plan.routes),"Une région reste inaccessible.")
    for k,group in (("roster",HEROES),("vehicles",VEHICLES),("keys",KEYS),("huge",HUGE),
                    ("relics",RELICS),("summons",SUMMONS)):
        totals[k]=len(known.intersection(group))
    totals.update(checks=len(seen),visits=len(plan.routes),heart=int("Black Materia" in known),
                  northern=sum(AREAS[k].group=="North" for k in plan.routes),
                  rumors=len(plan.routes) if o["rumors"] else 0,
                  weapons=len(defeated.intersection(WEAPONS)),jenova=len(defeated.intersection(JENOVA)))
    require(all(totals[k]==v for k,v in plan.ceilings.items()),"Désaccord sur les compteurs de progression.")
    approved=set()
    for g in o["goals"]:
        require(GOALS[g].area in plan.routes and accessible(GOALS[g].area),
                "Le PNJ qui valide un objectif est inaccessible.")
        require(all(totals[k]>=n for k,n in plan.targets(g).items()),"Objectif impossible à valider.")
        approved.add(g)
    require(len(approved)>=o["required"],"Nombre de rapports insuffisant.")
    reward=o["reward"]=="Black Materia"
    require(sum(v.name=="Black Materia" for v in plan.rewards.values())==int(not reward),
            "Distribution incohérente de la Matéria noire.")
    if reward:known.add("Black Materia")
    if reward or "heart" in approved:
        require("Black Materia" in known and "crater" in plan.routes and accessible("crater"),
                "Aucun chemin vers la finale.")
        require(not o["showdown"] or "Cloud" in known,"Cloud est inaccessible pour le duel.")
    # Race-safe. Never include sphere contents, hidden actors or entrance pairs.
    return {"progression":True,"objectives":len(approved),"return_routes":len(plan.routes)}
