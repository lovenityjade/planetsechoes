import { msg } from "./locale.js";
import { C } from "./catalog.js";
import { $, $$, actions, ascii, button, close, dialogInit, displaySeal, el, failure, fileJSON,
  heading, help, kinds, modal, notify, optionName, run, saved, save, trackerGuide } from "./site.js";
import { assert, simulate } from "./seed.js";
import { label, loadSkin } from "./disc.js";
import { cardSlots, observe, project, readFrame, tail } from "./trace.js";

const keys=Object.keys,entries=Object.entries;
const colors={available:msg("Accessible"),partial:msg("Partiel"),locked:msg("Bloqué"),glitch:"Glitch",combat:"Combat",
  cost:msg("Achat"),seen:msg("Vu"),done:msg("Terminé"),unexplored:msg("Entrée ouverte à explorer")};
const tabs={items:msg("Objets"),crew:msg("Équipe"),bosses:"Boss",goals:msg("Objectifs")};
const kindsShown={...kinds};
const statuses=new Set(["available","combat","cost","seen","glitch","unexplored"]);
const listNames=[...C.keys,...C.vehicles,...C.relics,...C.summons];
function shipRooms(m) {
  const rooms={72:"Highwind",74:msg("Quartiers de l’équipage")};
  if(m.dungeon_layout==="Original")Object.assign(rooms,{
    66:msg("Pont extérieur"),73:msg("Salle des opérations"),76:msg("Écurie du Highwind")
  });
  return rooms;
}
const defaults=()=>({owned:new Set(),done:new Set(),bosses:new Set(),approved:new Set(),seen:new Set()});
let changes=defaults(),current=defaults();
let doc,maps={},routes={},byArea=new Map(),roomNames={},roomAreas={};
let tab="items",area="",room="",selected=[],zoom=1,following=false,source="Simulation",stop,connected=false;
let scrolled=false;
let live=false;
dialogInit();

