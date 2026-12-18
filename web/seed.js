import { msg } from "./locale.js";
// Local editing, reachability checks and tracker simulation. Only the private
// generator builds the game. Keep the deterministic draws in sync with engine/.
import { C } from "./catalog.js";
import { validateWorld, shardLimit } from "./progression.js";

export const clone = structuredClone;
const entries = Object.entries, keys = Object.keys, build = Object.fromEntries;
const isObj = o => o !== null && typeof o === "object" && !Array.isArray(o);
export const defaults = build(entries(C.fields).map(([k,f])=>[k,f.default]));
export const full = settings => clone({...defaults,...settings});
export const assert = (ok, message) => { if (!ok) throw Error(message); };
export const validName = v => typeof v === "string" && /^[\p{L}\p{N}_ .@+'#-]{1,64}$/u.test(v) && v.trim()===v;

export function canonical(o) {
  if (Array.isArray(o)) return "[" + o.map(canonical).join(",") + "]";
  if (isObj(o)) return "{" + keys(o).sort().map(k=>JSON.stringify(k)+":"+canonical(o[k])).join(",") + "}";
  return JSON.stringify(o);
}

export const different = (k,v) => canonical(v)!==canonical(defaults[k]);
export const sparse = o => build(entries(o).filter(([k,v])=>k==="auto_save" || k==="dungeon_layout" || different(k,v)));
export const inventoryLimit = k => C.keys.includes(k)||C.vehicles.includes(k) ? 1 : C.materia.includes(k) ? 5 : 99;

function normalize(key,value) {
  const f = C.fields[key];
  assert(Object.hasOwn(C.fields,key),msg("Cette option n’existe pas dans cette version."));
  const check = x => assert(x,msg("Valeur incorrecte pour « ")+f.label+msg(" »."));
  const integer = (n,lo,hi)=>Number.isInteger(n) && n>=lo && n<=hi;
  switch(f.kind) {
    case "text": check(value===""||validName(value)); break;
    case "bool": check(typeof value==="boolean"); break;
    case "choice": check(f.options.includes(value)); break;
    case "number": check(integer(value,f.min,f.max)&&(value-f.min)%f.step===0); break;
    case "goals":
    case "set": {
      check(Array.isArray(value)&&new Set(value).size===value.length);
      const all = f.kind==="goals"?keys(C.goals):f.dynamic?C.checks.map(c=>c.id):f.options;
      check(value.every(k=>all.includes(k)));
      return f.dynamic?value.toSorted():all.filter(x=>value.includes(x));
    }
    case "inventory":
      check(isObj(value) && keys(value).length<=96);
      check(entries(value).every(([k,n])=>C.inventory.includes(k)&&integer(n,1,inventoryLimit(k))));
      check(C.materia.reduce((s,k)=>s+(value[k]||0),0)<=80);
      break;
    case "targets":
      check(isObj(value)&&entries(value).every(([k,n])=>Object.hasOwn(C.goals,k)&&integer(n,1,C.goals[k].maximum)));
      break;
    case "plando":
      check(isObj(value));
      for(const [type,values] of entries(value)) {
        check(["items","entrances","bosses","characters"].includes(type) && isObj(values));
        check(keys(values).length<=400 && entries(values).every(pair=>pair.every(x=>typeof x==="string" && x.length>0 && x.length<=80 && ![msg("constructor"),msg("__proto__"),"prototype"].includes(x))));
      }
      break;
    case "weights":
      check(isObj(value));
      for(const [k,values] of entries(value)) {
        check(weightFields().includes(k) && isObj(values));
        check(keys(values).length<=64 && Object.values(values).some(Boolean));
        for(const [item,weight] of entries(values)) {
          check(integer(weight,0,10000));
          normalize(k,unbox(k,item));
        }
      }
      break;
    default: throw Error(msg("Type inconnu."));
  }
  return value;
}

export function weightFields() {
  return keys(C.fields).filter(k=>!["mystery","race",...C.racePrivate].includes(k)&&
    ["bool","number","choice"].includes(C.fields[k].kind));
}
function unbox(k,name) {
  if(C.fields[k].kind==="bool") return name==="true"?true:name==="false"?false:null;
  if(C.fields[k].kind==="number") return /^-?\d{1,8}$/.test(name)?Number(name):null;
  return name;
}
export function typed(settings) {
  assert(isObj(settings),msg("Réglages manquants."));
  return full(build(entries(settings).map(([k,v])=>[k,normalize(k,v)])));
}
export function tournament(seed,settings) {
  assert(validName(seed),msg("Numéro de seed invalide. Utilise de 1 à 64 caractères, sans espace aux extrémités."));
  return {format:C.format,version:C.version,seed,settings:sparse(typed(settings))};
}
function imported(settings) {
  const o=typed(settings);
  // Omitted in early PE2 exports where the default was Off.
  if(!Object.hasOwn(settings,"auto_save"))o.auto_save=false;
  if(!Object.hasOwn(settings,"dungeon_layout"))o.dungeon_layout="Compact";
  return o;
}
export function parseTournament(file) {
  assert(isObj(file)&&file.format===C.format&&file.version===C.version,msg("Format ou version de tournoi incompatible."));
  return tournament(file.seed,imported(file.settings));
}

async function compressed(bytes, unpack=false) {
  const transform = unpack?new DecompressionStream("deflate"):new CompressionStream("deflate");
  const reader = new Blob([bytes]).stream().pipeThrough(transform).getReader();
  const buf = new Uint8Array(65536);
  let n=0;
  try {
    for(;;) {
      const {value,done} = await reader.read();
      if(done) return buf.slice(0,n);
      assert(n+value.length<=buf.length,msg("Configuration trop volumineuse."));
      buf.set(value,n); n+=value.length;
    }
  } finally { await reader.cancel(); }
}
export async function makeFlags(settings) {
  const data = canonical({version:C.version,settings:sparse(typed(settings))});
  const bytes = await compressed(new TextEncoder().encode(data));
  return "PE2."+btoa(Array.from(bytes,b=>String.fromCharCode(b)).join("")).replaceAll("+","-").replaceAll("/","_").replace(/=+$/,"");
}
export async function parseFlags(text) {
  try {
    assert(text.length<65536&&/^PE2\.[\w-]+$/.test(text),msg("Flags invalides."));
    const input = atob(text.slice(4).replaceAll("-","+").replaceAll("_","/"));
    const bytes = await compressed(Uint8Array.from(input,c=>c.charCodeAt(0)),true);
    const document = JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
    assert(document.version===C.version,msg("Version incompatible."));
    return imported(document.settings);
  } catch { throw Error(msg("Chaîne PE2 invalide ou incompatible.")); }
}

export function activeAreas(o) {
  return keys(C.areas).filter(k=>(!o.include.length||o.include.includes(k))&&!o.exclude.includes(k));
}
export function activeChecks(o,all=false) {
  const pick=new Set(activeAreas(o));
  return C.checks.filter(c=>{
    if(!pick.has(c.area)||!all&&o.exclude_checks.includes(c.id)) return false;
    if(c.kind==="recruit") return o.recruitment!=="Chests"&&(o.random_characters||!o.excluded_characters.includes(c.origin));
    if(c.kind==="arena") return o.goals.includes("battle")||o.battle_square;
    if(c.kind==="game") return o.minigames!=="None";
    if(c.kind==="shop") return !o.no_shops&&(o.key_shops||o.character_shops);
    if(c.kind==="puzzle") return o[c.id.split(".").pop()];
    return true;
  }).map(c=>{
    const a=C.areas[c.area],i=a.rooms.findIndex(([id])=>id===c.room), needs=[];
    if(["chest","ground"].includes(c.kind)) {
      if(c.area==="tower"&&o.keycards==="Separate"&&i>1) needs.push(["Keycard 60","Keycard 62","Keycard 65","Keycard 66","Keycard 68"][Math.min(i-1,4)]);
      if(o.character_gating&&i===2&&a.recruit&&!o.excluded_characters.includes(a.recruit)) needs.push(a.recruit);
    }
    if(o.dungeon_layout==="Compact"&&["chest","ground"].includes(c.kind))return {...c,label:a.rooms[i][1],needs};
    return {...c,needs};
  });
}
export function derive(o) {
  if(o.last_standing) o.permadeath=true;
  if(o.chair_only) Object.assign(o,{start:"Aerith",chair:true,solo:true,legends:true});
  if(o.solo) Object.assign(o,{party_size:1,start_count:1,permanent_party:true});
  if(o.no_saving) o.save_anywhere=false;
  if(o.ironman||o.no_saving) o.auto_save=false;
  if(o.no_shops) o.no_selling=true;
  if(o.race) Object.assign(o,{spoilers:"Off",playthrough:false,spheres:false});
  if(o.goals.length===1&&o.goals[0]==="heart") Object.assign(o,{reward:"Victory",required:1});
  if(o.pacifist) Object.assign(o,{monster_box:0,boss_box:0,encounters:"Off",sapphire:false,red_army:false});
  return o;
}
const pool = o => C.heroes.filter(k=>!o.excluded_characters.includes(k)&&!o.restricted_characters.includes(k)&&!(o.solo&&!o.legends&&k==="Aerith"));
// Upper bounds before placement. The solver still verifies actual reachability.
export function goalLimits(settings) {
  const o=derive(clone(settings)), areas=activeAreas(o);
  const live=activeChecks(o).filter(c=>!o.pacifist||!["boss","arena"].includes(c.kind));
  const count=kind=>live.filter(c=>c.kind===kind).length;
  const caps={
    checks:live.length,visits:areas.length,roster:C.heroes.filter(h=>!o.excluded_characters.includes(h)).length,
    bosses:count("boss"),chests:count("chest"),ground:count("ground"),reports:count("npc"),
    games:count("game"),battle:count("arena"),rumors:o.rumors?areas.length:0,
    northern:areas.filter(a=>C.areas[a].group==="North").length,
    pagoda:live.filter(c=>C.pagoda.includes(c.guardian)).length,
    reactors:live.filter(c=>[324,364].includes(c.guardian)).length,
    midgar:live.filter(c=>c.area==="raid"&&c.kind==="boss").length,
    summons:o.no_summons||o.no_materia?0:C.summons.filter(s=>!o.banned_materia.includes(s)).length,
    materia:o.no_materia?0:live.length,
    shards:shardLimit(o,live)
  };
  if(!o.goals.includes("battle")&&!o.battle_square&&!o.pacifist){
    caps.battle=activeChecks({...o,battle_square:true}).filter(c=>c.kind==="arena").length;
  }
  // A Mystery draw can change which locations and rewards are enabled.
  return build(entries(C.goals).map(([id,g])=>[id,o.mystery?g.maximum:Math.min(g.maximum,caps[id]??g.maximum)]));
}
export function numericLimits(o,key) {
  const f=C.fields[key];
  let {min,max}=f;
  if(!o.mystery){
    if(key==="required")max=Math.max(1,o.random_goals?o.goal_count:o.goals.length);
    if(key==="goal_count")max=Math.max(1,o.goals.length);
    if(key==="monster_box")max=100-o.boss_box;
    if(key==="boss_box")max=100-o.monster_box;
    if(key==="starting_level")max=o.level_cap;
    if(key==="level_cap")min=o.starting_level;
    if(key==="party_size")min=o.start_count;
    if(key==="start_count")max=Math.min(o.party_size,Math.max(1,pool(o).length));
    if(key.startsWith("hybrid_"))max=Math.min(max,goalLimits(o)[key.slice(7)]);
  }
  return {min,max};
}
export function issues(settings) {
  const o=derive(clone(settings)), warnings=[], add=(bad,group,msg)=>{if(bad)warnings.push([group,msg]);};
  const goals=o.goals, areas=activeAreas(o), total=o.random_goals?o.goal_count:goals.length;
  add(!goals.length || o.required>total || total>goals.length,"Victoire",msg("Sélectionne assez d’objectifs pour le tirage et les validations."));
  add(goals.includes("heart")&&(goals.length!==1||o.random_goals),"Victoire",msg("Heart of the Crater est un objectif exclusif."));
  add(o.permadeath&&o.character_gating,"Équipe",msg("Character Gating est incompatible avec Permadeath."));
  add(o.progressive_materia&&o.materia_level==="Never Level","Matérias",msg("Les matérias progressives exigent un mode de croissance."));
  add(o.no_escape&&o.free_escape,"Combats",msg("Choisis un seul réglage de fuite."));
  add(o.no_shops&&(o.healing_shop||o.character_shops||o.key_shops),"Boutiques",msg("Retire les ventes de clés et de héros et la boutique de soins avant de fermer les boutiques."));
  add(o.boss_box+o.monster_box>100,"Butin",msg("Les pièges dépassent 100 % des coffres."));
  add(o.start_count>o.party_size||o.starting_level>o.level_cap,"Équipe",msg("L’équipe initiale dépasse la limite de taille ou de niveau."));
  add(o.maximum_knowledge&&!o.random_limits,"Équipe",msg("Maximum Knowledge exige Random Limit Breaks."));
  add(o.zack_prayer&&!o.showdown,"Victoire",msg("La prière de Zack requiert Final Showdown."));
  add(o.showdown&&o.sephiroth,"Secrets",msg("Sephiroth recrutable est incompatible avec Final Showdown."));
  add(o.showdown&&o.reward!=="Black Materia"&&!goals.includes("heart"),"Victoire",msg("Final Showdown exige une finale contre Sephiroth."));
  add(o.showdown&&(o.excluded_characters.includes("Cloud")||o.solo&&o.start!=="Cloud"),"Équipe",msg("Cloud est requis pour le duel final."));
  add(pool(o).length<o.start_count||o.start!=="Random"&&!pool(o).includes(o.start),"Équipe",msg("Vérifie les exclusions et le héros de départ. Aerith en solo nécessite Legends Never Die."));
  add(o.excluded_characters.some(k=>o.restricted_characters.includes(k)),"Équipe",msg("Un héros exclu ne peut être réservé."));
  add(o.no_materia&&(o.free_sense||o.progressive_materia||o.skill_locations||o.enemy_skills||o.summons),"Défis",msg("No Materia exclut les pouvoirs liés aux matérias."));
  add(o.materia_addict&&(o.no_magic||o.no_materia||o.banned_materia.includes("Fire")),"Wacky Modes",msg("Materia Addict nécessite Fire et la magie."));
  add(o.free_sense&&o.banned_materia.includes("Sense"),"Matérias",msg("Free Sense requiert Sense."));
  add((o.enemy_skills||o.skill_locations)&&o.banned_materia.includes("Enemy Skill"),"Matérias",msg("Les techniques ennemies requièrent Enemy Skill."));
  add(o.summons&&(o.no_summons||C.summons.filter(m=>!o.banned_materia.includes(m)).length<2),"Matérias",msg("Il faut deux invocations disponibles pour les mélanger."));
  add(o.pacifist&&(o.reward!=="Victory"||o.minigames==="Required"||goals.some(k=>C.goals[k].combat||k==="heart"||k==="hybrid"&&o.hybrid_bosses||k==="checks"&&o.all_checks)),"Victoire",msg("Pacifist exige une fin directe sans combats obligatoires."));
  add(goals.includes("hybrid")&&!(o.hybrid_roster||o.hybrid_checks||o.hybrid_bosses),"Victoire",msg("Hybrid nécessite au moins un quota."));
  add(goals.includes("games")&&o.minigames==="None"||goals.includes("rumors")&&!o.rumors,"Exploration",msg("Une activité requise par un objectif est désactivée."));
  add(o.progressive_vehicles&&C.vehicles.some(k=>o.inventory[k]),"Butin",msg("Véhicules progressifs et véhicule de départ sont incompatibles."));
  add(o.inventory["Black Materia"],"Butin",msg("La Matéria noire doit être obtenue en jeu."));
  add(C.materia.some(k=>o.inventory[k]&&(o.no_materia||o.banned_materia.includes(k)||o.no_summons&&[...C.summons,"W-Summon","Master Summon"].includes(k))),"Butin",msg("Une matéria de départ est interdite."));
  add(o.include.some(k=>o.exclude.includes(k))||!areas.length,"Exploration",msg("Vérifie les inclusions et exclusions de régions."));
  add(!o.random_start&&o.start_area!=="Highwind"&&!areas.includes(o.start_area),"Exploration",msg("La région de départ est exclue."));
  add(o.reward==="Black Materia"&&!areas.includes("crater")||goals.some(k=>!areas.includes(C.goals[k].area)),"Exploration",msg("Un lieu de validation ou la région finale est exclu."));
  const events={safe:"nibel",piano:"nibel",dig:"bone",password:"tower",rocket_code:"rocket",date:"saucer",battle_square:"saucer",fort_rewards:"fort"};
  for(const [name,area] of entries(events)) add(o[name]&&!areas.includes(area),"Exploration",msg("La région de ")+C.fields[name].label+msg(" est exclue."));
  add(o.zack_prayer&&(!areas.includes("mount")||!o.legends&&(!areas.includes("altar")||!areas.includes("church"))),"Victoire",msg("Prière de Zack sans les lieux requis."));
  add(o.zack_prayer&&!o.legends&&o.excluded_characters.includes("Aerith"),"Équipe",msg("La prière commune nécessite Aerith."));
  add(o.exclude_checks.some(k=>!activeChecks(o,true).some(c=>c.id===k)),"Exploration",msg("Un check exclu est déjà désactivé par tes réglages."));
  return warnings;
}


// MT19937 with integer array seeding and the same bit sampling as the Python
// generator. The local preview retains no location rewards.
async function sha(text) {
  return new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(text)));
}
async function stream(seed,name) {
  const bytes=new DataView((await sha(seed+"::"+name)).buffer);
  const key=Array.from({length:8},(_,i)=>bytes.getUint32(28-4*i));
  while(key.length>1&&key.at(-1)===0) key.pop();
  const mt=new Uint32Array(624);
  mt[0]=19650218;
  const mult=(i,n)=>Math.imul(mt[i-1]^(mt[i-1]>>>30),n);
  for(let i=1;i<624;i++) mt[i]=mult(i,1812433253)+i;
  let index=1;
  for(let j=0;j<624+623;j++) {
    const first=j<624;
    mt[index]=(mt[index]^mult(index,first?1664525:1566083941))+
      (first?key[j%key.length]+j%key.length:-index);
    if(++index===624) {mt[0]=mt[623];index=1;}
  }
  mt[0]=0x80000000;
  index=624;
  function next() {
    if(index===624){
      for(let i=0;i<624;i++){
        const v=(mt[i]&0x80000000)|(mt[(i+1)%624]&0x7fffffff);
        mt[i]=mt[(i+397)%624]^(v>>>1)^((v&1)?0x9908b0df:0);
      }
      index=0;
    }
    let x=mt[index++];
    x^=x>>>11;
    x^=(x<<7)&0x9d2c5680;
    x^=(x<<15)&0xefc60000;
    return (x^(x>>>18))>>>0;
  }
  function below(n) {
    assert(n>0,msg("Aucun élément disponible pour le tirage."));
    let x;
    do x=next()>>>Math.clz32(n); while(x>=n);
    return x;
  }
  function sample(source,k) {
    const work=source.slice(),used=new Set(),out=[];
    let threshold=21;
    if(k>5) threshold+=4**Math.ceil(Math.log(3*k)/Math.log(4));
    for(let i=0;i<k;i++) {
      if(work.length<=threshold) {
        const pick=below(work.length-i);
        out.push(work[pick]);work[pick]=work[work.length-i-1];
      } else {
        let pick=below(work.length);
        while(used.has(pick)) pick=below(work.length);
        used.add(pick);out.push(work[pick]);
      }
    }
    return out;
  }
  return {
    random:()=>((next()>>>5)*67108864+(next()>>>6))/9007199254740992,
    choice:a=>a[below(a.length)], sample,
    shuffle(a){for(let i=a.length-1;i>0;i--){const j=below(i+1);[a[i],a[j]]=[a[j],a[i]];}return a;}
  };
}

