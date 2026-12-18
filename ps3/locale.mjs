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
    "Permadeath et Character Gating sont incompatibles.": "Turn off Character Gating to use Permadeath.",
    "Progressive Materia et Never Level sont incompatibles.": "Change Materia Leveling to use Progressive Materia.",
    "Free Escape et No Escape sont incompatibles.": "Choose either Free Escape or No Escape.",
    "Choisis au moins un objectif.": "Keep at least one objective selected.",
};
for (const match of readFileSync("engine/settings.py","utf8").matchAll(/"([^"\n]+\.)"\)/g)) {
    const key = match[1];
    if (msg(key) !== key) errors[key] = msg(key);
}
const { levels, lengths, hours } = C;
writeFileSync(".tmp/ps3/en.json", JSON.stringify({fields, goals, sections, choices, errors, levels, lengths, hours}));
