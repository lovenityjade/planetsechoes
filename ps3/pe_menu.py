"""Button-driven PE2 settings browser, independent of the display backend."""
import json
import re
from pathlib import Path
from time import time_ns

from engine.catalog import FIELDS, SECTIONS
from engine.data import AREAS
from engine.goals import GOALS
from engine.settings import DIFFICULTIES, LENGTHS, HOURS, RACE_PRIVATE, Invalid, envelope
from pe_settings import Editor

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .@+'#-_"
HOME = ("seed", "preset", "rules", "save", "load", "language", "build")
TITLES = {
    "home": ("Seed desk", "Configuration"),
    "gil_amount": ("Starting gil", "Gils de départ"),
    "gil_find": ("Find a gil amount", "Trouver un montant"),
    "race_preset": ("Apply preset", "Appliquer le préréglage"),
    "race_exit": ("Leave Race Mode?", "Quitter le mode course ?"),
    "keep_race": ("Keep Race Mode", "Garder le mode course"),
    "leave_race": ("Turn off and reveal seed", "Désactiver et afficher la seed"),
    "privacy": ("Race Mode", "Mode course"),
    "hide": ("Keep hidden", "Garder masqué"),
    "show": ("Show and edit", "Afficher et modifier"),
    "seed": ("Seed name", "Nom de la seed"),
    "preset": ("Presets", "Préréglages"),
    "rules": ("Game rules", "Règles du jeu"),
    "save": ("Save a copy", "Enregistrer une copie"),
    "load": ("Load a seed", "Charger une seed"),
    "language": ("Language", "Langue"),
    "verify": ("Check a disc", "Vérifier un disque"),
    "build": ("Discs", "Disques"),
    "level": ("Difficulty", "Difficulté"),
    "length": ("Duration", "Durée"),
    "apply": ("Apply preset", "Appliquer"),
    "items": ("Items", "Objets"),
    "characters": ("Characters", "Personnages"),
    "bosses": ("Bosses", "Boss"),
    "entrances": ("Entrances", "Entrées"),
}


