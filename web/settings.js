import { msg } from "./locale.js";
import { C } from "./catalog.js";
import { activeAreas, activeChecks, clone, defaults, canonical, full, inventoryLimit, weightFields, goalLimits, numericLimits, typed } from "./seed.js";
import { $, actions, ascii, bounded, button, choice, close, crystal, el, heading, help, input,
  kinds, modal, notify, number, optionName, placeName, run } from "./site.js";
import { label } from "./disc.js";

export const FIRST=msg("Nouvelle partie");
const groups=[FIRST,...Object.keys(C.sections)];
const levelColors=["green","blue","yellow","red","purple"];
const durationLabels=[msg("Court"),msg("Classique"),msg("Étendu"),msg("Endurance")];
const goalColors={shards:"green",huge:"yellow",bosses:"red",weapons:"purple",checks:"yellow",roster:"blue"};
const fieldGroup=Object.fromEntries(Object.entries(C.sections).flatMap(([g,keys])=>keys.map(k=>[k,g])));
const fields=Object.values(C.fields);
const displayKey=k=>["include","exclude","fixed_entrances","start_area"].includes(k)?optionName:k==="sell_price"?x=>x+" %":x=>x;

function baseline(d,t,key) {
  return C.presets[d][t][key]??defaults[key];
}