function roomsFor(m,key) {
  return m.dungeon_layout==="Original"?C.originalRooms[key]:C.areas[key].rooms;
}
function verifyManifest(data) {
  const valid=data?.version===C.version&&[undefined,"Compact","Original"].includes(data.dungeon_layout)&&/^[0-9A-F]{8}$/.test(data.hash)&&
    Array.isArray(data.icons)&&data.icons.length===5&&data.icons.every(x=>Number.isInteger(x)&&x>=0&&x<=11)&&
    Array.isArray(data.checks)&&data.total===data.checks.length&&data.total>0&&data.total<=512&&
    new Set(data.checks.map(x=>x.id)).size===data.total&&data.checks.every(c=>c&&!c.hidden&&
      C.checks.some(x=>x.id===c.id&&x.kind===c.kind&&x.area===c.area&&x.room===c.room)&&Array.isArray(c.needs))&&
    Array.isArray(data.routes)&&data.routes.length<=keys(C.areas).length&&
    data.routes.every(r=>Object.hasOwn(C.areas,r.target)&&Object.hasOwn(C.areas,r.origin)&&Array.isArray(r.needs))&&
    data.checks.every(c=>data.routes.some(r=>r.target===c.area))&&
    data.trackers&&data.goals&&keys(data.goals).every(k=>Object.hasOwn(C.goals,k))&&
    Array.isArray(data.party)&&data.party.every(h=>C.heroes.includes(h))&&
    Array.isArray(data.excluded)&&data.inventory;
  assert(valid,msg("Ce fichier tracker.json est incompatible."));
  return data;
}
function verifyMaps(data,m) {
  assert(m&&data?.format==="planets-echoes/maps/1"&&data.hash===m.hash&&data.maps,msg("Les cartes et la seed doivent porter le même hash."));
  const allowed=new Set(["world",...keys(shipRooms(m)),...m.routes.flatMap(r=>roomsFor(m,r.target).map(([id])=>String(id)))]);
  const ids=new Set(m.checks.map(c=>c.id));
  const regions=new Set(m.routes.map(r=>r.target));
  for(const [id,chart] of entries(data.maps)) {
    assert(allowed.has(id)&&typeof chart?.image==="string"&&chart.image.startsWith("data:image/png;base64,iVBORw0KGgo")&&
      chart.image.length<=2200000&&chart.markers,msg("Image de carte incompatible."));
    const header=atob(chart.image.slice(22,54)),u32=i=>[0,1,2,3].reduce((n,k)=>n*256+header.charCodeAt(i+k),0);
    assert(u32(16)<=2048&&u32(20)<=2048,msg("Dimensions de carte incorrectes."));
    for(const [key,pt] of entries(chart.markers)) {
      assert((id==="world"?regions.has(key):key==="@entry"||ids.has(key))&&Array.isArray(pt)&&pt.length===2&&
        pt.every(x=>Number.isFinite(x)&&x>=0&&x<=1),msg("Marqueur incompatible."));
    }
    if(chart.camera)assert(Array.isArray(chart.camera)&&chart.camera.length===17&&chart.camera.every(Number.isFinite),msg("Caméra invalide."));
  }
  return data.maps;
}
function initial(m) {
  return {...defaults(),room:m.start==="Highwind"?72:roomsFor(m,m.start)[0][0],
    party:m.party,owned:new Set([...m.party,...keys(m.inventory)]),counters:{},fallen:new Set(),visited:new Set()};
}
function init(m,origin="Simulation") {
  doc=verifyManifest(m);stop?.();stop=null;live=false;connected=false;
  current=initial(doc);changes=defaults();maps={};source=origin;
  selected=[];following=false;area="";room="";zoom=1;tab="items";
  $("#start").hidden=true;$(".panes").hidden=false;$(".toolbar").hidden=false;
  $(".statusline").hidden=false;
  roomNames=shipRooms(doc);roomAreas={};
  for(const {target:k} of doc.routes) {
    for(const [id,title] of roomsFor(doc,k)){roomNames[id]=title;roomAreas[id]=k;}
  }
  $("#id").textContent=doc.hash;$("#logic").textContent=doc.logic;
  displaySeal($("#seal"),doc.icons);
  updateRoutes();
  $("#legend .unexplored").parentElement.hidden=!doc.discover;
  $('#filter option[value="unexplored"]').hidden=!doc.discover;
  $("#type").replaceChildren(new Option(msg("Tous les types"),""));
  for(const [k,title] of entries(kindsShown))if(doc.checks.some(c=>c.kind===k))$("#type").add(new Option(title,k));
  $("#search").value="";$("#filter").value="";
  const fixed=!doc.trackers.map_tracker;
  $(".map-pane").hidden=fixed&&!doc.trackers.minimap;
  $(".destinations").hidden=fixed;
  $(".panes").classList.toggle("only-small",fixed);
  $(".panes").classList.toggle("no-map",fixed&&!doc.trackers.minimap);
  $("#areas").hidden=$("#rooms").hidden=$("#globe").hidden=fixed;
  if(fixed){following=true;here(false);}
  const sim=saved("simulated."+doc.hash,null,sessionStorage);
  if(sim&&!m.race)for(const k of keys(changes))changes[k]=new Set(sim[k]||[]);
  refresh();
}
const departure=k=>k.startsWith("?");
const areaName=k=>departure(k)?optionName(k.slice(1))+" → ???":optionName(k);
const arrived=k=>current.arrivals?.[k]??("?"+k);
function updateRoutes(){
  routes={};byArea=new Map();
  $("#areas").replaceChildren(new Option(msg("Toutes les régions"),""));
  for(const route of doc.routes){
    const k=doc.discover?arrived(route.origin):route.target;
    routes[k]=route;
    // An undiscovered departure has no known remote checks or room count.
    byArea.set(k,departure(k)?[{area:k,needs:[],departure:true}]:doc.checks.filter(c=>c.area===k));
    $("#areas").add(new Option(areaName(k),k));
  }
  $("#areas").add(new Option("Highwind","ship"));
  if(!room)selected=selected.filter(k=>byArea.has(k));
  if(area&&area!=="ship"&&!byArea.has(area)){area="";room="";selected=[];}
}
function flag(group,key) {return current[group].has(key)!==changes[group].has(key);}
function change(group,key) {
  const set=changes[group];
  if(set.has(key))set.delete(key);else set.add(key);
  if(group==="done"&&flag("done",key))changes.seen.delete(key);
  persist();
}
function persist() {
  if(!doc.race)save("simulated."+doc.hash,Object.fromEntries(entries(changes).map(([k,s])=>[k,[...s]])),sessionStorage);
  refresh();
}
function symbol(s) {return el("i","mark "+s);}
function status(c) {
  if(flag("done",c.id))return "done";
  if(!routes[c.area])return "unexplored";
  if(c.needs.some(k=>!flag("owned",k)))return "locked";
  const route=routes[c.area];
  if(route.needs.some(k=>!flag("owned",k)))return route.shortcut?"glitch":"locked";
  if(c.departure)return "unexplored";
  if(changes.seen.has(c.id))return "seen";
  if(c.kind==="arena"||c.kind==="boss")return "combat";
  return c.kind==="shop"?"cost":"available";
}
function summary(list) {
  const values=list.map(status),done=values.filter(v=>v==="done").length;
  const rest=values.filter(v=>v!=="done");
  let state="done";
  if(rest.length)state=rest.every(v=>v==="locked")?"locked":rest.includes("locked")?"partial":
    rest.includes("available")?"available":rest.at(-1);
  return {done,total:list.length,state};
}
function needs(c) {
  const r=routes[c.area];
  if(status(c)==="done")return msg("Terminé");
  const missing=[...r.needs,...c.needs].filter(k=>!flag("owned",k));
  if(status(c)==="glitch")return "Glitch · "+r.trick;
  return missing.length?msg("Requis · ")+missing.join(" + "):colors[status(c)];
}
function setTab(name) {tab=name;$("#tokens").scrollTop=0;paintTokens();}
function line(text,s,callback,cls="") {
  const b=button(el("span","cell",symbol(s),text),callback,cls);
  b.title=colors[s]||msg("Simulé");
  return b;
}
function paintTokens(){
  const nav=$("#token-tabs"),list=$("#tokens");
  const scroll=list.scrollTop;
  nav.replaceChildren();list.replaceChildren();
  for(const [k,title] of entries(tabs)) {
    if(k==="crew"&&!doc.trackers.character_tracker||k==="bosses"&&!doc.trackers.boss_tracker)continue;
    const item=button(label(title),()=>setTab(k));
    item.setAttribute("aria-pressed",k===tab);item.dataset.tab=k;nav.append(item);
  }
  function group(name,arr,key="owned") {
    if(!arr.length)return;
    const have=arr.filter(k=>flag(key,k)).length;
    list.append(el("h3","group-label",name,el("span","",have+" / "+arr.length)));
    for(const k of arr) {
      const active=flag(key,k),text=key==="bosses"?C.bosses[k]:k;
      if(!text)continue;
      const crew=tab==="crew";
      const body=el("span","token-text",text);
      if(crew&&current.party.includes(text))body.append(el("small","teal",msg("En équipe")));
      if(crew&&current.fallen.has(text))body.append(el("small","warning",msg("Tombé au combat")));
      const idx=C.heroes.indexOf(k);
      if(crew&&idx>=0) {
        const portrait=el("i","portrait");
        portrait.style.setProperty("--portrait","var(--hero"+idx+")");
        body.prepend(portrait);
      }
      const manual=changes[key].has(k);
      const b=line(body,manual?"manual":active?"available":"done",()=>change(key,k),
        "token"+(active?" held":"")+(manual?" edited":""));
      b.dataset.key=k;b.setAttribute("aria-pressed",active);
      b.title=manual?msg("Annuler ce changement"):active?msg("Simuler le retrait"):msg("Simuler l’acquisition");
      list.append(b);
    }
  }
  const all=doc.abi?keys(doc.abi.items):[...new Set([...doc.routes.flatMap(r=>r.needs),...doc.checks.flatMap(c=>c.needs),
    ...keys(doc.inventory),...C.relics,...C.summons,...C.vehicles,"Black Materia",...C.heroes])];
  if(tab==="items"){
    const visible=arr=>arr.filter(k=>all.includes(k));
    group(msg("Objets clés"),visible(C.keys));group(msg("Véhicules"),visible(C.vehicles));
    group(msg("Reliques"),visible(C.relics));group(msg("Invocations"),visible(C.summons));
    if(!list.childElementCount)list.append(help(msg("Aucun objet suivi pour cette partie.")));
  }else if(tab==="crew"){
    group(msg("Héros"),C.heroes.filter(h=>!doc.excluded.includes(h)&&all.includes(h)));
    group(msg("Soutiens"),C.supports.filter(h=>all.includes(h)));
  }else if(tab==="bosses"){
    const set=doc.abi?keys(doc.abi.bosses):doc.checks.filter(c=>c.guardian).map(c=>String(c.guardian));
    group(msg("Gardiens"),set,"bosses");
    if(!set.length)list.append(help(msg("Aucun gardien actif.")));
  }else{
    for(const [k,targets] of entries(doc.goals)) {
      const info=C.goals[k];
      const title=el("div","report",el("h3","",info.fr),help(info.npc+" · "+optionName(info.area)));
      for(const [id,n] of entries(targets)){
        let v=current.counters[id]||0;
        if(id==="checks")v=summary(doc.checks).done;
        if(id==="roster")v=C.heroes.filter(k=>flag("owned",k)).length;
        if(id==="bosses"&&!live)v=(doc.abi?keys(doc.abi.bosses):keys(C.bosses)).filter(k=>flag("bosses",k)).length;
        title.append(el("div","target "+(v>=n?"teal":""),C.goals[id].fr,el("b","",v+" / "+n)));
      }
      title.append(line(flag("approved",k)?msg("Validé"):msg("À rapporter"),flag("approved",k)?"available":"done",()=>change("approved",k),"token held"));
      list.append(title);
    }
    list.append(help(doc.reward==="Black Materia"?msg("Récompense finale · Matéria noire"):doc.goals.heart?msg("Matéria noire dans le pool."):msg("Victoire au dernier rapport.")));
  }
  list.scrollTop=scroll;
}
function isVisible(c) {
  if(!routes[c.area])return false;
  const s=$("#filter").value,type=$("#type").value,term=ascii($("#search").value.trim());
  if(type&&type!==c.kind)return false;
  if(s==="missing"?status(c)==="done":s==="open"?!statuses.has(status(c)):s&&status(c)!==s)return false;
  return !term||ascii([areaName(c.area),c.label,roomNames[c.room],kinds[c.kind],...routes[c.area].needs,...c.needs,
    optionName(routes[c.area].origin)].join(" ")).includes(term);
}
function groupButton(name,checks,action,cls="") {
  if(!checks.length)return button(el("span","group-text",name),action,"group-btn transit "+cls);
  const {state,done,total}=summary(checks);
  const counter=checks.some(c=>c.departure)?"?":done+"/"+total;
  const b=line(el("span","group-text",name,el("b","",counter)),state,action,"group-btn "+cls);
  b.dataset.status=state;
  return b;
}
function checkRow(c) {
  const state=status(c);
  const title=el("span","check-title",kinds[c.kind]+" · "+c.label,el("small","",needs(c)));
  const check=line(title,state,()=>change("done",c.id),"check-row");
  check.dataset.id=c.id;check.setAttribute("aria-pressed",state==="done");
  check.title=msg("Simuler ce check · ")+c.label;
  const eye=button(msg("Vu"),()=>change("seen",c.id),"seen-btn");
  eye.setAttribute("aria-pressed",changes.seen.has(c.id));eye.disabled=state==="done";
  return el("div","check-wrap",check,eye);
}
function paintLocations(){
  const list=$("#locations"),scroll=list.scrollTop;
  list.replaceChildren();
  let n=0;
  for(const [key,checks] of byArea){
    const visible=checks.filter(isVisible);
    if(!visible.length)continue;
    if(!departure(key))n+=visible.length;
    const row=groupButton(areaName(key),visible,()=>selectArea(key),key===area?"chosen":"");
    row.dataset.area=key;
    list.append(row);
    if(departure(key)){
      if(selected.includes(key))list.append(help(needs(visible[0])));
      continue;
    }
    if(key===area||$("#search").value.trim()){
      if(routes[key].origin!==key)list.append(help(msg("Entrée · ")+optionName(routes[key].origin)));
      for(const c of visible) {
        const b=line(el("span","",roomNames[c.room]+" · "+kinds[c.kind],el("small","",needs(c))),status(c),
          ()=>selectRoom(String(c.room),[c.id]),"local-btn"+(String(c.room)===room?" chosen":""));
        b.title=c.label;list.append(b);
      }
    }
  }
  if(!list.childElementCount)list.append(help(msg("Aucun check ne correspond aux filtres.")));
  $("#remaining").textContent=String(n);
  list.scrollTop=scroll;
  if(scrolled) {
    const current=$(".chosen",list);
    if(current)list.scrollTop=current.offsetTop-list.offsetTop-6;
    scrolled=false;
  }
}


