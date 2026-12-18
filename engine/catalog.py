"""One catalogue for the form, rule validation, presets and seed files."""
from .data import *
from .goals import GOALS

SECTIONS={}
FIELDS={}
def group(name):
    global current
    current=name
    SECTIONS[name]=[]
def field(key,name,desc,kind,default,**meta):
    if key in FIELDS:raise KeyError(key)
    FIELDS[key]=dict(id=key,label=name,help=desc,kind=kind,default=default,**meta)
    SECTIONS[current].append(key)
def toggle(key,name,desc,default=False,**meta):field(key,name,desc,"bool",default,**meta)
def choice(key,name,options,desc,default=None,**meta):
    if isinstance(options,str):options=options.split("|")
    field(key,name,desc,"choice",options[0] if default is None else default,options=list(options),**meta)
def num(key,name,lo,hi,default,desc,step=1,unit="",**meta):
    field(key,name,desc,"number",default,min=lo,max=hi,step=step,unit=unit,**meta)
def subset(key,name,options,desc,default=(),**meta):
    field(key,name,desc,"set",list(default),options=list(options),**meta)
def toggles(rows):
    for row in rows:toggle(*row)

group("Victoire")
field("goals","Objectifs actifs","Choisis les missions disponibles puis le nombre de validations exigées.","goals",["shards"])
field("targets","Quotas des objectifs","Un compteur par objectif.","targets",{})
num("required","Validations requises",1,24,1,"Le dernier PNJ consulté remet la récompense globale.")
choice("reward","Récompense globale","Victory|Black Materia","Victoire directe auprès du dernier PNJ ou Matéria noire pour le combat final.")
toggle("random_goals","Random Objectives","Tire les objectifs dans ta sélection à la création. Le résultat reste fixe pour toute la partie.")
num("goal_count","Objectifs tirés",1,24,3,"Nombre Y du tirage. Le quota X ne doit pas dépasser Y.",when={"random_goals":True})
toggle("all_checks","100 % Locations","Le quota de Checks Completed suit exactement le nombre de checks actifs.")
num("hybrid_roster","Hybrid · recrues",0,9,4,"Héros différents recrutés.")
num("hybrid_checks","Hybrid · checks",0,500,40,"Emplacements validés.")
num("hybrid_bosses","Hybrid · boss",0,39,3,"Gardiens vaincus.")
toggle("showdown","Final Showdown","Cloud seul contre Sephiroth. Chaque allié recruté peut prier une fois. Avec Permadeath, la mort de Cloud termine la partie.")
toggle("zack_prayer","The Promised Prayer","Rencontre Zack. Sa rare prière change selon Legends Never Die et le fantôme de l’église.")