# Keep every serialized identifier and US game name intact. Only translate
# presentation strings, using the owning field to disambiguate values.
FR_LABELS = {
    "Wacky Modes": "Modes déjantés",
    "random_goals": "Tirage des objectifs", "all_checks": "Tous les emplacements",
    "hybrid_roster": "Stratège · recrues", "hybrid_checks": "Stratège · checks",
    "hybrid_bosses": "Stratège · boss", "showdown": "Duel final", "zack_prayer": "La prière promise",
    "entrances": "Mélange des entrées", "mix_groups": "Croiser villes et donjons",
    "safe_start": "Départ sécurisé", "keep_final": "Conserver l’entrée finale",
    "keycards": "Cartes Shinra", "progressive_vehicles": "Véhicules progressifs",
    "random_start": "Départ aléatoire", "minigames": "Mini-jeux", "encounters": "Rencontres aléatoires",
    "party_size": "Taille maximale de l’équipe", "starting_level": "Niveau initial",
    "recruitment_level": "Niveau des recrues", "random_characters": "Recrues aléatoires",
    "excluded_characters": "Personnages exclus", "restricted_characters": "Recrues difficiles d’accès",
    "duplicates": "Personnages en double", "character_gating": "Accès liés aux personnages",
    "character_stats": "Statistiques aléatoires", "permanent_party": "Équipe permanente",
    "shared_exp": "EXP en réserve", "exp_split": "Partage de l’EXP",
    "starting_equipment": "Équipement initial", "random_limits": "Limites aléatoires",
    "maximum_knowledge": "Limites des autres héros", "avalanche": "Pour Avalanche !",
    "legends": "Les légendes survivent", "outfits": "Tenues de Wall Market",
    "progressive_items": "Objets progressifs", "monster_box": "Monstres en coffre",
    "boss_box": "Boss en coffre", "empty_chests": "Coffres vides", "gil_chests": "Gils en coffre aléatoires",
    "inventory": "Inventaire initial", "gil": "Gils", "drop_rate": "Chance de butin",
    "drops": "Butin aléatoire", "steals": "Vols aléatoires", "morphs": "Objets de Morph aléatoires",
    "steal_rate": "Réussite du vol", "rare_steal": "Chance de vol rare",
    "reroll_battle": "Tirage à chaque combat", "boss_rewards": "Récompenses des boss",
    "materia_level": "Progression des matérias", "materia_slots": "Emplacements aléatoires",
    "materia_growth": "Croissance aléatoire", "random_mp": "Coût en MP aléatoire",
    "enemy_skills": "Talents ennemis aléatoires", "skill_locations": "Sources des talents ennemis",
    "summons": "Invocations aléatoires", "progressive_materia": "Matérias progressives",
    "no_duplication": "Sans copie à la maîtrise", "banned_materia": "Matérias exclues",
    "bossmizer": "Mélange des boss", "enemizer": "Mélange des ennemis",
    "scaling": "Adaptation du niveau", "boss_hp": "PV des boss", "enemy_hp": "PV des ennemis",
    "stat_variance": "Variation des stats ennemies", "weaknesses": "Faiblesses aléatoires",
    "resistances": "Résistances aléatoires", "status_immunities": "Immunités aléatoires",
    "no_escape": "Fuite interdite", "free_escape": "Fuite garantie", "free_sense": "Analyse gratuite",
    "boss_sense": "Analyse des boss", "show_hp": "Afficher les PV ennemis",
    "show_cap": "Afficher les dégâts plafonnés", "break_damage": "Dépasser 9 999 dégâts",
    "break_hp": "Dépasser 9 999 PV", "shopsanity": "Prix des boutiques",
    "sell_price": "Prix de revente", "no_selling": "Vente interdite", "no_shops": "Achats interdits",
    "random_shops": "Articles aléatoires", "preserve_shop": "Garder les spécialités",
    "limited_stock": "Stock limité", "unique_shops": "Boutiques uniques",
    "exclude_ultimates": "Exclure les objets ultimes", "key_shops": "Objets clés en vente",
    "character_shops": "Recrutement en boutique", "healing_shop": "Boutique de soins garantie",
    "healing_items": "Soins garantis", "battle_square": "Arène aléatoire",
    "fort_rewards": "Butin aléatoire au Fort Condor", "dig": "Fouilles aléatoires",
    "safe": "Combinaison aléatoire", "piano": "Mélodie aléatoire", "password": "Mot de passe Shinra aléatoire",
    "rocket_code": "Code de la fusée aléatoire", "date": "Rendez-vous aléatoire",
    "opening": "Cinématique d’ouverture", "bike": "Moto de Cloud", "ending": "Cinématique de fin",
    "always_run": "Course automatique", "fast_field": "Marche rapide",
    "fast_world": "Carte du monde accélérée", "fast_battle": "Combats accélérés",
    "no_intro": "Sans intro de combat", "instant_text": "Texte instantané",
    "skip_fanfare": "Passer la fanfare", "fast_results": "Résultats accélérés",
    "short_supernova": "Supernova abrégée", "save_anywhere": "Sauvegarder partout",
    "auto_save": "Sauvegarde automatique", "phs_anywhere": "PHS partout",
    "auto_sort": "Tri automatique", "chest_counter": "Compteur de coffres",
    "remember_cursor": "Mémoriser le curseur", "skip_naming": "Garder les noms",
    "breeding": "Élevage instantané", "highwind_speed": "Vitesse du Highwind",
    "summon_length": "Animations d’invocation", "limit_length": "Animations des limites",
    "permadeath": "Mort permanente", "solo": "Défi solo", "no_materia": "Sans matérias",
    "no_summons": "Sans invocations", "no_items": "Sans objets", "no_healing": "Sans objets de soin",
    "no_limits": "Sans limites spéciales", "no_equipment": "Équipement fixe",
    "no_inns": "Sans auberges", "ironman": "Vie unique", "no_saving": "Sans sauvegarde",
    "glass_cannon": "Canon de verre", "level_cap": "Niveau plafonné",
    "silver": "Chocobo argenté", "sapphire": "Arme de saphir", "red_army": "Armée de chocobos rouges",
    "sephiroth": "Les figurines", "turks": "Mon oncle bosse chez Squaresoft", "chair": "La chaise",
    "frogs": "Final Grenouille VII", "one_hp": "Un seul PV", "materia_addict": "Accro aux matérias",
    "no_magic": "Magie interdite", "pacifist": "Pacifiste", "lava": "Le sol est en lave",
    "price_of_life": "Le prix de la vie", "last_standing": "Dernier survivant",
    "tonberries": "Que des Tonberries !", "all_weapons": "Que des ARMES !",
    "chair_only": "La chaise ou rien", "turks_everywhere": "Des Turks partout", "tax": "Taxe Shinra",
    "map_tracker": "Suivi sur la carte", "character_tracker": "Suivi des recrues",
    "boss_tracker": "Suivi des boss", "minimap": "Mini-carte", "random_music": "Musiques aléatoires",
    "palettes": "Palettes aléatoires", "cosmetic_seed": "Seed d’apparence",
    "race": "Mode course", "mystery": "Seed mystère", "weights": "Poids du tirage",
    "spoilers": "Journal des révélations", "reveal": "Part révélée",
    "playthrough": "Guide de progression", "spheres": "Étapes de progression", "plando": "Placements manuels",
}