function selectArea(key) {
  if(departure(key)){area="";room="";selected=[key];zoom=1;following=false;refresh();return;}
  if(!key) {area="";room="";selected=[];zoom=1;following=false;refresh();return;}
  const choices=byArea.get(key)||[];
  const check=choices.find(c=>isVisible(c)&&status(c)!=="done")||choices.find(isVisible)||choices[0];
  area=key;
  selectRoom(String(check?.room??(key==="ship"?72:roomsFor(doc,key)[0][0])));
}
function selectRoom(value,ids=[]) {
  room=value;
  area=roomAreas[value]||"ship";selected=ids;
  zoom=1;following=false;scrolled=true;refresh();
}
function here(repaint=true) {
  const id=String(current.room);
  if(doc.discover&&roomAreas[id]&&!routes[roomAreas[id]])return;
  if(roomNames[id]===undefined) {
    if(repaint)notify(msg("La salle actuelle n’est pas dans l’atlas."));
    return;
  }
  following=true;room=id;area=roomAreas[id]||"ship";selected=[];zoom=1;scrolled=true;
  if(repaint)refresh();
}
function visibleHere(){
  if(!doc.trackers.map_tracker)return c=>String(c.room)===String(current.room);
  return isVisible;
}
function placeMarker(point,x,y) {
  point.style.left=(100*x)+"%";point.style.top=(100*y)+"%";
}
function setPoint(ids) {
  if(!room&&ids.length===1){selectArea(ids[0]);return;}
  selected=ids;paintMap();
}
function paintMap(){
  const chart=maps[room||"world"], target=$("#map-root"),panel=$("#point-panel");
  const viewport=$("#viewport");
  if($(".map-pane").hidden)return;
  $("#globe").disabled=!room;
  $("#local").setAttribute("aria-pressed",following);
  $("#areas").value=area;
  const browse=area&&doc.trackers.map_tracker;
  $("#rooms").hidden=!browse;
  const next=$("#next-room");
  next.hidden=!browse||area==="ship";
  next.disabled=true;
  next.onclick=null;
  const rooms=[];
  if(browse) {
    const choices=area==="ship"?entries(shipRooms(doc)):roomsFor(doc,area);
    const visible=(byArea.get(area)||[]).filter(isVisible);
    for(const [k,name] of choices){
      const checks=visible.filter(c=>c.room===k);
      const {done,total}=summary(checks);
      rooms.push({id:String(k),name,checks,done,total});
    }
    $("#rooms").replaceChildren(...rooms.map(({id,name,done,total})=>
      new Option(total?name+" · "+done+"/"+total:name,id)));
    $("#rooms").value=room;
    const index=rooms.findIndex(r=>r.id===room);
    const pending=[...rooms.slice(index+1),...rooms.slice(0,index)].find(r=>r.done<r.total);
    if(pending){
      next.disabled=false;
      next.onclick=()=>selectRoom(pending.id);
    }
  }
  const title=room?((area==="ship"?"":optionName(area)+" · ")+roomNames[room]):msg("Carte du monde");
  $("#location").textContent=title;
  const position=viewport.scrollTop,offset=viewport.scrollLeft;
  panel.replaceChildren();
  const local=doc.checks.filter(c=>String(c.room)===room&&visibleHere()(c));
  const grouped=[];
  if(!chart){
    const message=el("div","no-image",heading(msg("Atlas de la partie")),
      help(msg("Importe maps.json depuis ton ZIP privé pour afficher les vraies cartes PS1 et leurs marqueurs.")),
      button(msg("Charger les cartes"),()=>$("#source").click()));
    target.replaceChildren(message);viewport.classList.add("compact");
  }else{
    viewport.classList.remove("compact");
    const old=$("img",target);
    let box=$(".map-stage",target);
    if(!old||old.dataset.room!==(room||"world")) {
      const img=el("img");
      img.src=chart.image;img.alt=title;img.draggable=false;img.dataset.room=room||"world";
      box=el("div","map-stage",img);
      target.replaceChildren(box);
    } else $$(".point,.player",box).forEach(n=>n.remove());
    box.style.width=zoom*100+"%";
    const allowed=new Set(room?local.map(c=>c.id):[...byArea].filter(([k,cs])=>cs.some(isVisible)).map(([k])=>k));
    for(const [point,[x,y]] of entries(chart.markers)) {
      const k=!room&&doc.discover?arrived(point):point;
      if(!allowed.has(k))continue;
      const near=grouped.find(g=>Math.abs(x-g.x)<0.024/zoom&&Math.abs(y-g.y)<0.035/zoom);
      if(near)near.ids.push(k);
      else grouped.push({x,y,ids:[k]});
    }
    for(const {x,y,ids} of grouped){
      const checks=room?local.filter(c=>ids.includes(c.id)):ids.flatMap(k=>byArea.get(k).filter(isVisible));
      const {state,done,total}=summary(checks),text=room?checks.map(c=>c.label):ids.map(areaName);
      const b=button("",()=>setPoint(ids),"point "+state+(ids.some(k=>selected.includes(k))?" focused":""));
      const details=checks.some(c=>c.departure)?"":("  "+done+"/"+total);
      b.title=text.join(" · ")+details+" · "+colors[state];b.setAttribute("aria-label",b.title);
      b.dataset.count=String(ids.length);b.dataset.status=state;
      if(ids.length>1)b.append(el("span","many",String(ids.length)));
      placeMarker(b,x,y);box.append(b);
    }
    if(room===String(current.room)||!room&&roomAreas[current.room]) {
      const hereArea=roomAreas[current.room];
      const pos=room?project(chart.camera,current.point)||chart.markers["@entry"]:
        chart.markers[doc.discover?routes[hereArea]?.origin:hereArea];
      if(pos) {
        const player=el("i","player");player.title=msg("Position actuelle");
        placeMarker(player,...pos);box.append(player);
      }
    }
    viewport.scrollLeft=offset;viewport.scrollTop=position;
  }
  for(const k of ["out","in","zoom"])$("#"+k).disabled=!chart||k==="out"&&zoom<=1||k==="in"&&zoom>=4;
  $("#zoom").textContent=zoom+"×";
  const count=room?local.length:doc.checks.filter(isVisible).length;
  if(room) {
    const title=el("div","title-row",heading(msg("Checks de la salle")));
    if(selected.length)title.append(button(msg("Voir tous (")+count+")",()=>{selected=[];paintMap();},"link"));
    panel.append(title);
    const visible=selected.length?local.filter(c=>selected.includes(c.id)):local;
    if(!visible.length) panel.append(help(msg("Aucun check visible dans cette salle.")));
    visible.forEach(c=>panel.append(checkRow(c)));
    if(area!=="ship"&&doc.trackers.map_tracker) {
      const places=el("div","area-rooms");
      for(const {id,name,checks} of rooms){
        const b=groupButton(name,checks,()=>selectRoom(id),id===room?"chosen":"");
        places.append(b);
      }
      panel.append(heading(msg("Salles")),places);
    }
  }else{
    if(selected.length) {
      panel.append(el("div","title-row",heading(msg("Destinations à ce point")),button(msg("Tout afficher"),()=>{selected=[];paintMap();},"link")));
    }else panel.append(heading(chart?msg("Points partagés"):msg("Régions disponibles")));
    const groups=el("div","area-rooms");
    if(selected.length||!chart) {
      for(const k of (selected.length?selected:byArea.keys())){
        const checks=byArea.get(k)?.filter(isVisible);
        if(checks?.length)groups.append(groupButton(areaName(k),checks,()=>selectArea(k)));
        if(departure(k)&&checks?.length&&selected.includes(k))groups.append(help(needs(checks[0])+msg(" · Destination révélée à l’arrivée.")));
      }
    } else {
      for(const {ids} of grouped.filter(x=>x.ids.length>1)) {
        const places=ids.map(areaName);
        const group=groupButton(places[0]+" + "+(places.length-1),ids.flatMap(k=>byArea.get(k).filter(isVisible)),()=>setPoint(ids));
        group.title=places.join(" · ");groups.append(group);
      }
    }
    if(!groups.childElementCount)groups.append(help(chart?msg("Choisis un carré sur la carte ou une destination dans la liste."):msg("Aucune région ne correspond aux filtres.")));
    panel.append(groups);
  }
}
function refresh(){
  if(!doc)return;
  const {done,total}=summary(doc.checks);
  $("#collected").textContent=done+" / "+total;
  $("#reports").textContent=keys(doc.goals).filter(k=>flag("approved",k)).length+" / "+doc.required;
  const modified=Object.values(changes).some(s=>s.size);
  $("#status").textContent=source+(modified?msg(" · Simulation active"):"")+(current.cleared?" · Victoire":"");
  $("#team").textContent=doc.trackers.character_tracker?current.party.join(" • "):"";
  $("#reset-sim").disabled=!modified;
  $("#disconnect").hidden=!connected;
  paintTokens();paintLocations();paintMap();
}
function scale(to) {
  const box=$("#viewport"),width=box.clientWidth,height=box.clientHeight;
  const x=(box.scrollLeft+width/2)/zoom, y=(box.scrollTop+height/2)/zoom;
  zoom=Math.min(4,Math.max(1,to));paintMap();
  box.scrollTo(x*zoom-width/2,y*zoom-height/2);
}
$("#out").onclick=()=>scale(zoom-.5);
$("#in").onclick=()=>scale(zoom+.5);
$("#zoom").onclick=()=>scale(1);
$("#viewport").addEventListener("wheel",e=>{
  if(!e.ctrlKey||!maps[room||"world"])return;
  e.preventDefault();scale(zoom+(e.deltaY<0?.5:-.5));
},{passive:false});
$("#local").onclick=()=>here();
$("#globe").onclick=()=>selectArea("");
$("#areas").onchange=e=>selectArea(e.target.value);
$("#rooms").onchange=e=>selectRoom(e.target.value);
for(const node of $$("#filter,#type,#search"))node.oninput=()=>{selected=[];refresh();};
$("#reset-sim").onclick=()=>{changes=defaults();persist();};
for(const [k,s] of entries(colors))$("#legend").append(el("span","",symbol(k),s));
$("#legend").append(el("span","",symbol("here"),msg("Ici")));

