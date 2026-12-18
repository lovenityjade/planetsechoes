import { msg, english } from "./locale.js";
import { C } from "./catalog.js";
import { activeAreas, activeChecks, clone, defaults, canonical, full, inventoryLimit, weightFields, goalLimits, numericLimits, typed } from "./seed.js";
import { $, actions, ascii, bounded, button, choice, close, crystal, el, heading, help, input,
  kinds, modal, notify, number, optionName, placeName, run } from "./site.js";
import { label } from "./disc.js";

const tr=(en,fr)=>english?en:fr;
const targets={
  shards:tr("Shards","Éclats"),huge:tr("Huge Materia","Méga-Matérias"),
  roster:tr("Heroes","Héros"),checks:"Checks",bosses:tr("Bosses","Boss"),
  weapons:"WEAPON",visits:tr("Regions","Régions"),chests:tr("Chests","Coffres"),
  ground:tr("Pickups","Objets au sol"),summons:tr("Summons","Invocations"),
  relics:tr("Relics","Reliques"),jenova:"Jenova",pagoda:tr("Floors","Étages"),
  reactors:tr("Reactors","Réacteurs"),midgar:tr("Battles","Combats"),
  vehicles:tr("Vehicles","Véhicules"),keys:tr("Keys","Clés"),materia:tr("Materia","Matérias"),
  games:tr("Games","Épreuves"),battle:tr("Rounds","Manches"),rumors:tr("Witnesses","Témoins"),
  northern:tr("Regions","Régions"),reports:tr("Regions","Régions")
};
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
    if((key==="goal_count"||key==="random_goals")&&o.random_goals)o.required=Math.min(o.required,o.goal_count);
    if(key==="goals") {
      if(o.goals.includes("heart"))Object.assign(o,{goals:["heart"],required:1,reward:"Victory",random_goals:false});
      o.goal_count=Math.max(1,Math.min(o.goals.length,o.goal_count));
      o.required=Math.max(1,Math.min(o.required,o.random_goals?o.goal_count:o.goals.length));
    }
    if(["goals","reward"].includes(key)&&!o.goals.includes("heart")&&o.reward==="Victory"&&o.showdown){
      o.showdown=false;o.zack_prayer=false;
      notify(tr("Direct victory turns off Final Showdown.","La victoire directe désactive Final Showdown."));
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
      goals.append(button(tr("View the selection","Voir la sélection"),()=>enter("Victoire"),"link"));
    } else {
      for(const k of o.goals.slice(0,4)) {
        const g=C.goals[k];
        const amount=k==="hybrid"?"× "+["roster","checks","bosses"].filter(k=>o["hybrid_"+k]).length:o.all_checks&&k==="checks"?"100 %":"× "+(o.targets[k]??g.target);
        const item=button(el("span","goal-sample",crystal(goalColors[k]||"blue"),
          el("span","",g.fr,el("small","",g.npc+" · "+optionName(g.area))),el("b","",amount)),()=>goToGoal(k),"goal-quick");
        item.title=g.desc;goals.append(item);
      }
      if(o.goals.length>4)goals.append(button("+ "+(o.goals.length-4)+msg(" autres objectifs"),()=>enter("Victoire"),"link"));
    }
    goals.append(help(missionSummary(o)));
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
    if(!node){pickGoals(k);return;}
    node.scrollIntoView({block:"center"});$("input,summary",node)?.focus({preventScroll:true});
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
    const victoryNotes=group==="Victoire"?{
      random_goals:tr("Off keeps your full list. On draws a fixed subset when the seed is generated.",
        "Désactivé, toute ta liste est en jeu. Activé, le générateur en tire une partie une seule fois."),
      goal_count:tr("How many objectives appear in this seed, drawn from your list of "+o.goals.length+".",
        "Nombre de missions en jeu, tirées parmi les "+o.goals.length+" de ta liste."),
      required:tr("One report per completed objective. Set a smaller number to let the player choose which ones to finish.",
        "Un rapport par objectif rempli. Réduis ce nombre pour laisser le joueur choisir lesquels terminer."),
      reward:tr("Direct victory ends the run here. Black Materia opens the final battle in the Northern Cave.",
        "Avec la victoire directe, la partie se termine ici. Avec la Matéria noire, il reste à battre Sephiroth dans la grotte du Nord.")
    }:{};
    const note=victoryNotes[key]??(noSave?msg("Désactivé par ")+(o.no_saving?"No Saving.":"Ironman."):f.help);
    const caption=key==="random_goals"?tr("Draw at random","Tirage aléatoire"):key==="goal_count"?tr("Objectives in play","Objectifs en jeu"):f.label;
    const line=el("div","field"),body=el("div","field-desc",el("h3","",caption),help(note));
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
    if(f.kind==="bool")control=toggle(caption,value,()=>update(!value));
    else if(f.kind==="choice") {
      const options=f.options.map(v=>[v,key==="reward"?(v==="Victory"?msg("Victoire directe"):msg("Matéria noire")):displayKey(key)(v)]);
      control=choice(options,value,f.label,update);
    } else if(f.kind==="number") {
      const {min,max}=numericLimits(o,key);
      control=el("div","num",bounded(number(value,min,max,f.step,caption,update)),el("span","",f.unit));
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

  function pickGoals(focusId) {
    const o=current(), draft=new Set(o.goals);
    const search=input("search","",tr("Find an objective or NPC","Chercher un objectif ou un PNJ"));
    search.placeholder=search.getAttribute("aria-label");
    const list=el("div","goal-list"), status=el("small","teal");
    status.setAttribute("aria-live","polite");
    const apply=button(msg("Appliquer"),()=>{
      const ids=Object.keys(C.goals).filter(id=>draft.has(id));
      close();
      if(ids.length!==o.goals.length||o.goals.some(id=>!draft.has(id)))change("goals",ids);
      $("#pick-goals").focus({preventScroll:true});
    },"primary");
    const rows=[];
    function refresh(){
      const heart=draft.has("heart");
      status.textContent=heart?tr("Heart of the Crater is played alone.","Au cœur du Cratère se joue seul."):
        !draft.size?tr("Select at least one objective.","Choisis au moins un objectif."):
        tr("Selected","Sélection")+" · "+draft.size;
      apply.disabled=!draft.size;
      for(const [id,row] of rows)row.setAttribute("aria-pressed",draft.has(id));
    }
    for(const g of Object.values(C.goals)){
      const name=el("strong","",g.fr);
      const row=button(el("span","goal-line",el("span","tick"),el("span","",name,
        el("small","",g.desc),el("small","teal",g.npc+" · "+optionName(g.area)))),()=>{
        if(draft.has(g.id))draft.delete(g.id);
        else{
          if(g.id==="heart")draft.clear();
          else draft.delete("heart");
          draft.add(g.id);
        }
        refresh();
      },"goal-option");
      row.dataset.pick=g.id;
      rows.push([g.id,row]);list.append(row);
    }
    const empty=help(msg("Rien ne correspond à cette recherche."));
    empty.hidden=true;list.append(empty);
    search.oninput=()=>{
      const q=ascii(search.value.trim());
      for(const [id,row] of rows)row.hidden=!ascii(row.textContent+" "+C.goals[id].name).includes(q);
      empty.hidden=rows.some(([,row])=>!row.hidden);
    };
    refresh();
    modal(tr("Choose objectives","Choisir les objectifs"),search,
      help(tr("Pick one or more. Heart of the Crater replaces the entire selection.",
        "Choisis une ou plusieurs missions. Au cœur du Cratère remplace toute la sélection.")),
      list,el("div","goal-actions",status,actions(button(msg("Annuler"),close),apply)));
    if(focusId){
      const row=rows.find(([id])=>id===focusId)[1];
      row.focus();row.scrollIntoView({block:"center"});
    }
  }

  function missionSummary(o) {
    const n=o.goals.length, y=o.random_goals?o.goal_count:n, x=o.required;
    if(o.mystery)return tr("Mystery Seed uses your weighted settings. The final rules may differ from this preview.",
      "Mystery Seed utilise tes pondérations. Les règles finales peuvent différer de cet aperçu.");
    if(!n)return tr("Choose at least one objective.","Choisis au moins un objectif.");
    if(o.goals.includes("heart"))return tr("Find Black Materia, report to the expedition chief, then defeat Sephiroth.",
      "Trouve la Matéria noire, parle au chef d’expédition, puis bats Sephiroth.");
    const draw=o.random_goals?tr(`The seed draws ${y} from your list of ${n}. `,`La seed en tire ${y} parmi les ${n} de ta liste. `):"";
    const reports=x===y?(y===1?tr("Complete the objective and talk to its NPC.","Remplis l’objectif et parle à son PNJ."):
      tr(`Complete all ${y} objectives and report each one.`,`Remplis les ${y} objectifs et valide chacun auprès de son PNJ.`)):
      tr(`Complete any ${x} of the ${y} objectives and report each one.`,`Choisis ${x} objectifs sur les ${y} en jeu et valide chacun auprès de son PNJ.`);
    return draw+reports+" "+(o.reward==="Victory"?
      tr("The last report wins the game without fighting Sephiroth.","Le dernier rapport termine la partie sans affronter Sephiroth."):
      tr("The last report grants Black Materia. Defeat Sephiroth to win.","Le dernier rapport donne la Matéria noire. Bats ensuite Sephiroth pour gagner."));
  }

  function goals() {
    const o=current(),limits=goalLimits(o),heart=o.goals.includes("heart");
    const section=(n,title)=>el("h2","step",el("span","step-index","0"+n),title);
    const summary=el("div","route-summary",el("strong","gold",tr("How to win","Comment gagner")),
      el("p","",missionSummary(o)));
    summary.setAttribute("role","status");
    if(!heart)summary.append(el("details","mission-details",
      el("summary","",tr("Example · 2 of 3","Exemple · 2 sur 3")),
      el("p","",tr("Choose 5 objectives, draw 3, and require 2 reports. Only the 3 drawn are in play. If Planet Shards is drawn with a target of 12, bring 12 shards to Bugenhagen for one report. Complete either remaining objective and talk to its NPC for the final reward.",
        "Choisis 5 objectifs, règle le tirage à 3 et demande 2 validations. Seuls les 3 tirés sont en jeu. Si la mission des éclats est tirée avec une cible de 12, rapporte 12 éclats à Bugenhagen pour une validation. Termine ensuite l’une des deux autres missions et parle à son PNJ pour obtenir la récompense finale."))));
    const choose=button(tr("Choose objectives","Choisir les objectifs"),()=>pickGoals(),"primary");
    choose.id="pick-goals";
    sheet.append(summary,el("div","goal-actions",section(1,tr("Your list","Ta sélection")),choose));
    if(!heart)sheet.append(help(tr("Each row counts as one objective. Set the quantity, then talk to the listed NPC once you reach it.",
      "Chaque ligne vaut un objectif. Fixe la quantité à atteindre, puis parle au PNJ indiqué une fois la tâche accomplie.")));
    const block=el("div","mission-list");
    for(const id of o.goals){
      const g=C.goals[id],tile=el("div","goal selected");
      tile.dataset.goal=id;
      const body=el("div","mission-info",el("h3","",g.fr),
        el("small","teal",tr("Report to ","À valider auprès de ")+g.npc+" · "+optionName(g.area)));
      const line=el("div","goal-line",crystal(goalColors[id]||"blue"),body);
      if(g.maximum>1&&!(id==="checks"&&o.all_checks)){
        const count=number(o.targets[id]??g.target,1,limits[id],1,msg("Quota de ")+g.fr,n=>{
          change("targets",{...o.targets,[id]:n},false);
        });
        count.disabled=!limits[id];
        line.append(el("label","goal-target",targets[id],bounded(count)));
      }
      if(o.goals.length>1){
        const remove=button("×",()=>change("goals",o.goals.filter(k=>k!==id)),"square");
        remove.setAttribute("aria-label",tr("Remove ","Retirer ")+g.fr);
        line.append(remove);
      }
      tile.append(line);
      const details=el("details","mission-details",el("summary","",tr("What counts?","Que faut-il faire ?")),help(g.desc));
      tile.append(details);
      if(id==="checks")tile.append(field("all_checks"));
      if(id==="hybrid")for(const k of ["hybrid_roster","hybrid_checks","hybrid_bosses"])tile.append(field(k));
      block.append(tile);
    }
    sheet.append(block);
    if(!heart){
      sheet.append(section(2,tr("How many must you finish?","Combien d’objectifs valider ?")));
      const rules=el("div","rules");
      if(o.goals.length>1||o.random_goals){
        rules.append(field("random_goals"));
        if(o.random_goals)rules.append(field("goal_count"));
        rules.append(field("required"));
      }else rules.append(help(tr("Only one report is needed. Add another objective to choose how many to finish.",
        "Une seule validation suffit. Ajoute un autre objectif pour choisir combien en terminer.")));
      sheet.append(rules,section(3,tr("Last report","Dernier rapport")),field("reward"));
    }else sheet.append(help(tr("Exclusive objective. Black Materia is shuffled into the item pool.",
      "Objectif exclusif. La Matéria noire est mélangée aux objets.")));
    if(heart||o.reward==="Black Materia"||o.showdown){
      sheet.append(field("showdown"));
      if(o.showdown)sheet.append(field("zack_prayer"));
    }
  }
  function render(){
    $("#section-title").replaceChildren(label(msg(group)));
    sheet.replaceChildren();
    if(group===FIRST){startPage();return;}
    if(group==="Victoire")goals();
    else {
      const list=el("div","rules");
      for(const key of C.sections[group])list.append(field(key));
      sheet.append(list);
    }
  }
  function jump(k) {
    enter(fieldGroup[k],false);
    const dest=$("#field-"+k);
    if(!dest){
      if(k==="all_checks"||k.startsWith("hybrid_"))return goToGoal(k==="all_checks"?"checks":"hybrid");
      if(group==="Victoire")notify(tr("Select a compatible objective, draw or ending first.","Sélectionne d’abord un objectif, un tirage ou une fin compatible."));
      return;
    }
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