async function resolve(seed,o) {
  if(o.mystery) {
    const w = keys(o.weights).length ? o.weights : {
      bossmizer:{true:3,false:1},enemizer:{true:1,false:2},
      entrances:{Regional:3,"By type":2,Vanilla:1},equipment:{Unrestricted:4,Progressive:1,Balanced:2}
    };
    for (const k of keys(w).sort()) {
      let draw=(await stream(seed,"mystery/"+k)).random()*Object.values(w[k]).reduce((s,n)=>s+n,0);
      o[k]=unbox(k,keys(w[k]).sort().find(name=>(draw-=w[k][name])<0));
    }
  }
  assert(o.boss_box+o.monster_box<=100,msg("La somme des pièges dépasse 100 % des coffres."));
  assert(!o.goals.includes("heart")||o.goals.length===1&&!o.random_goals,msg("Heart of the Crater est un objectif exclusif."));
  derive(o);
  if(o.random_goals) {
    assert(o.goal_count<=o.goals.length,msg("Pas assez d’objectifs pour le tirage."));
    const choice=(await stream(seed,"goals")).sample(o.goals,o.goal_count);
    o.goals=keys(C.goals).filter(x=>choice.includes(x));
  }
  const warnings=issues(o);
  if(warnings.length) throw Error(warnings[0][1]);
  return o;
}