function resetConnection() {
  stop?.();stop=null;live=false;connected=false;
}
function applySnapshot(next,name,stale=false) {
  const switchRoom=current.room!==next.room;
  current=next;live=true;connected=true;source=name+(stale?msg(" · Dernier relevé"):"");
  if(doc.discover)updateRoutes();
  if(following&&switchRoom)here(false);
  refresh();
}
function attach(read,name) {
  resetConnection();close();
  connected=true;source=msg("Connexion…");refresh();
  stop=observe(read,doc,(snapshot,stale)=>applySnapshot(snapshot,name,stale),message=>{
    source=message;$("#status").textContent=message;
  });
}
$("#disconnect").onclick=()=>{resetConnection();source="Simulation";current=initial(doc);updateRoutes();refresh();};
$("#load").onclick=()=>modal(msg("Importer"),help(msg("Choisis tracker.json et maps.json ensemble ou séparément dans l’archive de ta seed. Les fichiers restent sur cet appareil.")),
  actions(button(msg("Piste pour l’interface PS1"),()=>$("#skin").click()),button(msg("Choisir les fichiers JSON"),()=>$("#source").click(),"primary")));
$("#skin").onchange=run(async event=>{
  const f=event.target.files[0];event.target.value="";if(!f)return;
  await loadSkin(f);close();refresh();notify(msg("Habillage PlayStation chargé."));
});
$("#source").onchange=run(async event=>{
  const files=Array.from(event.target.files);event.target.value="";
  if(!files.length)return;
  assert(files.length<=2,msg("Choisis tracker.json et maps.json."));
  let tracker=null,atlas=null;
  for(const f of files) {
    const data=await fileJSON(f,192*1024*1024);
    if(data.format==="planets-echoes/maps/1")atlas=data;
    else tracker=verifyManifest(data);
  }
  const imported=atlas?verifyMaps(atlas,tracker||doc):null;
  if(tracker){
    const previous=doc?.hash===tracker.hash?maps:{};
    init(tracker,msg("Tracker importé"));maps=previous;
    save("sim",tracker,sessionStorage);
  }
  if(imported)maps=imported;
  close();refresh();notify(imported?keys(imported).length+msg(" cartes chargées."):msg("Tracker chargé."));
});


