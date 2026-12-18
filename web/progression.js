import { msg } from "./locale.js";
// Rehearse only the mandatory placements in engine/plan.py. Filler never
// unlocks a route or supplies a required quota. Do not export placements,
// secrets, progress spheres or locations in the public preview.
import {C} from "./catalog.js";

const require=(ok,message)=>{ if(!ok) throw Error(message); };
const count=(items,f)=>items.filter(f).length;
const distinct=(items,owned)=>count(items,k=>owned.has(k));
const hero=k=>C.heroes.includes(k);
const key=k=>C.keys.includes(k)||C.vehicles.includes(k)||C.relics.includes(k)||
  ["Vehicle","Planet Shard","Silver Feather","Figurine"].includes(k);
const allows=(o,m)=>!o.no_materia&&!o.banned_materia.includes(m)&&
    !(o.no_summons&&(C.summons.includes(m)||m==="W-Summon"||m==="Master Summon"));

function guardians(o,checks,rng) {
  const slots=checks.filter(c=>c.guardian),fixed=new Map(Object.entries(o.plando.bosses??{}));
  const names=new Map(Object.entries(C.bosses).map(([n,k])=>[k,+n]));
  const byId=new Map(slots.map(c=>[c.id,c.guardian])),selected=new Map();
  const available=new Set(byId.values());
  for(const [id,name] of fixed){
    const n=names.get(name);
    require(byId.has(id)&&available.delete(n),msg("Boss du plando absent, exclu ou choisi deux fois."));
    selected.set(id,n);
  }
  if(!o.bossmizer) for(const [id,n] of byId) {
    if(!fixed.has(id)&&available.delete(n)) selected.set(id,n);
  }
  const remaining=[...available];
  if(o.bossmizer) rng.shuffle(remaining);
  for(const id of byId.keys()) if(!selected.has(id)) selected.set(id,remaining.shift());
  if(o.all_weapons){
    let next=0;
    for(const id of byId.keys()) {
      if(fixed.has(id)||o.goals.includes("jenova")&&C.jenova.includes(selected.get(id))) continue;
      const draw=rng.choice(C.weapons);
      selected.set(id,o.goals.includes("weapons")&&next<C.weapons.length?C.weapons[next++]:draw);
    }
  }
  return new Set(selected.values());
}

const shardCount=quota=>Math.ceil(quota*1.35);
export function shardLimit(o,live){
  const slots=live.filter(c=>eligible(o,c,"Planet Shard")).length;
  let quota=C.goals.shards.maximum;
  while(quota>0&&shardCount(quota)>slots)quota--;
  return quota;
}

async function requiredLoot(o,goals,routes,checks,party,random) {
  const needs=new Set([...routes,...checks].flatMap(c=>c.needs));
  if(goals.vehicles||o.progressive_vehicles) for(const k of C.vehicles) needs.add(k);
  if(goals.keys) for(const k of C.keys){
    if(k!=="Black Materia"&&!C.huge.includes(k)&&(o.keycards==="Separate"||!C.cards.slice(1).includes(k))) needs.add(k);
  }
  if(o.reward!=="Black Materia") needs.add("Black Materia");
  const heroes=C.heroes.filter(h=>!o.excluded_characters.includes(h));
  const items=heroes.filter(h=>!party.includes(h));
  for(const k of [...C.keys,...C.vehicles]){
    if(needs.has(k)&&!o.inventory[k]) items.push(o.progressive_vehicles&&C.vehicles.includes(k)?"Vehicle":k);
  }
  if(o.avalanche) items.push(...C.supports);
  if((o.enemy_skills||o.skill_locations)&&!o.inventory["Enemy Skill"]) items.push("Enemy Skill");
  if(o.silver) items.push("Silver Feather");
  if(o.sephiroth) items.push(...Array(5).fill("Figurine"),"Dis Pair");
  if(o.chair&&!o.chair_only) items.push("Chair");
  if(o.excalibur) items.push("Excalibur");
  if(goals.huge) items.push(...C.huge.filter(k=>!o.inventory[k]&&!needs.has(k)));
  if(goals.keys) {
    const present=new Set([...items,...Object.keys(o.inventory)].filter(k=>C.keys.includes(k)));
    items.push(...C.huge.filter(k=>!present.has(k)).slice(0,Math.max(0,goals.keys-present.size)));
  }
  if(goals.relics) items.push(...C.relics);
  if(goals.shards) items.push(...Array(shardCount(goals.shards)).fill("Planet Shard"));
  if(goals.summons) {
    const choices=C.summons.filter(k=>allows(o,k));
    require(choices.length>=goals.summons,msg("Quota d’invocations trop élevé avec les exclusions actuelles."));
    items.push(...(await random("summons")).sample(choices,goals.summons));
  }
  if(goals.materia){
    const choices=C.materia.filter(k=>allows(o,k)),rng=await random("collection");
    require(choices.length,msg("Collection impossible sans matéria disponible."));
    for(let i=count(items,k=>C.materia.includes(k));i<goals.materia;i++) items.push(choices[Math.floor(rng.random()*choices.length)]);
  }
  if(o.duplicates!=="Off"){
    const rng=await random("copies");
    for(let i=0;i<3;i++) items.push(heroes[Math.floor(rng.random()*heroes.length)]);
  }
  return items;
}