async function routeMap(o,digest) {
  const areas=activeAreas(o), shuffle=o.entrances, fixed=new Set(o.fixed_entrances);
  if(o.keep_final) fixed.add("crater");
  const map={...o.plando.entrances};
  assert(keys(map).every(k=>areas.includes(k)&&areas.includes(map[k])&&!fixed.has(k)&&!fixed.has(map[k]))&&
    new Set(Object.values(map)).size===keys(map).length,msg("Vérifie les entrées du plando."));
  const group=k=>{
    const a=C.areas[k],town=a.shop!==null;
    if(shuffle==="Towns"&&!town||shuffle==="Dungeons"&&town) return "fixed-"+k;
    if(shuffle==="Regional") return a.group;
    if(shuffle==="By type"&&!o.mix_groups) return town?"town":"dungeon";
    return "all";
  };
  for (const k of areas) if(fixed.has(k)) map[k]=k;
  const pools=new Map();
  for(const k of areas) {
    if(shuffle==="Vanilla"&&!map[k]&&!Object.values(map).includes(k)) map[k]=k;
    const g=group(k);
    if(!pools.has(g)) pools.set(g,[]);
    pools.get(g).push(k);
  }
  for(const [g,list] of pools) {
    const slots=list.filter(k=>!map[k]), remain=list.filter(k=>!Object.values(map).includes(k));
    assert(slots.length===remain.length,msg("Le plando ne respecte pas les groupes d’entrées."));
    (await stream(digest,"route/"+g)).shuffle(remain);
    slots.forEach((k,i)=>map[k]=remain[i]);
  }
  if(shuffle!=="Vanilla"&&o.safe_start&&!areas.some(k=>!C.areas[k].needs.length&&C.areas[map[k]].level===1)) {
    const options=areas.filter(k=>!fixed.has(k)&&!o.plando.entrances?.[k]), swaps=[];
    for(const x of options) for(const y of options)
      if(!C.areas[x].needs.length&&C.areas[map[y]].level===1&&group(x)===group(y)) swaps.push([x,y]);
    assert(swaps.length,msg("Aucune escale de départ sûre dans ces groupes."));
    const [x,y]=(await stream(digest,"safe")).choice(swaps);
    [map[x],map[y]]=[map[y],map[x]];
  }
  const back={};
  if(shuffle==="Decoupled") {
    const free=areas.filter(k=>!fixed.has(k)), targets=(await stream(digest,"backs")).shuffle(free.slice());
    free.forEach((k,i)=>back[k]=targets[i]);
  }
  return areas.map(k=>{
    const a=C.areas[k],trick=a.glitch;
    return {origin:k,target:map[k],needs:a.needs.map(x=>o.keycards==="Grouped"&&x.startsWith("Keycard ")?"Keycard 60":x),
      trick,shortcut:!!(trick&&o.logic==="Glitch"&&o.tricks.includes(trick)),
      back:shuffle==="Decoupled"?(back[k]||k):"Highwind"};
  });
}