FR_VALUES = {
    "Victory": "Victoire", "Black Materia": "Matéria noire",
    "Glitchless": "Sans glitch", "Glitch": "Avec glitches",
    "Vanilla": "D’origine", "Towns": "Villes", "Dungeons": "Donjons",
    "Regional": "Par région", "By type": "Par type", "All": "Toutes", "Decoupled": "Découplées",
    "Grouped": "Groupées", "Separate": "Séparées", "Optional": "Facultatifs", "None": "Aucun",
    "Required": "Obligatoires", "Off": "Non", "On": "Oui", "Random": "Au hasard",
    "Average": "Moyenne", "Highest": "Maximum", "Mixed": "Mixte", "Locations": "Lieux",
    "Chests": "Coffres", "Recruit copies": "Autoriser les doubles",
    "Full": "Intégral", "Divide": "Répartir", "Unrestricted": "Sans restriction",
    "Balanced": "Équilibré", "Progressive": "Progressif", "Vanilla tier": "Palier d’origine",
    "Improved": "Améliorée", "Guaranteed": "Garanti", "Instant": "Immédiate",
    "Fast": "Rapide", "Slow": "Lente", "Very Slow": "Très lente", "Never Level": "Bloquée",
    "Location": "Lieu", "Player": "Équipe", "Hybrid": "Hybride",
    "Free": "Gratuit", "Cheap": "Bon marché", "Affordable": "Abordable", "Expensive": "Cher",
    "Short": "Abrégées", "Skip": "Passer", "Recommended": "Recommandés", "Custom": "Au choix",
    "Partial": "Partiel", "Magic Defense": "Défense magique", "Damage": "Dégâts",
    "Status": "États", "Overflow": "Dépassements", "item": "Objet", "materia": "Matéria",
    "hero": "Héros", "key": "Objet clé", "boss": "Boss", "entrance": "Entrée",
    "Sector gate skip": "Porte du secteur", "Stairwell skip": "Escalier", "Ropeway skip": "Téléphérique",
    "Mansion clip": "Traversée du manoir", "Forest skip": "Forêt", "Glacier descent": "Descente du glacier",
}

FR_HELP = {
    "auto_save": "Après une progression, sauvegarde au prochain passage sûr sur la carte 1, fichier 15. Modifiable dans Triangle puis Echoes. Indisponible en vie unique ou sans sauvegarde.",
    "character_gating": "Des récompenses annexes exigent un héros précis. Incompatible avec la mort permanente.",
    "random_shops": "Tire les marchandises à la création de la seed, même avec les prix d’origine. Activé dans les préréglages.",
    "sephiroth": "Retrouve les figurines puis cherche Sephiroth en ville. Ajoute Dis Pair au butin. Incompatible avec le duel final.",
    "last_standing": "Mort permanente avec relève par les réservistes vivants. Après une défaite, le combat reste à refaire. En duel final, la mort de Cloud met fin à la partie.",
    "all_checks": "Le quota de checks suit le nombre d’emplacements actifs.",
    "showdown": "Cloud seul contre Sephiroth. Chaque allié recruté peut prier une fois. En mort permanente, perdre Cloud termine la partie.",
    "zack_prayer": "Rencontre Zack. Sa rare prière dépend de la survie d’Aerith et du fantôme de l’église.",
    "minigames": "Choisis Aucun pour passer les épreuves. La scène de la moto reste disponible.",
    "equipment": "Sans restriction autorise un équipement ultime dès le premier coffre. Progressif suit les paliers des objets progressifs.",
    "materia_level": "Immédiate donne le niveau maximal. Rapide divise les paliers d’AP par quatre.",
    "progressive_materia": "Les copies débloquent les paliers de la matéria. Incompatible avec une progression bloquée.",
    "scaling": "Lieu reprend le niveau du boss local. Équipe utilise le niveau moyen arrondi vers le bas. Hybride fait la moyenne des deux, arrondie vers le haut. D’origine garde la puissance initiale.",
    "shopsanity": "Gratuit met les prix à zéro. D’origine conserve les prix du jeu. Les autres profils tirent les prix au hasard. Articles aléatoires contrôle le contenu.",
}