group("Exploration")
choice("dungeon_layout","Donjons","Original|Compact","Original conserve les salles, embranchements et détours des donjons avec les mécanismes déjà ouverts. Compact raccourcit les trajets entre les checks. Les objets clés de la seed restent nécessaires aux entrées.")
choice("logic","Logique","Glitchless|Glitch","Les raccourcis autorisés modifient le placement et la couleur des points du tracker.")
subset("tricks","Raccourcis autorisés",[a.glitch for a in AREAS.values() if a.glitch],"Chaque technique active peut entrer dans la solution de la seed.",[a.glitch for a in AREAS.values() if a.glitch],when={"logic":"Glitch"})
choice("entrances","Entrance Shuffle","Vanilla|Towns|Dungeons|Regional|By type|All|Decoupled","Mélange les liaisons du Highwind. En mode découplé, la liaison de retour est tirée séparément.")
toggle("mix_groups","Mix Entrance Pools","Autorise les passages croisés entre villes et donjons dans les pools compatibles.")
toggle("safe_start","Safe Start","Conserve au moins une escale de difficulté initiale dans les destinations libres.",True)
toggle("keep_final","Keep Final Entrance","Préserve la route de la grotte du Nord.",True)
subset("fixed_entrances","Entrées fixes",AREAS,"Conserve ces liaisons à leur place.")
choice("keycards","Shinra Keycards","Grouped|Separate","Un seul badge pour la tour et le canon, ou cinq cartes pour les différents étages.")
toggle("progressive_vehicles","Progressive Vehicles","Le premier véhicule donne le Buggy, puis le Tiny Bronco, le sous-marin et le Highwind.")
toggle("random_start","Random Starting Location","Commence sur une escale accessible choisie par la seed.")
choice("start_area","Point de départ",["Highwind"]+list(AREAS),"Choisis le pont du Highwind ou une escale ouverte.")
choice("minigames","Mini-games","Optional|None|Required","None remplace les épreuves par un trajet direct. La scène de la moto reste disponible.")
toggle("rumors","Rumeurs","Les témoins évoquent des régions sans donner la pièce. Les rumeurs suivent les entrées de la seed.",True)
toggle("hints","Indices des PNJ","Les habitants importants décrivent une piste liée aux objets clés.",True)
choice("encounters","Random Encounters","Off|On","État initial des rencontres ordinaires. Modifiable en jeu depuis Options.")
num("frequency","Fréquence",0,400,100,"Le réglage de fréquence s’applique quand les rencontres sont activées.",5,"%")
subset("include","Inclusion de lieux",AREAS,"Une liste vide autorise toutes les régions.")
subset("exclude","Exclusion de lieux",AREAS,"Ces régions et leurs checks disparaissent de la logique, des entrées et du tracker.")
subset("exclude_checks","Checks exclus",[],"Supprime seulement les emplacements indiqués.",dynamic="checks")

group("Équipe")
choice("start","Premier personnage",["Cloud","Random"]+list(HEROES[1:]),"Commence avec Cloud, un héros précis ou un tirage dans le pool.")
num("party_size","Maximum Party Size",1,3,3,"Limite active, y compris les combats de boss.")
num("start_count","Équipe initiale",1,3,1,"Les places supplémentaires sont tirées sans remplacement.")
num("starting_level","Starting Level",1,99,8,"Niveau de départ des héros.")
choice("recruitment_level","Recruitment Level","Average|Original|Highest|Random","Choix du niveau au moment du recrutement.")
choice("recruitment","Recrutement","Mixed|Locations|Chests","Utilise les lieux de rencontre, les coffres ou les deux.")
toggle("random_characters","Random Characters","Mélange l’identité des recrues aux emplacements compatibles.",True)
subset("excluded_characters","Character Exclusion",HEROES,"Ces héros sont entièrement retirés du pool.")
subset("restricted_characters","Character Restrictions",HEROES,"Réserve ces héros aux régions avancées.")
choice("duplicates","Duplicate Characters","Off|Recruit copies","Trois recrues supplémentaires donnent chacune +5 en Force et Vitalité au héros déjà trouvé, jusqu’à 255. Chaque héros garde une seule place et compte une seule fois.")
toggle("character_gating","Character Gating","Des récompenses annexes exigent un héros précis. Incompatible avec Permadeath.")
toggle("character_stats","Random Character Stats","Redistribue les statistiques des héros.")
toggle("permanent_party","Permanent Party","Les combattants qui rejoignent l’équipe active y restent.")
toggle("shared_exp","Shared EXP","Les héros recrutés en réserve gagnent autant d’EXP que les combattants.")
choice("exp_split","EXP Split","Full|Divide","Répartis l’EXP entre combattants ou donne le montant entier à chacun.")
choice("starting_equipment","Starting Equipment","Vanilla|Random|None","Équipement d’origine, tirage compatible ou départ sans bonus d’équipement.")
toggle("random_limits","Random Limit Breaks","Tire les techniques apprises par chaque héros.")
toggle("maximum_knowledge","Maximum Knowledge","Autorise des techniques d’autres héros dans le tirage.",when={"random_limits":True})
toggle("avalanche","For Avalanche!","Jessie soigne et renforce, Wedge attaque en zone et Biggs frappe une cible. Ce sont des soutiens automatiques.")
toggle("legends","Legends Never Die","Aerith survit et progresse comme les autres. Désactivé, sa scène du destin est conservée.",False,secret=True)
toggle("outfits","Wall Market Outfits","Costumes de la rencontre avec Don Corneo pour Cloud, Aerith et Tifa.")