export async function simulate(seed,settings) {
  const input=tournament(seed,settings),o=await resolve(seed,full(input.settings));
  const rules=build(entries(o).filter(([k])=>!C.nonGameplay.includes(k)));
  if(rules.dungeon_layout==="Compact")delete rules.dungeon_layout;
  const digest=Array.from(await sha(canonical([C.version,seed,rules])),n=>n.toString(16).padStart(2,"0")).join("");
  const hash=digest.slice(0,8).toUpperCase(), icons=[];
  let big=BigInt("0x"+digest);
  for(let i=0;i<5;i++,big/=12n) icons.push(Number(big%12n));
  const result={hash,icons,version:C.version,race:o.race,configuration:input};
  const heroes=pool(o),rng=await stream(digest,"start"),lead=o.start==="Random"?rng.choice(heroes):o.start;
  const party=[lead,...rng.sample(heroes.filter(k=>k!==lead),o.start_count-1)];
  const checks=activeChecks(o), routes=await routeMap(o,digest);
  const owned=new Set([...party,...keys(o.inventory)]);
  const opened=routes.filter(r=>r.shortcut||r.needs.every(k=>owned.has(k))).map(r=>r.target);
  assert(checks.length&&opened.length,msg("Il faut au moins un check et une escale accessible."));
  const start=o.random_start?(await stream(digest,"landing")).choice(opened):o.start_area;
  assert(start==="Highwind"||opened.includes(start),msg("Il manque une clé pour le point de départ."));
  const total=checks.length;
  const goals=build(o.goals.map(g=>[g,g==="hybrid"?
    build(["roster","checks","bosses"].filter(k=>o["hybrid_"+k]).map(k=>[k,o["hybrid_"+k]])):
    {[g]:g==="checks"&&o.all_checks?total:(o.targets[g]??C.goals[g].target)}]));
  await validateWorld(o,routes,checks,owned,party,goals,key=>stream(digest,key));
  if(o.race) return result;
  result.tracker={hash,icons,version:C.version,dungeon_layout:o.dungeon_layout,race:o.race,total,logic:o.logic,required:o.required,
    reward:o.reward,goals,start,party,inventory:o.inventory,excluded:o.excluded_characters,routes,checks,
    trackers:build(["map_tracker","character_tracker","boss_tracker","minimap"].map(k=>[k,o[k]]))};
  return result;
}