FR_ERRORS = {
    "Race Mode": "Quitte le mode course pour modifier cette règle.",
    "Heart of the Crater": "Au cœur du Cratère se joue seul.",
    "Heart of the Crater se joue seul, hors tirage aléatoire.": "Au cœur du Cratère se joue seul, sans tirage.",
    "Permadeath et Character Gating sont incompatibles.": "Désactive les accès liés aux personnages pour jouer en mort permanente.",
    "Progressive Materia et Never Level sont incompatibles.": "Les matérias progressives sont incompatibles avec la progression bloquée.",
    "Free Escape et No Escape sont incompatibles.": "Choisis entre la fuite garantie et la fuite interdite.",
    "No Shops interdit les achats obligatoires et les boutiques garanties.": "Si les achats sont interdits, désactive les objets clés en vente, le recrutement en boutique et la boutique de soins garantie.",
    "Maximum Knowledge nécessite Random Limit Breaks.": "Active les limites aléatoires pour apprendre les limites des autres héros.",
    "La prière de Zack requiert Final Showdown.": "Active le duel final pour la prière de Zack.",
    "Sephiroth recrutable est incompatible avec Final Showdown.": "Désactive Les figurines pour jouer le duel final.",
    "Final Showdown nécessite une finale contre Sephiroth.": "Pour le duel final, choisis la récompense Matéria noire ou l’objectif Au cœur du Cratère.",
    "Cloud doit pouvoir être recruté pour Final Showdown.": "Retire Cloud des personnages exclus pour le duel final.",
    "Un défi solo avec Final Showdown impose Cloud au départ.": "Commence avec Cloud pour un défi solo avec duel final.",
    "Le défi solo avec Aerith requiert Legends Never Die.": "Active Les légendes survivent pour jouer en solo avec Aerith.",
    "Materia Addict requiert la magie, les matérias et Fire.": "Accro aux matérias nécessite la magie, les matérias et Fire.",
    "No Materia exclut les pouvoirs et techniques liés aux matérias.": "Sans matérias, désactive les options d’analyse gratuite, de matérias progressives, de talents ennemis et de mélange des invocations.",
    "Free Sense nécessite Sense.": "Retire Sense des matérias exclues pour utiliser l’analyse gratuite.",
    "Pacifist interdit les objectifs de combat.": "Retire les objectifs de combat pour jouer en mode pacifiste.",
    "Pacifist nécessite une victoire directe.": "Choisis la récompense Victoire pour jouer en mode pacifiste.",
    "100 % Locations avec boss requiert des combats.": "Désactive Tous les emplacements en mode pacifiste avec des boss.",
    "Pacifist nécessite des mini-jeux facultatifs ou désactivés.": "En mode pacifiste, rends les mini-jeux facultatifs ou désactive-les.",
    "Hybrid doit avoir au moins un quota positif.": "Fixe au moins un quota positif pour La voie du stratège.",
}

FR_NPCS = {
    "Kalm Traveler": "Voyageur de Kalm", "Commander": "Commandant", "Pilot": "Pilote",
    "Corel elder": "Doyen de Corel", "Foreman": "Contremaître", "Ancient": "Ancien",
    "Keeper": "Gardien", "Mayor Domino": "Maire Domino", "Miner": "Mineur",
    "Gast's assistant": "Assistant de Gast", "Expedition chief": "Chef d’expédition",
}