group("Butin")
choice("equipment","Puissance des trésors","Unrestricted|Balanced|Progressive|Vanilla tier","Unrestricted autorise un équipement ultime dès le premier coffre. Progressive utilise la série de Progressive Items.")
toggle("progressive_items","Progressive Items","Les cinq premières trouvailles donnent des armures. Les lots d’armes aux étapes 6, 9 et 12 équipent les héros inclus, même ceux qui restent à recruter. Le reste de la série fournit armures et accessoires.")
num("monster_box","Monster-in-a-Box",0,100,5,"Proportion des coffres défendus par des ennemis ordinaires.",1,"%")
num("boss_box","Boss-in-a-Box",0,100,0,"Proportion des coffres défendus par un boss.",1,"%")
toggle("empty_chests","Empty Chests","Autorise des coffres vides parmi les récompenses secondaires.")
toggle("gil_chests","Random Gil Chests","Ajoute des bourses d’un montant variable.")
num("starting_gil","Gils de départ",0,9999999,500,"Bourse initiale.",1," gil")
field("inventory","Startup Inventory","Choisis objets, quantités, matérias, clés et véhicules de départ.","inventory",{})
num("exp","EXP",0,1000,100,"Pourcentage d’expérience par victoire.",5,"%")
num("ap","AP",0,1000,100,"Points de croissance des matérias.",5,"%")
num("gil","Gil",0,1000,100,"Pourcentage de gils gagnés au combat.",5,"%")
num("drop_rate","Drop",0,1000,100,"Multiplie la chance de butin, indépendamment du contenu.",5,"%")
toggles([
    ("drops","Random Drops","Redistribue le contenu des butins de combat."),
    ("steals","Random Steals","Redistribue les objets à voler."),
    ("morphs","Random Morphs","Redistribue les objets obtenus avec Morph."),
])
choice("steal_rate","Steal Success Rate","Vanilla|Improved|Guaranteed","Guaranteed réussit quand la cible possède encore un objet.")
num("rare_steal","Rare Steal Chance",0,100,10,"Part des vols réservée à la table rare quand le vol est mélangé.",1,"%")
toggle("reroll_battle","Randomize Every Battle","Retire les récompenses à chaque rencontre ordinaire.")
choice("boss_rewards","Boss Rewards","Vanilla|Random|Guaranteed","Récompenses du combat, distinctes du check du gardien.")

group("Matérias")
choice("materia_level","Materia Leveling","Instant|Fast|Vanilla|Slow|Very Slow|Never Level","Instant donne le niveau maximal. Fast divise les paliers d’AP par quatre.","Vanilla")
toggles([
    ("materia_slots","Random Materia Slots","Tire le nombre d’emplacements et de paires liées."),
    ("materia_growth","Random Materia Growth","Croissance nulle, simple, double ou triple selon l’équipement."),
    ("random_mp","Random MP Cost","Tire les coûts en MP des sorts."),
    ("enemy_skills","Random Enemy Skills","Redistribue les techniques apprises par Enemy Skill."),
    ("skill_locations","Random Enemy Skill Locations","Change les porteurs compatibles des techniques ennemies."),
    ("summons","Random Summons","Redistribue les pouvoirs associés aux invocations."),
    ("progressive_materia","Progressive Materia","Les copies d’une même matéria débloquent ses paliers. Incompatible avec Never Level."),
    ("no_duplication","No Materia Duplication","Une matéria maîtrisée ne produit plus de copie."),
])
subset("banned_materia","Banned Materia",sorted(MATERIA),"Retire ces matérias du pool et des cadeaux de départ.")

