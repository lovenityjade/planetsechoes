// Freeze the site's presentation strings without including any placements.
import { C } from "../web/catalog.js";
import { msg, english } from "../web/locale.js";
import { readFileSync, writeFileSync } from "node:fs";

if (!english) throw Error("Expected English defaults");
const fields = Object.fromEntries(Object.entries(C.fields).map(([k, f]) => [k, [f.label, f.help]]));
const goals = Object.fromEntries(Object.entries(C.goals).map(([k, g]) => [k, [g.name, g.desc]]));
const sections = Object.fromEntries(Object.keys(C.sections).map(k => [k, msg(k)]));
const choices = {};
for (const f of Object.values(C.fields)) {
    for (const option of f.options ?? []) if (msg(option) !== option) choices[option] = msg(option);
}
const errors = {
    "Numéro de seed invalide. Utilise 1 à 64 caractères.": "Enter a seed name with 1 to 64 valid characters.",
    "Flag String invalide.": "Invalid flag string.",
    "Configuration trop grande ou corrompue.": "Settings are too large or damaged.",
    "Flag String illisible.": "Cannot read the flag string.",
    "Fichier de tournoi ou version incompatible.": "Incompatible tournament file or version.",
    "Réglage inconnu ou fichier incomplet.": "Unknown setting or incomplete file.",
    "Heart of the Crater se joue seul, hors tirage aléatoire.": "Use Heart of the Crater alone and turn off Random Objectives.",
    "Le tirage demande plus d’objectifs que la sélection.": "Select more objectives or draw fewer.",
    "Le nombre de validations dépasse le nombre d’objectifs.": "Reduce required reports to the number of active objectives.",
    "No Shops interdit les achats obligatoires et les boutiques garanties.": "With No Shops, disable key items, recruits and guaranteed healing shops.",
    "L’équipe initiale dépasse la limite active.": "Reduce the starting party or increase Maximum Party Size.",
    "Le niveau de départ dépasse le plafond.": "Reduce Starting Level or raise the level cap.",
    "Maximum Knowledge nécessite Random Limit Breaks.": "Enable Random Limit Breaks for Maximum Knowledge.",
    "Final Showdown nécessite une finale contre Sephiroth.": "Choose Black Materia or Heart of the Crater to use Final Showdown.",
    "Cloud doit pouvoir être recruté pour Final Showdown.": "Remove Cloud from Character Exclusion for Final Showdown.",
    "Un défi solo avec Final Showdown impose Cloud au départ.": "Start with Cloud for Solo Challenge with Final Showdown.",
    "Le défi solo avec Aerith requiert Legends Never Die.": "Enable Legends Never Die for a solo run with Aerith.",
    "Materia Addict requiert la magie, les matérias et Fire.": "Materia Addict needs magic, materia and Fire.",
    "No Materia exclut les pouvoirs et techniques liés aux matérias.": "With No Materia, disable Free Sense, progressive materia, enemy skills and shuffled summons.",
    "Les techniques ennemies requièrent la matéria Enemy Skill.": "Allow Enemy Skill materia to use enemy skills.",
    "Free Sense nécessite Sense.": "Remove Sense from Banned Materia for Free Sense.",
    "Pacifist interdit les objectifs de combat.": "Remove combat objectives for Pacifist.",
    "Pacifist nécessite une victoire directe.": "Select Victory as the reward for Pacifist.",
    "100 % Locations avec boss requiert des combats.": "Turn off 100% Locations with bosses for Pacifist.",
    "Pacifist nécessite des mini-jeux facultatifs ou désactivés.": "Set mini-games to Optional or None for Pacifist.",
    "Hybrid doit avoir au moins un quota positif.": "Set at least one Hybrid quota above zero.",
    "Les épreuves d’arcade sont désactivées.": "Enable mini-games for Arcade Champion.",
    "Les rumeurs sont désactivées.": "Enable rumors for Word of Mouth.",
    "Un véhicule de départ individuel est incompatible avec la série progressive.": "Remove starting vehicles to use Progressive Vehicles.",
    "La Matéria noire doit être trouvée ou remise par le dernier PNJ.": "Remove Black Materia from Startup Inventory.",
    "Une même région est incluse et exclue.": "A region is both included and excluded.",
    "Personnages insuffisants ou exclus pour le départ.": "Check the starting hero, party size and excluded or restricted characters.",
    "Aucune région active.": "Include at least one region.",
    "Le départ est exclu de cette seed.": "Include the starting region or change the starting location.",
    "La finale nécessite Northern Cave.": "Include Northern Cave for the final battle.",
    "Configuration trop grande.": "The settings file is too large.",
    "Race Mode": "Leave Race Mode to change this setting.",
    "Heart of the Crater": "Use Heart of the Crater on its own.",
    "Permadeath et Character Gating sont incompatibles.": "Turn off Character Gating to use Permadeath.",
    "Progressive Materia et Never Level sont incompatibles.": "Change Materia Leveling to use Progressive Materia.",
    "Free Escape et No Escape sont incompatibles.": "Choose either Free Escape or No Escape.",
    "Choisis au moins un objectif.": "Keep at least one objective selected.",
};
for (const match of readFileSync("engine/settings.py","utf8").matchAll(/"([^"\n]+\.)"\)/g)) {
    const key = match[1];
    if (key.trim() === key && msg(key) !== key) errors[key] ??= msg(key);
}
const { levels, lengths, hours } = C;
writeFileSync(".tmp/ps3/en.json", JSON.stringify({fields, goals, sections, choices, errors, levels, lengths, hours}));