$("#instructions").onclick=()=>modal(msg("Guide du tracker web"),
  actions(button(msg("Importer"),()=>$("#load").click(),"primary"),
    button(msg("Relier l’émulateur"),()=>$("#connect").click())),
  trackerGuide(),heading(msg("Aide du tracker")),
  help(msg("Clique sur un objet, un personnage ou un boss pour tester son effet. « Annuler la simulation » rétablit immédiatement le dernier relevé réel.")),
  help(msg("Un carré indique un groupe de checks. Choisis un carré avec un chiffre pour voir les destinations qui se partagent le même point. Depuis une salle, clique sur le nom du check pour simuler sa collecte.")),
  help(msg("Les photos des salles et la carte du monde sont importées uniquement depuis maps.json. Avec un relevé connecté, « Ici » suit la position du groupe. Le zoom fonctionne aussi avec Ctrl et la molette.")),
  help(msg("À pied, ouvre Triangle → Echoes pour accéder au tracker du jeu, même hors connexion. Les recrutements secrets se découvrent grâce aux rumeurs.")),
  actions(button(msg("Importer"),()=>$("#load").click(),"primary")));
$("#connect").onclick=()=>{
  if(!doc?.abi) {
    modal(msg("Associer une partie"),help(msg("Pour lire les données réelles, importe le fichier tracker.json extrait de l’archive de ta seed.")),
      actions(button(msg("Importer"),()=>$("#source").click(),"primary")));return;
  }
  const controls=el("div","stack");
  const local=["localhost","127.0.0.1"].includes(location.hostname);
  if(local&&location.port!=="17879")controls.append(button(msg("Compagnon local"),run(async()=>{
    const read=async()=>{
      const response=await fetch("./state",{cache:"no-store"});
      assert(response.ok,msg("Ouvre le tracker depuis la passerelle locale."));
      return await response.json();
    };
    await read();attach(read,msg("Compagnon local"));
  }),"primary"));
  if(typeof window.showOpenFilePicker==="function")controls.append(button(msg("Suivre un journal local"),run(async()=>{
    let file;
    try{[file]=await showOpenFilePicker({multiple:false,types:[{description:msg("DuckStation ou BizHawk"),accept:{"text/plain":[".log",".txt"]}}]});}
    catch(e){if(e.name==="AbortError")return;throw e;}
    attach(async()=>tail(await file.getFile()),msg("Journal en direct"));
  }),"primary"));
  controls.append(button(msg("Lire un relevé enregistré"),()=>$("#static-log").click()),
    button(msg("Lire une carte mémoire"),()=>$("#card").click()));
  modal(msg("Relier l’émulateur"),
    help(msg("DuckStation · Active le journal TTY du BIOS et la journalisation sur fichier au niveau Info. À pied, ouvre Triangle → Echoes et active Web tracker. Sélectionne le journal de DuckStation.")),
    help(msg("BizHawk · Lance le lecteur echoes.lua et choisis live.log. Avec un autre navigateur, ouvre le tracker servi par le compagnon local.")),
    help(msg("Seuls les relevés de cette seed sont utilisés. Un journal peut rester inchangé pendant un combat ou dans un menu.")),controls);
};
$("#static-log").onchange=run(async e=>{
  const f=e.target.files[0];e.target.value="";if(!f)return;
  const data=readFrame((await tail(f)).frame,doc);
  resetConnection();close();applySnapshot(data,msg("Relevé importé"));
});
$("#card").onchange=run(async e=>{
  const f=e.target.files[0];e.target.value="";if(!f)return;
  assert(f.size===131072,msg("Utilise une carte mémoire brute de 128 Kio."));
  const slots=cardSlots(new Uint8Array(await f.arrayBuffer()),doc);
  modal(msg("Sauvegardes de cette seed"),...slots.map(({block,data})=>button(
    msg("Bloc ")+block+" · "+(data.counters.checks||0)+" checks · "+data.party.join(", "),
    ()=>{resetConnection();close();applySnapshot(data,msg("Carte mémoire · bloc ")+block);}
  )));
});
async function boot(){
  const cached=saved("sim",null,sessionStorage);
  if(cached){
    try{init(cached,cached.abi?msg("Prêt à relier"):msg("Simulation locale"));return;}catch{}
  }
  const demo=await simulate("Planet 7",C.presets[2][1]);
  init(demo.tracker,msg("Démonstration · Importe tracker.json pour ta partie"));
}
boot().catch(failure);