group("Combats")
toggle("bossmizer","Bossmizer","Mélange les boss entre les combats gardiens admissibles.",True)
toggle("enemizer","Enemizer","Mélange les formations ordinaires et celles des coffres.")
choice("scaling","Level Scaling","Location|Player|Hybrid|Vanilla","Location reprend le boss du lieu. Player suit le niveau moyen des combattants actifs, arrondi vers le bas. Hybrid combine les deux à parts égales et arrondit le niveau vers le haut. Vanilla garde la puissance de chaque ennemi.")
num("scale_bias","Écart de niveau",-20,30,0,"Ajouté au niveau des boss et des ennemis après le calcul. Le résultat reste entre 1 et 99. Cet écart affecte leurs statistiques de combat.",1)
num("boss_hp","Boss HP Multiplier",5,1000,100,"Appliqué après le calcul des PV. En Hybrid, 100 % conserve la moyenne des PV de référence du lieu et de ceux calculés selon ton équipe.",5,"%")
num("enemy_hp","Enemy HP Multiplier",5,1000,100,"Ajustement supplémentaire des HP ordinaires.",5,"%")
num("stat_variance","Random Enemy Stats",0,80,0,"Marge symétrique de variation par statistique.",5,"%")
toggles([
    ("weaknesses","Random Weaknesses","Mélange les points faibles élémentaires."),
    ("resistances","Random Resistances","Mélange résistances et absorptions."),
    ("status_immunities","Random Status Immunities","Redistribue les immunités aux altérations compatibles."),
    ("no_escape","No Escape","Interdit la fuite ordinaire. Sapphire conserve son exception."),
    ("free_escape","Free Escape","Fuite garantie des rencontres ordinaires."),
    ("free_sense","Free Sense","Sense disponible dès le départ."),
    ("boss_sense","Boss Sense","Autorise l’analyse des boss."),
    ("show_hp","Show Enemy HP","Affiche les HP ennemis."),
    ("show_cap","Show Damage Cap","Indique les dégâts qui atteignent le plafond."),
    ("break_damage","Break Damage Limit","Autorise les dégâts supérieurs à 9 999."),
    ("break_hp","Break HP Limit","Autorise les HP supérieurs à 9 999."),
])

group("Boutiques")
choice("shopsanity","Shopsanity","Free|Cheap|Affordable|Vanilla|Expensive|Extorsion","Prix des boutiques. Free rend les achats gratuits, Vanilla conserve les prix d’origine et les autres profils tirent les prix au hasard. Random Shop Inventory contrôle les articles vendus.","Vanilla")
choice("sell_price","Sell Price",["0","12.5","25","50","100"],"Pourcentage du prix d’achat à la revente.","50")
toggles([
    ("no_selling","No Selling","Désactive la revente."),
    ("no_shops","No Shops","Retire les achats et les checks de boutique."),
    ("random_shops","Random Shop Inventory","Tire les marchandises de chaque boutique à la génération de la seed, même avec les prix Vanilla. Activé dans les préréglages."),
    ("preserve_shop","Preserve Shop Type","Conserve les spécialités des vendeurs."),
    ("limited_stock","Limited Stock","Limite les quantités disponibles."),
    ("unique_shops","Unique Shops","Chaque boutique possède son propre assortiment."),
    ("exclude_ultimates","Exclude Ultimate Equipment","Les armes ultimes restent hors des boutiques."),
    ("key_shops","Key Items in Shops","Autorise les objets clés aux comptoirs spéciaux. Le générateur réserve le budget nécessaire."),
    ("character_shops","Characters in Shops","Permet de recruter un héros contre des gils."),
    ("healing_shop","Guaranteed Healing Shop","Garantit un vendeur de soins accessible dès le départ."),
    ("healing_items","Guaranteed Healing Items","Réserve une source de soins accessible même sans boutique."),
])

group("Événements")
toggles([
    ("battle_square","Random Battle Square","Mélange les adversaires et récompenses de l’arène."),
    ("fort_rewards","Random Fort Condor Rewards","Mélange le prix de la défense."),
    ("dig","Random Bone Village","Mélange le butin des fouilles."),
    ("safe","Random Safe Combination","Génère la combinaison et des indices correspondants au manoir."),
    ("piano","Random Piano Melody","Change la mélodie à retrouver à Nibelheim."),
    ("password","Random Shinra Password","Change le mot de passe de la tour et ses pistes."),
    ("rocket_code","Random Rocket Code","Change la séquence de déverrouillage de la fusée."),
    ("date","Random Date","Tire un partenaire du Gold Saucer parmi les recrues disponibles."),
    ("opening","Opening FMV","Propose la scène d’ouverture au lancement. Elle peut être passée.",True),
    ("bike","Cloud's Bike","Conserve la séquence d’évasion à moto avec choix de passer.",True),
    ("ending","Ending FMV","Propose la fin d’origine après la victoire.",True),
])

