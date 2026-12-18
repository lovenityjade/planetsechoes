"""Victory contracts. Progress and validation are separate, including for X of Y."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Goal:
    id:str
    name:str
    fr:str
    desc:str
    area:str
    npc:str
    target:int=1
    maximum:int=1
    combat:bool=False

def goal(*args,**kwargs):
    return Goal(*args,**kwargs)

GOALS = {g.id:g for g in (
    goal("shards","Planet Shards","Éclats de la Planète","Rapporte les éclats à Bugenhagen dans son observatoire. Choisis la victoire directe pour finir sans affronter Sephiroth.","cosmo","Bugenhagen",12,60),
    goal("huge","Huge Materia","Les quatre géantes","Réunis les quatre Méga-Matérias distinctes. Fais-les résonner dans le planétarium.","cosmo","Bugenhagen",4,4),
    goal("roster","Characters Recruited","Équipage au complet","Recrute des héros distincts. Les héros de départ et Aerith déjà recrutée restent au registre après leur mort.","slums","Marlene",6,9),
    goal("checks","Checks Completed","Tour du monde","Valide un nombre de checks uniques. Les emplacements désactivés sortent du total.","kalm","Kalm Traveler",50,500),
    goal("bosses","Bosses Defeated","Tableau de chasse","Vaincs des gardiens distincts. Les combats rejoués et les pièges ne comptent pas deux fois.","fort","Commander",6,39,True),
    goal("weapons","Weapon Hunt","La chasse aux WEAPONS","Vaincs Ultimate, Diamond, Ruby et Emerald selon le quota. Sapphire reste facultative.","weapons","Pilot",4,4,True),
    goal("visits","World Explorer","Les yeux de Gaïa","Pose le pied dans des régions différentes, même si leurs entrées ont changé.","farm","Choco Billy",15,41),
    goal("chests","Treasure Hunter","Chasseur de trésors","Ouvre des coffres distincts. Les coffres vides comptent aussi.","corel","Corel elder",20,140),
    goal("ground","Field Research","À même le sol","Ramasse des trésors au sol dans les décors du monde.","bone","Foreman",15,120),
    goal("summons","Call of the Planet","L’appel des invocations","Trouve différentes matérias d’invocation. Les exemplaires doubles ne comptent qu’une fois.","temple","Ancient",5,16),
    goal("relics","Ancient Relics","Le marché du voyageur","Retrouve le Guide Book, la Desert Rose et la Earth Harp puis retrouve le voyageur.","kalm","Kalm Traveler",3,3),
    goal("jenova","Reunion","Réunion","Élimine les incarnations de Jenova. Le combat suit le boss réel après mélange.","altar","Keeper",3,4,True),
    goal("pagoda","Five Floors","Les cinq étages","Libère les étages de la pagode et présente-toi à Godo. Les gardiens peuvent changer.","pagoda","Godo",5,5,True),
    goal("reactors","Mako Shutdown","Couper le courant","Désactive les réacteurs 1 et 5 en vainquant leurs gardiens.","reactor","Biggs",2,2,True),
    goal("midgar","Saving Midgar","Le dernier raid","Sécurise les combats du tunnel, du Sister Ray et de la plateforme de Hojo.","raid","Reeve",3,3,True),
    goal("vehicles","Full Throttle","Le tour des garages","Retrouve le Buggy, le Tiny Bronco, le sous-marin et le Highwind.","rocket","Shera",4,4),
    goal("keys","Key Collector","Porte-clés","Réunis des clés distinctes, y compris les Méga-Matérias et les clés de départ. Pour viser 20, sépare les cartes Shinra et choisis la victoire directe.","tower","Mayor Domino",8,20),
    goal("materia","Materia Collection","Collection de matérias","Ramasse des matérias dans les lieux de la seed. Les exemplaires trouvés comptent individuellement.","mine","Miner",12,75),
    goal("games","Arcade Champion","Roi de l’arcade","Termine des épreuves différentes dans les lieux signalés. Le score est libre.","saucer","Dio",3,6),
    goal("battle","Battle Square","L’arène du Gold Saucer","Remporte les manches de l’arène. Les adversaires dépendent du réglage Battle Square.","saucer","Dio",4,8,True),
    goal("rumors","Word of Mouth","De bouche en bouche","Écoute les rumeurs de témoins différents. Aucun recrutement secret n’est nécessaire.","market","Don Corneo",7,41),
    goal("northern","Northern Lights","Les lumières du Nord","Explore les régions du nord, du village des ossements à la grotte du cratère.","snow","Gast's assistant",6,9),
    goal("reports","Field Missions","Au service de Gaïa","Rends service aux habitants de différentes régions. Un rapport par région.","junon","Priscilla",6,41),
    goal("hybrid","Hybrid","La voie du stratège","Atteins chacun des quotas configurés en recrutement, checks et boss, puis rapporte le tout.","rocket","Shera"),
    goal("heart","Heart of the Crater","Au cœur du Cratère","Objectif exclusif. Trouve la Matéria noire dans le pool, parle au chef d’expédition et affronte Sephiroth.","crater","Expedition chief"),
)}

# Quotas are compiled to the same counters used by native scripts and the web tracker.
def requirements(options,goal_id,total=None):
    if goal_id=="hybrid":
        return {name:options["hybrid_"+name] for name in ("roster","checks","bosses") if options["hybrid_"+name]}
    value=options["targets"].get(goal_id,GOALS[goal_id].target)
    if goal_id=="checks" and options["all_checks"] and total is not None:value=total
    return {goal_id:value}

def goal_text(options,goal_id,total):
    g=GOALS[goal_id]
    return " + ".join(f"{n} {GOALS[k].name}" if GOALS[k].maximum>1 else g.name for k,n in requirements(options,goal_id,total).items())