function eligible(o,c,item){
  if(o.restricted_characters.includes(item)&&C.areas[c.area].level<3) return false;
  if(c.kind==="shop"){
    if(hero(item)||C.supports.includes(item)) return o.character_shops&&hero(item);
    return !key(item)||o.key_shops;
  }
  if(hero(item)){
    if(c.kind==="recruit") return o.random_characters||c.origin===item;
    return o.recruitment!=="Locations"&&c.kind==="chest";
  }
  if(c.kind==="recruit"&&key(item)) return false;
  return !o.pacifist||!["boss","arena"].includes(c.kind);
}

function plando(o,checks,items){
  const fixed=new Map(),byId=new Map(checks.map(c=>[c.id,c]));
  for(const group of ["items","characters"]){
    for(const [id,item] of Object.entries(o.plando[group]??{})){
      const c=byId.get(id);
      require(c&&!fixed.has(id),msg("Emplacement du plando indisponible ou en double."));
      require(group!=="characters"||hero(item),msg("Le plando de personnages doit désigner un héros."));
      require(eligible(o,c,item),msg("Emplacement du plando incompatible avec sa récompense."));
      const i=items.indexOf(item);
      if(i>=0) items.splice(i,1);
      else require(C.items.includes(item)||C.materia.includes(item)&&allows(o,item),msg("Récompense du plando absente du pool."));
      fixed.set(id,item);
    }
  }
  require(checks.length>=items.length+fixed.size,msg("Trop de récompenses obligatoires pour les checks actifs."));
  return fixed;
}