group("Confort")
toggles([
    ("always_run","Always Run","Course automatique dans les zones."),
    ("fast_field","Fast Field Movement","Accélère les déplacements dans les décors."),
    ("fast_world","Fast World Map","Accélère les trajets terrestres."),
    ("fast_battle","Fast Mode","Accélère la cadence des combats."),
    ("no_intro","No Battle Intro","Évite la transition tournoyante des combats."),
    ("instant_text","Instant Text","Affiche les messages instantanément."),
    ("skip_fanfare","Skip Victory Fanfare","Abrège la célébration de victoire."),
    ("fast_results","Fast Battle Results","Accélère les écrans d’EXP, d’AP et de gils."),
    ("short_supernova","Short Supernova","Récupère ces précieuses minutes de ta vie."),
    ("save_anywhere","Save Anywhere","Ajoute la sauvegarde aux menus des zones compatibles.",True),
    ("auto_save","Auto Save","Activée par défaut. Après une progression, sauvegarde au prochain passage sûr sur la carte mémoire 1, fichier 15. Modifiable dans Triangle → Echoes. Indisponible en Ironman ou No Saving.",True),
    ("phs_anywhere","PHS Anywhere","Modifie l’équipe hors combat dans les zones compatibles.",True),
    ("auto_sort","Auto Sort Inventory","Organise les objets après une acquisition."),
    ("chest_counter","Show Chest Counter","Affiche les coffres restants dans la région.",True),
    ("remember_cursor","Remember Cursor","Conserve la dernière sélection des menus."),
    ("skip_naming","Skip Naming","Utilise les noms originaux. Aerith conserve toujours son nom.",True),
    ("breeding","Instant Chocobo Breeding","Retire l’attente de l’élevage."),
])
choice("highwind_speed","Fast Highwind","1x|2x|3x|4x","Vitesse de vol du Highwind.")
choice("summon_length","Summon Animations","Normal|Short|Skip","Abrège ou retire les animations d’invocation.")
choice("limit_length","Limit Break Animations","Normal|Short|Skip","Abrège ou retire les animations des limites.")

group("Défis")
toggles([
    ("permadeath","Permadeath","Un héros tombé reste perdu après le combat. Incompatible avec les accès qui exigent un personnage."),
    ("solo","Solo Challenge","Un seul combattant, sans changement volontaire. Last Man Standing autorise une relève en cas de décès."),
    ("no_materia","No Materia","Retire l’utilisation des matérias."),
    ("no_summons","No Summons","Désactive les invocations."),
    ("no_items","No Items","Interdit les objets en combat."),
    ("no_healing","No Healing Items","Interdit les objets de soin en combat."),
    ("no_limits","No Limit Breaks","Désactive les limites."),
    ("no_equipment","No Equipment Changes","Verrouille l’équipement initial."),
    ("no_inns","No Inns","Retire les auberges."),
    ("ironman","Ironman","Une vie. Suspend quitte la partie et permet une seule reprise depuis le fichier 15. Désactive Auto Save."),
    ("no_saving","No Saving","Retire la sauvegarde normale."),
    ("glass_cannon","Glass Cannon","Double l’attaque de départ et réduit la défense au tiers."),
])
num("level_cap","Low Level",1,99,99,"Niveau maximal. 99 conserve le plafond normal.")