// A PE2 tournament export records the full rules. Match an imported set to
// the closest preset for comparison only. Never rewrite a player's values.
export function matchingPreset(o) {
  let best=Infinity,profile;
  C.presets.forEach((lengths,d)=>lengths.forEach((_,t)=>{
    const count=Object.keys(o).filter(k=>canonical(o[k])!==canonical(baseline(d,t,k))).length;
    if(count<best){profile={level:d,length:t};best=count;}
  }));
  return profile;
}
export function settingsPane(state,onChange) {
  const sheet=$("#sheet"), nav=$("#sections");
  let group=FIRST;
  const current=()=>state.o;
  const original=k=>baseline(state.level,state.length,k);
  const modified=k=>canonical(state.o[k])!==canonical(original(k));
  const differences=()=>Object.keys(state.o).filter(modified);
  const changed=()=>{mark();onChange();};
  function mark() {
    const count=differences().length;
    state.custom=count>0;
    for(const b of nav.children) {
      b.setAttribute("aria-current",b.dataset.section===group?"true":"false");
      b.classList.toggle("modified",(C.sections[b.dataset.section]||[]).some(modified));
    }
    $("#edited-count").textContent=count;
    $("#edited-label").textContent=count>1?msg("réglages personnalisés"):msg("réglage personnalisé");
    $("#edit-actions").hidden=!count;
    $("#comparison").textContent=C.levels[state.level]+" · "+C.lengths[state.length];
  }
  function enter(g,focus=true) {
    if(!groups.includes(g))return;
    group=g; render();mark();
    if(focus) {
      $("#section-title").focus({preventScroll:true});
      if(matchMedia("(max-width: 950px)").matches||$("#section-title").getBoundingClientRect().top<0)
        $(".pages").scrollIntoView({block:"start"});
    }
  }
  for(const g of groups) {
    const b=button(label(msg(g)),()=>enter(g),"section-link");
    b.dataset.section=g;
    nav.append(b);
  }
  function change(key,value,repaint=true) {
    const o=current();
    o[key]=value;
    if(key==="random_limits"&&!value)o.maximum_knowledge=false;
    if(key==="showdown"&&!value)o.zack_prayer=false;
    if(key==="random_goals"&&value)o.goal_count=Math.min(Math.max(1,o.goals.length),o.goal_count);
    if(key==="goal_count"&&o.random_goals)o.required=Math.min(o.required,o.goal_count);
    if(key==="goals") {
      if(o.goals.includes("heart"))Object.assign(o,{goals:["heart"],required:1,reward:"Victory",random_goals:false});
      o.goal_count=Math.max(1,Math.min(o.goals.length,o.goal_count));
      o.required=Math.max(1,Math.min(o.required,o.random_goals?o.goal_count:o.goals.length));
    }
    if(repaint)render();
    changed();
  }

  function applyPreset(d,t) {
    const load=()=>{
      Object.assign(state,{level:d,length:t,custom:false,o:full(C.presets[d][t])});
      render();changed();
    };
    if(!state.custom){load();return;}
    modal(msg("Changer de préréglage"),help(msg("Les réglages personnalisés seront remplacés. Ton numéro de seed restera le même.")),
      actions(button(msg("Annuler"),close),button(msg("Appliquer"),()=>{close();load();},"primary")));
  }
  function startPage() {
    const o=current(),d=state.level,t=state.length;
    const section=(n,text)=>el("h2","step",el("span","step-index","0"+n),label(text));
    const levels=el("div","levels"),lengths=el("div","lengths");
    C.levels.forEach((name,i)=>{
      const b=button(el("span","row-center",crystal(levelColors[i]),name),()=>applyPreset(i,t));
      b.dataset.level=i;b.setAttribute("aria-pressed",d===i);
      levels.append(b);
    });
    C.lengths.forEach((name,i)=>{
      const b=button(el("span","duration",el("strong","",name),el("small","",C.hours[i])),()=>applyPreset(d,i));
      b.title=durationLabels[i];b.dataset.duration=i;
      b.setAttribute("aria-pressed",t===i);
      lengths.append(b);
    });
    sheet.append(section(1,msg("Difficulté")),levels,section(2,msg("Durée de la partie")),lengths,
      help(msg("Durées estimées pour un joueur qui connaît déjà Final Fantasy VII.")));
    const header=el("div","title-row",heading(msg("Conditions de victoire")),button(msg("Modifier"),()=>enter("Victoire"),"link"));
    const goals=el("div","goal-preview");
    const x=o.required,y=o.random_goals?o.goal_count:o.goals.length;
    const heart=o.goals.includes("heart");
    const count=x===1?msg(" objectif à valider"):msg(" objectifs à valider");
    goals.append(el("div","mission-lead",el("strong","",String(x)),count+msg(" sur ")+y,
      el("span","win-label",heart?msg("Cratère"):o.reward==="Victory"?msg("Victoire directe"):msg("Matéria noire"))));
    if(o.random_goals||o.mystery) {
      goals.append(help(msg("Les missions seront tirées parmi les objectifs sélectionnés.")));
    } else {
      for(const k of o.goals.slice(0,4)) {
        const g=C.goals[k];
        const amount=k==="hybrid"?"× 3":o.all_checks&&k==="checks"?"100 %":"× "+(o.targets[k]??g.target);
        const item=button(el("span","goal-sample",crystal(goalColors[k]||"blue"),
          el("span","",g.fr,el("small","",g.npc+" · "+optionName(g.area))),el("b","",amount)),()=>goToGoal(k),"goal-quick");
        item.title=g.desc;goals.append(item);
      }
      if(o.goals.length>4)goals.append(button("+ "+(o.goals.length-4)+msg(" autres objectifs"),()=>enter("Victoire"),"link"));
    }
    const text=heart?msg("Retrouve la Matéria noire puis parle au chef d’expédition avant le duel final."):
      o.reward==="Victory"?msg("Chaque PNJ valide sa mission. Le dernier termine la partie sans combat contre Sephiroth."):
      msg("Le dernier PNJ te remet la Matéria noire. Rejoins ensuite la grotte du Nord pour le combat final.");
    goals.append(help(text));
    sheet.append(el("div","divider"),header,goals);
    const stats=el("div","rates");
    for(const [k,name] of [["exp","EXP"],["ap","AP"],["gil","Gil"],["drop_rate","Drop"]]) {
      const meter=el("span","bar",el("i",""));
      meter.firstChild.style.width=Math.min(100,o[k]/3)+"%";
      const b=button(el("span","meter",el("span","",name),el("strong","",o[k]+" %"),meter),()=>jump(k),"rate");
      b.title=C.fields[k].help;stats.append(b);
    }
    sheet.append(stats);
  }
  function goToGoal(k) {
    enter("Victoire",false);
    const node=$('[data-goal="'+k+'"]');
    node.scrollIntoView({block:"center"});$("button",node).focus({preventScroll:true});
  }

  function listEditor(f) {
    const o=current(), key=f.id,working=new Set(o[key]),names=new Map();
    if(f.dynamic) {
      for(const c of activeChecks(o,true)) names.set(c.id,placeName(c)+" · "+kinds[c.kind]);
      for(const k of working)if(!names.has(k))names.set(k,k+msg(" (désactivé)"));
    } else f.options.forEach(k=>names.set(k,displayKey(key)(k)));
    const filter=input("search","",msg("Filtrer les choix")),list=el("div","picker"),count=el("b");
    filter.placeholder=msg("Filtrer…");
    const recount=()=>count.textContent=working.size+" / "+names.size;
    function paint(){
      list.replaceChildren();
      for (const [k,display] of names) {
        if(!ascii(display+" "+k).includes(ascii(filter.value)))continue;
        const field=input("checkbox",k);
        field.checked=working.has(k);
        field.onchange=()=>{if(field.checked)working.add(k);else working.delete(k);recount();};
        list.append(el("label","check",field,display));
      }
      if(!list.children.length)list.append(help(msg("Aucun résultat.")));
      recount();
    }
    filter.oninput=paint;paint();
    modal(f.label,help(f.help),el("div","form-row",filter,count),list,actions(
      button(msg("Tout retirer"),()=>{working.clear();paint();}),
      button(msg("Appliquer"),()=>{change(key,[...names.keys()].filter(k=>working.has(k)));close();},"primary")));
    filter.focus();
  }

  function collectionEditor(key) {
    const f=C.fields[key],o=current(),obj=clone(o[key]),list=el("div","entries"),pick=el("div","editor-row");
    let type="items";
    function remove(group,k) {
      if(group) {
        delete obj[group][k];if(!Object.keys(obj[group]).length)delete obj[group];
      } else delete obj[k];
      paint();
    }
    function row(group,k,n) {
      const name=key==="plando"?(C.checks.find(c=>c.id===k)?placeName(C.checks.find(c=>c.id===k)):optionName(k)):
        key==="weights"?C.fields[group].label+" · "+k:k;
      const erase=button("×",()=>remove(group,k),"square");erase.setAttribute("aria-label",msg("Retirer ")+name);
      list.append(el("div","entry",el("span","",name),el("strong","",group==="entrances"?optionName(n):String(n)),erase));
    }
    function paint() {
      list.replaceChildren();
      for(const [group,items] of Object.entries(obj)){
        if(key==="inventory")row(null,group,items);
        else for(const [k,n] of Object.entries(items))row(group,k,n);
      }
      if(!list.children.length) list.append(help(msg("Aucune entrée personnalisée.")));
    }
    function numeric(v,min,max,step,name) {
      return number(v,min,max,step,name);
    }
    function add(group,k,v) {
      if(group){obj[group]??={};obj[group][k]=v;}
      else obj[k]=v;
      paint();
    }
    if(key==="inventory") {
      const options=C.inventory.filter(k=>k!=="Black Materia");
      const qty=numeric(1,1,99,1,msg("Quantité"));
      const name=choice(options,"Potion",msg("Objet"),k=>{
        qty.max=inventoryLimit(k);qty.value=1;
        const old=qty.parentElement;
        old.replaceWith(bounded(qty));
      });
      pick.append(name,bounded(qty),button(msg("Ajouter"),()=>{if(qty.reportValidity())add(null,name.value,Number(qty.value));}));
    } else if(key==="weights") {
      const choices=weightFields().map(k=>[k,C.fields[k].label]).sort((a,b)=>a[1].localeCompare(b[1]));
      const name=choice(choices,"bossmizer","Option",draw), qty=numeric(1,0,10000,1,msg("Poids"));
      function draw() {
        const k=name.value, opt=C.fields[k];
        const value=opt.kind==="number"?numeric(opt.default,opt.min,opt.max,opt.step,msg("Valeur")):
          choice(opt.kind==="bool"?["true","false"]:opt.options,String(opt.default),msg("Valeur"));
        pick.replaceChildren(name,opt.kind==="number"?bounded(value):value,bounded(qty),button(msg("Ajouter"),()=>{
          if(value.reportValidity()&&qty.reportValidity())add(k,value.value,Number(qty.value));
        }));
      }
      draw();
    } else {
      const kind=choice([["items",msg("Objets")],["characters",msg("Héros")],["bosses","Boss"],["entrances",msg("Entrées")]],type,"Type",v=>{type=v;draw();});
      function draw() {
        const places=activeAreas(o).map(k=>[k,optionName(k)]);
        const checks=activeChecks(o).filter(c=>type!=="bosses"||c.kind==="boss");
        const available=type==="entrances"?places:checks.map(c=>[c.id,placeName(c)+" · "+kinds[c.kind]]);
        const rewards=type==="bosses"?checks.map(c=>C.bosses[c.guardian]):type==="characters"?C.heroes:
          type==="entrances"?places:[...C.inventory,"Planet Shard","Vehicle",...C.relics].sort();
        const source=choice(available,available[0]?.[0],msg("Emplacement"));
        const target=choice(rewards,type==="entrances"?rewards[0]?.[0]:rewards[0],msg("Destination ou récompense"));
        pick.replaceChildren(kind,source,target,button(msg("Fixer"),()=>{
          if(source.value&&target.value)add(type,source.value,target.value);
        }));
      }
      draw();
    }
    paint();
    const detail=key==="weights"?msg("Le poids de chaque valeur est relatif aux autres valeurs de la même option. Active Mystery Seed pour lancer les tirages."):key==="plando"?msg("Un placement incompatible avec la progression sera refusé à la validation."):msg("Les clés et les véhicules sont uniques. Le départ accepte jusqu’à 80 matérias.");
    modal(f.label,help(detail),pick,list,actions(button(msg("Annuler"),close),button(msg("Appliquer"),run(()=>{
      if(key==="weights"&&Object.values(obj).some(v=>!Object.values(v).some(Boolean)))throw Error(msg("Il faut au moins un poids positif par option."));
      typed({[key]:obj});
      change(key,obj);close();
    }),"primary")));
  }


  function toggle(name,active,callback) {
    const control=button(el("span","toggle-dot",active?"ON":"OFF"),callback,"toggle");
    control.setAttribute("role","switch");control.setAttribute("aria-label",name);
    control.setAttribute("aria-checked",active);
    return control;
  }
  function field(key) {
    const o=current(),f=C.fields[key],heart=o.goals.includes("heart");
    const noSave=key==="auto_save"&&(o.no_saving||o.ironman)||key==="save_anywhere"&&o.no_saving;
    const value=noSave?false:o[key];
    const note=noSave?msg("Désactivé par ")+(o.no_saving?"No Saving.":"Ironman."):f.help;
    const line=el("div","field"),body=el("div","field-desc",el("h3","",f.label),help(note));
    line.id="field-"+key;
    line.classList.toggle("changed",modified(key));
    if(f.secret)body.prepend(el("span","gold small","SECRET"));
    let control;
    const update=v=>{
      const focused=document.activeElement;
      const keep=focused===document.body||line.contains(focused);
      change(key,v);
      const next=$("#field-"+key+" :is(button,select,input)");
      if(keep&&next)next.focus({preventScroll:true});
    };
    if(f.kind==="bool")control=toggle(f.label,value,()=>update(!value));
    else if(f.kind==="choice") {
      const options=f.options.map(v=>[v,key==="reward"?(v==="Victory"?msg("Victoire directe"):msg("Matéria noire")):displayKey(key)(v)]);
      control=choice(options,value,f.label,update);
    } else if(f.kind==="number") {
      const {min,max}=numericLimits(o,key);
      control=el("div","num",bounded(number(value,min,max,f.step,f.label,update)),el("span","",f.unit));
    } else if(f.kind==="text") {
      control=input("text",value,f.label);
      control.placeholder=msg("Même seed"); control.maxLength=64;
      control.onchange=()=>update(control.value.trim());
    } else if(f.kind==="set") {
      control=button(msg("Choisir (")+value.length+")",()=>listEditor(f));
      if(value.length)body.append(el("div","small teal",value.slice(0,4).map(displayKey(key)).join(", ")+(value.length>4?"…":"")));
    } else {
      const n=key==="inventory"?Object.keys(value).length:Object.values(value).reduce((n,a)=>n+Object.keys(a).length,0);
      control=button(msg("Modifier (")+n+")",()=>collectionEditor(key));
    }
    let disable=noSave||(f.when&&Object.entries(f.when).some(([k,v])=>o[k]!==v))||
      heart&&["required","reward","random_goals","goal_count"].includes(key)||
      key==="zack_prayer"&&!o.showdown||o.race&&C.racePrivate.includes(key)||
      key==="all_checks"&&!o.goals.includes("checks")||key.startsWith("hybrid_")&&!o.goals.includes("hybrid");
    if(disable) {
      line.classList.add("inactive");
      (control.matches("input,button,select")?control:$("input",control)).disabled=true;
    }
    line.append(body,control);
    return line;
  }

  function goals() {
    const o=current();
    const block=el("div","cards"),limits=goalLimits(o);
    for(const g of Object.values(C.goals)) {
      const selected=o.goals.includes(g.id);
      const tile=el("div","goal"+(selected?" selected":""));
      tile.dataset.goal=g.id;
      const press=button(el("span","goal-title",el("span","tick",selected?"✓":""),
        el("span","",g.fr,el("small","",g.fr===g.name?g.npc:g.name))),()=>{
        const next=selected?o.goals.filter(k=>k!==g.id):g.id==="heart"?["heart"]:[...o.goals.filter(k=>k!=="heart"),g.id];
        change("goals",Object.keys(C.goals).filter(k=>next.includes(k)));
        $('button',$('[data-goal="'+g.id+'"]')).focus({preventScroll:true});
      },"goal-heading");
      press.setAttribute("aria-pressed",selected);
      const foot=el("div","goal-footer",el("small","teal",g.npc+" · "+optionName(g.area)));
      if(g.maximum>1&&!(g.id==="checks"&&o.all_checks)) {
        const count=number(o.targets[g.id]??g.target,1,limits[g.id],1,msg("Quota de ")+g.name,n=>{
          const targets={...o.targets,[g.id]:n};change("targets",targets,false);
        });
        count.disabled=!selected||!limits[g.id];
        foot.append(el("label","num", "×", bounded(count)));
      }
      tile.append(press,help(g.desc),foot);block.append(tile);
    }
    sheet.append(el("div","title-row",heading(msg("Objectifs disponibles")),el("b","teal",o.goals.length+" / 25")),block);
  }
  function render(){
    $("#section-title").replaceChildren(label(msg(group)));
    sheet.replaceChildren();
    if(group===FIRST){startPage();return;}
    if(group==="Victoire") {
      sheet.append(help(msg("Chaque mission se termine auprès de son PNJ. Le dernier remet la récompense commune.")));
      const choices=el("div","rules");
      for(const key of ["required","reward","random_goals","goal_count","showdown","zack_prayer"])choices.append(field(key));
      sheet.append(choices);
      goals();
      const extra=el("div","rules");
      for(const key of ["all_checks","hybrid_roster","hybrid_checks","hybrid_bosses"])extra.append(field(key));
      sheet.append(extra);
    } else {
      const list=el("div","rules");
      for(const key of C.sections[group])list.append(field(key));
      sheet.append(list);
    }
  }
  function jump(k) {
    enter(fieldGroup[k],false);
    const dest=$("#field-"+k);
    if(!dest)return;
    dest.scrollIntoView({block:"center"});
    $("button,select,input",dest)?.focus({preventScroll:true});
    dest.classList.add("highlight");
  }
  function search() {
    const node=input("search","",msg("Chercher une option ou un objectif"));
    node.placeholder=msg("Ex. EXP, Permadeath, Bugenhagen…");
    const results=el("div","search-hits");
    function paint(){
      const str=ascii(node.value.trim());
      results.replaceChildren();
      for(const g of Object.values(C.goals)) {
        if(str&&ascii([g.fr,g.name,g.npc,g.desc].join(" ")).includes(str))
          results.append(button(el("span","",g.fr,el("small","",msg("Objectif · ")+g.npc)),()=>{close();goToGoal(g.id);}));
      }
      for(const f of fields) {
        if(["goals","targets"].includes(f.id))continue;
        if(ascii([f.label,f.id,f.help,...f.options||[]].join(" ")).includes(str))
          results.append(button(el("span","",f.label,el("small","",msg(fieldGroup[f.id]))),()=>{close();jump(f.id);}));
      }
      if(!results.children.length)results.append(help(msg("Rien ne correspond à cette recherche.")));
    }
    node.oninput=paint;paint();
    modal(msg("Rechercher un réglage"),node,results);node.focus();
  }
  function describe(k,v) {
    if(typeof v==="boolean")return v?"ON":"OFF";
    if(typeof v==="number")return v+(C.fields[k].unit?" "+C.fields[k].unit:"");
    if(Array.isArray(v))return v.map(x=>C.goals[x]?.name||displayKey(k)(x)).join(", ")||msg("Aucun");
    if(typeof v==="object")return Object.entries(v).map(([a,b])=>
      (C.goals[a]?.name||a)+" × "+(typeof b==="object"?canonical(b):b)).join(", ")||msg("Aucun");
    return displayKey(k)(v)||msg("Par défaut");
  }
  $("#changes").onclick=()=>{
    const list=el("div","change-list");
    for(const k of differences()){
      const base=original(k);
      const before=el("small","",describe(k,base));
      const after=el("span","teal",describe(k,state.o[k]));
      const reset=button(msg("Rétablir"),()=>{close();change(k,clone(base));},"link");
      reset.setAttribute("aria-label",msg("Rétablir ")+C.fields[k].label);
      list.append(el("div","diff-row",el("div","",el("strong","",C.fields[k].label),before,after),reset));
    }
    modal(msg("Mes modifications"),help(msg("Valeurs du préréglage ")+$("#comparison").textContent+msg(" en gris, choix actuels en turquoise.")),list);
  };
  $("#find").onclick=search;
  $("#reset").onclick=()=>modal(msg("Réinitialiser les options"),help(msg("Restaurer le préréglage ")+C.levels[state.level]+" · "+C.lengths[state.length]+msg(" en gardant le numéro de seed ?")),actions(
    button(msg("Annuler"),close),button(msg("Restaurer"),()=>{close();state.custom=false;applyPreset(state.level,state.length);enter(FIRST);},"primary")));
  render();mark();
  return {enter,search,jump,refresh(){render();mark();}};
}