// Recreate the shuffle, including Python's stable tie order. Check the
// generated world a second time using only rewards the player can reach.
function arrange(o,routes,checks,initial,items,fixed,rng){
  const remaining=rng.shuffle(items.slice()),placed=new Map(fixed);
  const owned=new Set(initial),given=new Set();
  const byArea=new Map(routes.map(r=>[r.target,r]));
  const unlocked=r=>r.shortcut||r.needs.every(k=>owned.has(k));
  const allowed=c=>unlocked(byArea.get(c.area))&&c.needs.every(k=>owned.has(k))&&
      !(o.pacifist&&["boss","arena"].includes(c.kind));
  function absorb() {
    for(;;){
      const live=checks.filter(allowed);
      let changed=false;
      for(const c of live){
        if(!placed.has(c.id)||given.has(c.id)) continue;
        given.add(c.id);
        const v=placed.get(c.id);
        if(v==="Vehicle") owned.add(C.vehicles.find(k=>!owned.has(k))??v);
        else owned.add(v);
        changed=true;
      }
      if(!changed) return live;
    }
  }
  for(;;){
    const live=absorb();
    const missing=new Set();
    for(const r of routes) if(!unlocked(r)) for(const k of r.needs) if(!owned.has(k)) missing.add(k);
    for(const c of checks) for(const k of c.needs) if(!owned.has(k)&&!hero(k)) missing.add(k);
    const choices=remaining.filter(k=>missing.has(k)||k==="Vehicle"&&C.vehicles.some(v=>missing.has(v)));
    if(!choices.length) break;
    const slots=live.filter(c=>!placed.has(c.id));
    if(!slots.length) return false;
    if(slots.length<=3){
      const score=v=>count(routes,r=>r.needs.includes(v)&&!owned.has(v)&&r.needs.every(k=>k===v||owned.has(k)));
      choices.sort((a,b)=>score(b)-score(a));
    }
    const item=choices[0],compatible=slots.filter(c=>eligible(o,c,item));
    if(!compatible.length) return false;
    const free=compatible.filter(c=>!c.needs.length);
    placed.set(rng.choice(free.length?free:compatible).id,item);
    remaining.splice(remaining.indexOf(item),1);
  }
  absorb();
  if(!routes.every(unlocked)) return false;
  const rank=k=>o.restricted_characters.includes(k)?0:hero(k)?1:key(k)?2:3;
  remaining.sort((a,b)=>rank(a)-rank(b));
  for(const v of remaining){
    let choices=checks.filter(c=>!placed.has(c.id)&&eligible(o,c,v)&&allowed(c));
    if(!choices.length) return false;
    if(hero(v)&&!o.random_characters&&o.recruitment!=="Chests"){
      const natural=choices.filter(c=>c.origin===v);
      if(natural.length) choices=natural;
    }
    placed.set(rng.choice(choices).id,v);
    if(hero(v)) owned.add(v);
  }
  owned.clear();
  given.clear();
  for(const item of initial) owned.add(item);
  const live=absorb();
  if(!routes.every(unlocked)||checks.some(c=>!allowed(c)&&!(o.pacifist&&["boss","arena"].includes(c.kind)))) return false;
  return {live,owned};
}

export async function validateWorld(o,routes,checks,initial,party,targets,random){
  require(!o.healing_shop||routes.some(r=>(r.shortcut||r.needs.every(k=>initial.has(k)))&&C.areas[r.target].shop!==null),
    msg("Aucune boutique de soins accessible."));
  const bosses=guardians(o,checks,await random("bosses"));
  const goals={};
  for(const req of Object.values(targets)) for(const [k,n] of Object.entries(req)) goals[k]=Math.max(goals[k]??0,n);
  const items=await requiredLoot(o,goals,routes,checks,party,random);
  const fixed=plando(o,checks,items);
  let solved=false;
  for(let i=0;i<12&&!solved;i++) solved=arrange(o,routes,checks,initial,items,fixed,await random("fill/"+i));
  require(solved,msg("Aucune progression valide. Vérifie le plando, les accès et les lieux des recrues."));
  const {live,owned}=solved;
  const kind=name=>count(live,c=>c.kind===name);
  const maximum={
    huge:distinct(C.huge,owned),roster:distinct(C.heroes,owned),checks:live.length,bosses:kind("boss"),
    weapons:distinct(C.weapons,bosses),visits:routes.length,chests:kind("chest"),ground:kind("ground"),
    summons:distinct(C.summons,owned),relics:distinct(C.relics,owned),jenova:distinct(C.jenova,bosses),
    pagoda:count(live,c=>C.pagoda.includes(c.guardian)),reactors:count(live,c=>[324,364].includes(c.guardian)),
    midgar:count(live,c=>c.area==="raid"&&c.kind==="boss"),
    vehicles:distinct(C.vehicles,owned),keys:distinct(C.keys,owned),games:kind("game"),battle:kind("arena"),
    rumors:o.rumors?routes.length:0,northern:count(routes,r=>C.areas[r.target].group==="North"),
    reports:kind("npc"),heart:+owned.has("Black Materia")
  };
  // Mandatory placements already reserve every requested shard and orb.
  for(const [k,n] of Object.entries(goals)){
    if(k==="shards"||k==="materia") continue;
    require(n<=maximum[k],C.goals[k].fr+msg(" demande ")+n+msg(". Maximum atteignable dans cette configuration, ")+maximum[k]+".");
  }
  require(!o.showdown||owned.has("Cloud"),msg("Cloud est inaccessible."));
  require(count(routes,r=>C.areas[r.target].shop!==null)>=4*o.turks+Number(o.sephiroth),msg("Trop peu de villes pour les rencontres secrètes."));
}