group("Secrets")
toggles([
    ("test_zero","Test 0","Le combat de test oublié peut refaire surface."),
    ("silver","Silver Chocobo","Une rumeur mène à un chocobo argenté."),
    ("sapphire","Sapphire Weapon","Rencontre extrêmement rare, même sans combats aléatoires. Fuite toujours permise. Récompense Supernova."),
    ("red_army","Red Chocobo Army","Clin d’œil à Stormblood. Bataille très rare et sans fuite pour la Masamune."),
    ("sephiroth","The Figurines","Retrouve les figurines puis cherche Sephiroth en ville. Ajoute Dis Pair au pool. Incompatible avec Final Showdown."),
    ("turks","My Uncle Works at Squaresoft","Démasque les clones de la Shinra pour recruter les Turks. Seules les rumeurs peuvent te guider."),
    ("excalibur","Excalibur","Change Ultima Weapon en Excalibur."),
    ("chair","The Chair","Ajoute une chaise équipable par Aerith au butin."),
])
group("Wacky Modes")
toggles([
    ("frogs","Frog Fantasy VII","L’équipe commence en grenouille."),
    ("one_hp","One HP Wonder","Un seul HP maximum par personnage."),
    ("materia_addict","Materia Addict","Interdit les attaques physiques."),
    ("no_magic","No Magic Allowed","Interdit la magie."),
    ("pacifist","Pacifist","La victoire ne nécessite aucun combat."),
    ("lava","The Floor is Lava","Chaque déplacement consomme des HP."),
    ("price_of_life","The Price of Life","Chaque dégât coûte des gils."),
    ("last_standing","Last Man Standing","Permadeath avec relève par les réservistes vivants. Après une défaite, le combat reste à refaire. Avec Final Showdown, la mort de Cloud met fin à la partie."),
    ("tonberries","Oops! All Tonberries","Les rencontres compatibles deviennent des Tonberries."),
    ("all_weapons","Oops! All WEAPONS","Les gardiens compatibles deviennent des WEAPONS."),
    ("chair_only","Chair Only","Aerith et sa chaise contre le monde entier."),
    ("turks_everywhere","The Turks Are Everywhere","Les Turks peuvent intervenir dans les combats ordinaires."),
])
num("tax","Shinra Tax",0,100,0,"Part des gains en gils confisquée après chaque combat.",5,"%")

group("Tracker et rendu")
toggles([
    ("map_tracker","Map Tracker","Accès à la carte des checks depuis le jeu.",True),
    ("character_tracker","Character Tracker","Héros trouvés et manquants. Les rencontres secrètes restent absentes.",True),
    ("boss_tracker","Boss Tracker","Suit les combats disponibles, repérés et remportés.",True),
    ("minimap","Minimap","Repère l’emplacement actuel et les checks locaux.",True),
    ("random_music","Random Music","Mélange les morceaux indépendamment du gameplay."),
    ("palettes","Random Palettes","Redistribue les couleurs des décors."),
])
field("cosmetic_seed","Cosmetic Seed","Sépare la musique et les couleurs des placements.","text","")
choice("fixes","Correctifs","Vanilla|Recommended|Custom","Préserve les techniques exigées par la logique de progression.","Recommended")
subset("custom_fixes","Corrections individuelles",["Magic Defense","W-Item","Damage","Status","Overflow"],"Défense magique des armures, remboursement W-Item, calcul des dégâts, Darkness sur les ennemis et débordement de la variation aléatoire.",when={"fixes":"Custom"})

group("Course et partage")
toggle("race","Race Mode","Masque les placements, le chemin et les journaux de progression.")
toggle("mystery","Mystery Seed","Tire les paramètres pondérés à la génération.")
field("weights","Weighted Settings","Renseigne les poids relatifs des valeurs autorisées pour chaque option.","weights",{})
choice("spoilers","Spoiler Log","Off|Partial|Full","Téléchargement privé des placements. Indisponible en course.")
num("reveal","Partial Spoiler Log",1,100,25,"Part des placements révélés.",1,"%",when={"spoilers":"Partial"})
subset("spoiler_types","Catégories visibles",["item","materia","hero","key","boss","entrance"],"Une liste vide inclut toutes les catégories permises.")
toggle("playthrough","Playthrough Log","Inclut un chemin de progression calculé.")
toggle("spheres","Sphere Log","Affiche les emplacements atteignables par étape logique.")
field("plando","Plando","Fixe des récompenses, des boss ou des entrées avant le tirage.","plando",{})

DEFAULTS={k:v["default"] for k,v in FIELDS.items()}