class Menu:
    def __init__(self, directory, labels=None, tracks=None):
        self.tracks = Path(tracks or "/dev_hdd0/PSXISO")
        self.directory = Path(directory)
        self.en = labels or json.loads(Path(__file__).with_name("en.json").read_bytes())
        self.fr = False
        self.editor = Editor(self.roll())
        self.stack = []
        self.message = ""
        self.last_disc = None
        self.out_of_memory = False
        self.open("home")

    def roll(self):
        return f"{(time_ns() // 1000) % 100000000:08d}"

    def t(self, en, fr):
        return fr if self.fr else en

    def title(self, k):
        if self.fr and k in FR_LABELS:
            return FR_LABELS[k]
        if k in FIELDS:
            return FIELDS[k]["label"] if self.fr else self.en["fields"][k][0]
        if k in SECTIONS:
            return k if self.fr else self.en["sections"][k]
        return self.t(*TITLES[k]) if k in TITLES else str(k)

    def open(self, key, group=None):
        if key == "preset":
            self.level, self.length = self.editor.level, self.editor.length
            rows = ["level", "length", "apply"]
        elif key in ("gil_amount", "gil_find"):
            if key == "gil_find":
                parent = self.stack[-1]
                amount = parent[2][parent[3]]
            else:
                amount = self.editor.o["starting_gil"]
            width = len(str(FIELDS["starting_gil"]["max"]))
            self.digits = list(str(amount).zfill(width))
            rows = range(width)
        elif key == "home":
            rows = HOME
        elif key in ("race_preset", "race_exit"):
            rows = ["keep_race", "leave_race"]
        elif key == "privacy":
            rows = ["hide", "show"]
        elif key == "rules":
            rows = list(SECTIONS)
        elif key in SECTIONS:
            rows = SECTIONS[key]
        elif key in ("save","load"):
            rows = list(range(1, 33))
        elif key in ("seed","cosmetic_seed"):
            self.draft = self.editor.seed if key == "seed" else self.editor.o[key]
            rows = list(range(64))
        elif key == "build":
            rows = ["build", "verify"]
        elif key == "verify":
            rows = sorted(p.stem[-8:] for p in self.tracks.iterdir()
                          if re.fullmatch(r"Planets-Echoes-[0-9A-F]{8}\.bin", p.name))
            if not rows:
                self.message = self.t("No generated discs in PSXISO.", "Aucun disque créé dans PSXISO.")
                return
        else:
            rows = self.editor.entries(key, group)
        if not rows:
            self.message = self.t("No active entries.", "Aucune entrée active.")
            return
        cursor = rows.index(self.last_disc) if key == "verify" and self.last_disc in rows else 0
        self.stack.append([key, group, rows, cursor])

    def slot_label(self, index):
        path = self.slot(index)
        if not path.exists():
            return self.t("Empty","Libre")
        try:
            saved = Editor("Preview")
            saved.load(path)
            if saved.o["race"]:
                return self.title("privacy")
            return saved.seed
        except (Invalid, OSError, ValueError):
            return self.t("Unreadable", "Illisible")

    def slot(self, index):
        return self.directory / f"slot-{index:02d}.json"

    def preset_text(self, i, j):
        if self.fr:
            return DIFFICULTIES[i], LENGTHS[j], HOURS[j]
        return self.en["levels"][i], self.en["lengths"][j], self.en["hours"][j]

    def display(self, value, field=None):
        if type(value) is bool:
            return self.t("On","Oui") if value else self.t("Off","Non")
        if isinstance(value, (dict,list)):
            return str(len(value))
        if value in AREAS:
            return AREAS[value].name
        if field and (FIELDS[field]["kind"] == "choice" or field in ("tricks", "custom_fixes", "spoiler_types")):
            if self.fr:
                return str(FR_VALUES.get(value, value))
        return str(value if self.fr else self.en["choices"].get(value,value)) or "-"

    def locked(self, item):
        """Explain controls disabled by the website for this configuration."""
        o = self.editor.o
        if o["race"] and item in RACE_PRIVATE:
            return self.title("privacy"), self.t("Hidden in Race Mode.", "Masqué en mode course.")
        if o["goals"] == ["heart"] and item in ("required", "reward", "random_goals", "goal_count"):
            return "-", self.t("Heart of the Crater is exclusive. Find Black Materia and report before the final battle.",
                               "Cet objectif est exclusif. Trouve la Matéria noire et fais ton rapport avant le combat final.")
        if o["no_saving"] and item in ("auto_save", "save_anywhere") or o["ironman"] and item == "auto_save":
            return self.display(False), self.t("Disabled by the save rules.", "Désactivé par les règles de sauvegarde.")
        if item == "all_checks" and "checks" not in o["goals"] or item.startswith("hybrid_") and "hybrid" not in o["goals"]:
            goal = "checks" if item == "all_checks" else "hybrid"
            name = GOALS[goal].fr if self.fr else self.en["goals"][goal][0]
            return "-", self.t("Select this objective first. ", "Choisis d’abord cet objectif. ") + name
        dependencies = {"showdown": True} if item == "zack_prayer" else FIELDS[item].get("when", {})
        for parent, value in dependencies.items():
            if o[parent] != value:
                return "-", self.t("Requires ", "Nécessite ") + self.title(parent) + " / " + self.display(value, parent)

    def row(self, item):
        key, group, _, pos = self.stack[-1]
        e = self.editor
        if key in ("gil_amount", "gil_find"):
            amount = str(int("".join(self.digits)))
            tip = self.t(" gil. Change one digit at a time. Confirm the amount or go back to cancel.",
                         " gils. Modifie un chiffre à la fois. Confirme le montant ou reviens pour annuler.")
            return self.t("Digit ", "Chiffre ") + str(item + 1), self.digits[item], amount + tip
        if key == "home":
            name = self.title(item)
            level, length, hours = self.preset_text(e.level, e.length)
            values = {"seed":self.title("privacy") if e.o["race"] else e.seed, "language":"Français" if self.fr else "English",
                      "preset":self.t("Custom","Personnalisé") if e.custom else level+" / "+length,
                      "rules":str(len(SECTIONS)), "build":"BIN + CUE"}
            tips = {
                "seed":self.t("Choose a name to replay a seed with the same rules. Square rolls a number.",
                              "Choisis un nom pour rejouer avec les mêmes règles. Carré tire un numéro."),
                "preset":self.t("Pick difficulty and duration. Applying a preset replaces custom rules.",
                                "Choisis la difficulté et la durée. Appliquer remplace les règles modifiées."),
                "rules":self.t("Choose objectives, turn-ins and optional rules. The last report grants the reward.",
                               "Choisis les objectifs, les rapports requis et les règles. Le dernier rapport donne la récompense."),
                "save":self.t("Store the seed and settings locally. Keep race files private.",
                              "Sauvegarde locale de la seed et des règles. Garde les fichiers de course privés."),
                "load":self.t("Restore a saved configuration.", "Rétablis une configuration sauvegardée."),
                "language":"English / Français",
                "build":self.t("Create a disc or check one offline. Only your seed and settings go online.",
                               "Crée un disque ou vérifie-le hors ligne. Seuls la seed et les réglages sont envoyés.")}
            if item == "seed" and e.o["race"]:
                tips[item] = self.t("The race seed is hidden. Select to review privacy options.",
                                    "Le nom est masqué. Sélectionne pour gérer son affichage.")
            return name, values.get(item,""), tips[item]
        if key in ("race_preset", "race_exit"):
            if item == "leave_race":
                tip = self.t("The seed name will be visible. Hide your stream before confirming.",
                             "Le nom de la seed sera visible. Masque ta diffusion avant de confirmer.")
            elif key == "race_preset":
                tip = self.t("Apply the new preset with the seed name hidden and spoilers disabled.",
                             "Applique le préréglage en gardant le nom masqué et les révélations désactivées.")
            else:
                tip = self.t("Return without changing Race Mode.", "Reviens sans modifier le mode course.")
            return self.title(item), "", tip
        if key == "privacy":
            return self.title(item), "", self.t(
                "Editing reveals the seed on screen. Hide your stream before continuing.",
                "La modification révèle la seed à l’écran. Masque ta diffusion avant de continuer.")
        if key == "preset":
            level, length, hours = self.preset_text(self.level, self.length)
            return self.title(item), {"level":level, "length":length, "apply":hours}[item], self.t(
                "Estimated time for players familiar with FFVII. Apply to replace all current rules.",
                "Durée estimée si tu connais FFVII. Appliquer remplace toutes les règles.")
        if key == "rules":
            return self.title(item), str(len(SECTIONS[item])), self.title(SECTIONS[item][0])
        if key in SECTIONS:
            disabled = self.locked(item)
            if disabled:
                return self.title(item), *disabled
            f = FIELDS[item]
            tip = FR_HELP.get(item, f["help"]) if self.fr else self.en["fields"][item][1]
            value = self.display(e.o[item], item)
            if item == "targets":
                # Saved presets keep quotas for deselected goals. Only the
                # current list has rows on the next screen.
                value = str(len(e.o["goals"]))
            if item == "required":
                value += " / " + str(e.max_reports())
                draws = e.max_reports()
                needed = e.o["required"]
                pool = len(e.o["goals"])
                if needed == 1:
                    tip = self.t(f"Complete 1 of {draws} and report to its NPC for the reward.",
                                 f"Valide 1 objectif sur {draws} auprès du PNJ concerné pour recevoir la récompense.")
                else:
                    tip = self.t(f"Complete {needed} of {draws} and report to each NPC. The last report grants the reward.",
                                 f"Valide {needed} objectifs sur {draws} auprès de leurs PNJ. Le dernier rapport donne la récompense.")
                if e.o["random_goals"]:
                    tip = self.t(f"Draw {draws} from {pool}. ", f"Tirage de {draws} parmi {pool}. ") + tip
            if f["kind"]=="number":
                choices = e.limits(item)
                tip = f"{choices[0]} – {choices[-1]} {f.get('unit','')}   "+tip
            return self.title(item), value, tip
        if key in ("seed","cosmetic_seed"):
            return str(item+1), self.draft[item:item+1] or "-", self.draft
        if key in ("save","load"):
            if key == "save":
                tip = self.t("Save the seed and its rules in an empty slot. Existing files stay intact.",
                             "Enregistre la seed et ses règles dans une case libre. Les autres fichiers restent intacts.")
            else:
                tip = self.t("Choose a saved seed. Its rules replace your current settings.",
                             "Choisis une seed enregistrée. Ses règles remplaceront tes réglages actuels.")
            return f"{item:02d}", self.slot_label(item), tip
        if key == "verify" or (key == "build" and item == "verify"):
            return self.title(item), "SHA-256", self.t("Read the local BIN and check its CUE. No connection needed.",
                "Lis le BIN local et vérifie son CUE. Aucune connexion requise.")
        if key == "build":
            return self.t("Create disc", "Créer le disque"), "PSXISO", self.t(
                "Keep all three US BINs in PSXISO. The first build saves a local copy for later seeds.",
                "Garde les trois BIN US dans PSXISO. La première création conserve une copie locale pour les prochaines seeds.")
        if key in ("weights","plando") and group is None:
            name = self.t(*TITLES[item]) if key == "plando" else self.title(item)
            return name, str(len(e.o[key].get(item,{}))), self.title(key)
        value = e.read(key,item,group)
        if key in ("goals","targets"):
            g = GOALS[item]
            name, tip = (g.fr,g.desc) if self.fr else self.en["goals"][item]
            npc = FR_NPCS.get(g.npc, g.npc) if self.fr else g.npc
            if key == "targets":
                cap = e.caps()[item]
                if item == "hybrid":
                    return name, "-", self.t("Set the three Hybrid quotas in Victory. Report to Shera.",
                                             "Règle les trois quotas du stratège dans Victoire. Fais ton rapport à Shera.")
                if item == "heart":
                    return name, "-", npc + " / " + tip
                if item == "checks" and e.o["all_checks"]:
                    return name, "100%", npc + " / " + tip
                if not cap:
                    return name, "-", self.t("Unavailable with the current rules. Change the rules or remove this objective.",
                                             "Indisponible avec ces règles. Change les règles ou retire cet objectif.")
                tip = (self.t("Maximum ", "Maximum ") + str(cap) + ". " + tip)
                if value > cap:
                    value = str(value) + " > " + str(cap)
            return name, self.display(value), npc+" / "+tip
        if key == "weights" and item in ("false", "true"):
            name = self.display(item == "true")
        else:
            name = self.display(item, group if key == "weights" else key)
        if "." in name:
            area, _, rest = name.partition(".")
            if area in AREAS:
                region = AREAS[area].name
                kind, _, number = rest.partition(".")
                names = {"ground": ("Ground", "Sol"), "npc": ("NPC", "PNJ"),
                         "chest": ("Chest", "Coffre"), "boss": ("Boss", "Boss"),
                         "game": ("Game", "Jeu"), "recruit": ("Recruit", "Recrue")}
                if kind in names and number.isdigit():
                    detail = self.t(*names[kind]) + " " + number
                    short = "Temple" if region == "Temple of the Ancients" else region
                    return short + " / " + detail, self.display(value), region + " / " + detail
                name = region + " / " + rest
        tip = self.t(*TITLES[group]) if key == "plando" and group else self.title(group or key)
        if key == "weights":
            tip = self.title(group) + self.t(
                ". Use positive weights for Mystery Seed. A dash removes the choice. Zero disables it.",
                ". Donne un poids positif pour la seed mystère. Un tiret retire le choix. Zéro le désactive.")
            if value == -1:
                return name, "-", tip
        return name, self.display(value), tip

    def fixed_target(self, item):
        return (item in ("heart", "hybrid") or not self.editor.caps()[item]
                or (item == "checks" and self.editor.o["all_checks"]))

    def controls(self):
        """Footer for the current selection, independent of translated labels."""
        key, group, rows, pos = self.stack[-1]
        item = rows[pos]
        if key == "home":
            return "home"
        if key in ("seed", "cosmetic_seed"):
            return "text"
        if key in ("gil_amount", "gil_find"):
            return "digits"
        if key in SECTIONS and self.locked(item):
            return "browse"
        if key in SECTIONS and item == "starting_gil":
            return "gil"
        if key == "weights" and group == "starting_gil":
            return "seek"
        if key == "preset" and item != "apply":
            return "edit"
        if key == "verify":
            return "check"
        if key in SECTIONS and FIELDS[item]["kind"] in ("number", "bool", "choice"):
            choices = self.editor.limits(item)
        elif key == "targets" and self.fixed_target(item):
            return "browse"
        elif key in FIELDS and (group is not None or key not in ("weights", "plando")):
            choices = self.editor.steps(key, item, group)
        else:
            return "browse"
        return "jump" if len(choices) > 100 else "edit"

    def view(self):
        key, group, rows, pos = self.stack[-1]
        start = max(0, min(pos-3, len(rows)-7))
        shown = [self.row(k) for k in rows[start:start+7]]
        heading = self.t(*TITLES[group]) if key == "plando" and group else self.title(group or key)
        return (heading, pos+1, len(rows), pos-start,
                [(a,b) for a,b,_ in shown], self.message or shown[pos-start][2], self.fr)

    def problem(self, exc, *, building=False):
        """Only display known rule names. Exception text can contain local paths."""
        o = self.editor.o
        if building and o["race"] and (o["mystery"] or o["random_goals"]):
            return self.t("Invalid race rules. Review the draw and its limits privately.",
                          "Règles de course invalides. Vérifie le tirage et ses limites en privé.")
        msg = str(exc)
        if isinstance(exc, Invalid):
            if msg in self.en["errors"]:
                if not self.fr:
                    return self.en["errors"][msg]
                return FR_ERRORS.get(msg, msg)
            for key, field in FIELDS.items():
                if msg == "Valeur invalide pour " + field["label"] + ".":
                    return self.t("Invalid value for ", "Valeur invalide pour ") + self.title(key) + "."
                if msg == "La région de " + field["label"] + " est exclue.":
                    return self.t("Include the region for ", "Inclus la région de ") + self.title(key) + "."
            for key, goal in GOALS.items():
                if msg == "La région de validation de " + goal.fr + " est exclue.":
                    return self.t("Include the turn-in region for " + self.en["goals"][key][0],
                                  "Inclus la région de validation de " + goal.fr) + "."
        return self.t("Invalid setting or file. Check rules and limits.",
                      "Fichier ou réglage invalide. Vérifie les règles et les limites.")

    def press(self, b):
        self.message = ""
        try:
            return self.action(b)
        except (Invalid, ValueError, OSError) as exc:
            if isinstance(exc, FileExistsError):
                self.message = self.t("Slot occupied.", "Case occupée.")
            elif isinstance(exc, FileNotFoundError):
                self.message = self.t("Empty slot.", "Case libre.")
            else:
                self.message = self.problem(exc)

    def action(self, b):
        page = self.stack[-1]
        key, group, rows, pos = page
        item = rows[pos]
        e = self.editor
        if b & 2:
            if len(self.stack)==1:
                return "exit"
            self.stack.pop()
            return
        if b & (32|64|512|1024):
            delta = -1 if b&32 else 1 if b&64 else -7 if b&512 else 7
            page[3] = (pos+delta)%len(rows)
            return
        if b & 128 and key == "home":
            e.seed = self.roll()
            return
        if b & 256 and key == "home":
            self.open("save")
            return
        d = -1 if b&4 else 1 if b&8 else 0
        confirm = bool(b&1)
        if b & 256:
            if key in SECTIONS and item == "starting_gil":
                self.open("gil_amount")
            elif key == "weights" and group == "starting_gil":
                self.open("gil_find")
            return
        if key in ("gil_amount", "gil_find"):
            if confirm:
                amount = int("".join(self.digits))
                if key == "gil_find":
                    parent = self.stack[-2]
                    parent[3] = parent[2].index(amount)
                else:
                    e.assign("starting_gil", amount)
                self.stack.pop()
            elif d:
                self.digits[pos] = str((int(self.digits[pos]) + d) % 10)
            return
        if key in ("seed","cosmetic_seed"):
            if confirm:
                if key == "seed":
                    e.seed = envelope(self.draft.strip(),e.o)["seed"]
                else:
                    e.assign(key,self.draft.strip())
                self.stack.pop()
            elif b&128:
                self.draft = self.draft[:pos]
            elif d:
                char = self.draft[pos:pos+1] or " "
                index = ALPHABET.find(char)
                new = ALPHABET[(index+d)%len(ALPHABET)]
                self.draft = self.draft[:pos].ljust(pos)+new+self.draft[pos+1:]
            return
        if not (confirm or d or b&144):
            return
        if key in ("race_preset", "race_exit") and confirm:
            if key == "race_preset":
                e.apply(self.level, self.length)
                if item == "keep_race":
                    e.assign("race", True)
                self.stack.pop()
            elif item == "leave_race":
                e.assign("race", False)
            self.stack.pop()
        elif key == "privacy" and confirm:
            self.stack.pop()
            if item == "show":
                self.open("seed")
        elif key == "home" and item == "seed" and confirm and e.o["race"]:
            self.open("privacy")
        elif key == "home" and item == "language":
            self.fr = not self.fr
        elif key in ("home","rules"):
            if confirm:
                self.open(item)
        elif key == "build" and confirm:
            if item == "build":
                return "generate"
            self.open("verify")
        elif key == "verify" and confirm:
            return "inspect"
        elif key == "preset":
            if item == "apply" and confirm:
                if e.o["race"]:
                    self.open("race_preset")
                    return
                e.apply(self.level,self.length)
                self.stack.pop()
            elif item != "apply":
                limit = len(DIFFICULTIES if item=="level" else LENGTHS)
                setattr(self,item,(getattr(self,item)+(d or 1))%limit)
        elif key in ("save","load") and confirm:
            (e.save if key=="save" else e.load)(self.slot(item))
            self.stack.pop()
            self.message = self.t("Saved.","Sauvegardé.") if key=="save" else self.t("Loaded.","Chargé.")
        elif key in SECTIONS:
            if self.locked(item):
                return
            if item == "race" and e.o["race"]:
                self.open("race_exit")
                return
            if FIELDS[item]["kind"] not in ("number","bool","choice"):
                if confirm:
                    self.open(item)
                return
            choices = e.limits(item)
            e.assign(item, self.cycle(choices,e.o[item],b,d))
        elif key in ("plando","weights") and group is None:
            if confirm:
                self.open(key,item)
        elif key in FIELDS:
            choices = e.steps(key,item,group)
            if not choices or (key == "targets" and self.fixed_target(item)):
                return
            current = e.read(key,item,group)
            new = self.cycle(choices,current,b,d)
            if key == "weights" and new == 0:
                # The server rejects all-zero groups. Make the first tap useful
                # in either direction without changing the exported schema.
                others = e.o[key].get(group, {})
                if not any(v for k,v in others.items() if k != str(item)):
                    new = 1 if current == -1 else -1
            e.set_entry(key,item,new,group)

    @staticmethod
    def cycle(choices, value, b, d):
        delta = -100 if b&128 else 100 if b&16 else d or 1
        if len(choices)<=100:
            delta = d or 1
        if isinstance(choices, range) and value not in choices:
            return choices[-1] if value > choices[-1] else choices[0]
        i = choices.index(value) if value in choices else 0
        return choices[(i+delta)%len(choices)]
