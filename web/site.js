import { msg, serverMessage, english, translatePage, changeLanguage } from "./locale.js";
import { C } from "./catalog.js";
import { label } from "./disc.js";
import { canonical } from "./seed.js";

if(typeof document!=="undefined")translatePage();
export const $ = (selector,parent=document)=>parent.querySelector(selector);
export const $$ = (selector,parent=document)=>Array.from(parent.querySelectorAll(selector));
export function el(tag,cls="",...children) {
  const item=document.createElement(tag);
  if(cls) item.className=cls;
  item.append(...children.filter(v=>v!==undefined&&v!==null));
  return item;
}
export function button(text,onClick,cls="") {
  const b=el("button",cls,text);
  b.type="button";
  b.addEventListener("click",onClick);
  return b;
}
export function input(type,value="",name="") {
  const node=el("input");
  node.type=type;node.value=value;
  if(name) node.setAttribute("aria-label",name);
  return node;
}
export function choice(options,value,name,change=()=>{}) {
  const select=el("select");
  select.setAttribute("aria-label",name);
  for(let option of options) {
    const [id,display]=Array.isArray(option)?option:[option,option];
    select.add(new Option(display,id));
  }
  select.value=value;
  select.onchange=()=>change(select.value);
  return select;
}
export function number(value,min,max,step,name,change) {
  const field=input("number",value,name);
  Object.assign(field,{min,max,step,required:true});
  // Keep partial values editable (including the minus sign and leading digits).
  field.oninput=()=>{
    if(field.validity.rangeOverflow){
      field.value=field.max;
      if(change)notify(msg("Limite atteinte")+" · "+name+" · "+field.max);
    }
  };
  if(change)field.onchange=()=>{
    if(!field.validity.valid){
      const raw=Number.isFinite(field.valueAsNumber)?field.valueAsNumber:value;
      field.value=Math.max(min,Math.min(max,min+Math.round((raw-min)/step)*step));
      notify(msg("Valeur ajustée")+" · "+name+" · "+field.value);
    }
    value=field.valueAsNumber;
    change(value);
  };
  return field;
}
export function bounded(field) {
  const range=el("small","range");
  const describe=()=>{
    const {min,max,step}=field;
    const text=Number(max)<Number(min)?msg("Indisponible"):
      (min===max?min:min+" – "+max)+(Number(step)>1?" · "+msg("Pas de ")+step:"");
    range.textContent=text;
    field.setAttribute("aria-description",text);
  };
  describe();
  return el("span","bounded",field,range);
}
export function heading(text) {return el("h2","",label(text));}
export const help = s=>el("p","hint",s);
export const actions = (...list)=>el("div","buttons",...list);
export const optionName = k=>C.areas[k]?.name??k;
export const placeName = c=>optionName(c.area)+" · "+c.label;
export const kinds={ground:msg("Au sol"),chest:msg("Coffre"),npc:"Mission",recruit:msg("Rencontre"),boss:"Boss",
                    game:msg("Mini-jeu"),shop:msg("Boutique"),arena:msg("Arène"),puzzle:msg("Énigme")};
export function crystal(color="green") {
  const icon=el("i","gem "+color);
  icon.setAttribute("aria-hidden","true");
  return icon;
}
export function displaySeal(container,icons) {
  container.replaceChildren(...icons.map(n=>{
    const orb=el("i","coin coin-"+n);
    orb.dataset.icon=String(n);
    orb.title=msg("Icône ")+(n+1);
    orb.style.setProperty("--image","var(--seal"+n+")");
    return orb;
  }));
  container.setAttribute("aria-label",msg("Icônes ")+icons.map(n=>n+1).join(", "));
}
let toastTimer;
export function notify(text,failed=false) {
  const bar=$("#toast");
  ($("#modal")?.open?$("#modal"):document.body).append(bar);
  bar.textContent=text; bar.classList.toggle("warning",failed); bar.hidden=false;
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>bar.hidden=true,failed?8000:4000);
}
export const failure=error=>notify(error.message||String(error),true);
export const run=fn=>async (...args)=>{try{return await fn(...args);}catch(e){failure(e);}};
export function modal(title,...content) {
  const box=$("#modal"),body=$("#dialog-inner");
  $("#modal-title").replaceChildren(label(title));
  body.replaceChildren(...content.filter(node=>node!=null));
  box.scrollTop=0;
  if(!box.open) box.showModal();
  return body;
}
export function close() {$("#modal").close();}
export function dialogInit() {
  initAlpha();
  $("#close").onclick=close;
  $("#modal").addEventListener("click",event=>{
    if(event.target!==$("#modal"))return;
    const {top,left,right,bottom}=event.target.getBoundingClientRect();
    if(event.clientX<left||event.clientX>right||event.clientY<top||event.clientY>bottom) close();
  });
}
export function download(asset,name) {
  const a=el("a");
  a.download=name;
  a.href=URL.createObjectURL(asset);
  document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
export function downloadJSON(o,name) {
  download(new Blob([canonical(o)+"\n"],{type:"application/json"}),name);
}
export async function fileJSON(file,limit=65536) {
  if(!file||file.size>limit) throw Error(msg("Le fichier est trop volumineux."));
  try {return JSON.parse(await file.text());}
  catch {throw Error(msg("Fichier JSON illisible."));}
}
export function copy(node) {
  return run(async ()=>{
    node.focus();node.select();
    await navigator.clipboard.writeText(node.value);
    notify(msg("Copié dans le presse-papiers."));
  });
}
export function ascii(s) {
  return String(s).normalize("NFD").replace(/\p{Diacritic}/gu,"").toLowerCase();
}
export function link(href,text) {
  const a=el("a","",text);a.href=href;return a;
}
export const hosted=location.protocol==="https:"&&(
  location.hostname==="planetsechoes.com"||
  (location.hostname==="thelovenityjade.me"&&location.pathname.startsWith("/ff7pe/")));
export async function api(path,options={},token) {
  const headers = {...options.headers};
  if(token) headers.Authorization="Bearer "+token;
  if(options.body!==undefined&&!(options.body instanceof Blob)){
    headers["Content-Type"]="application/json";
    options={...options,body:JSON.stringify(options.body)};
  }
  const res=await fetch("api/v2/"+path,{...options,headers,credentials:"omit",redirect:"error",cache:"no-store",referrerPolicy:"no-referrer"});
  if(!res.ok) {
    const err=await res.json().catch(()=>({}));
    const e=Error(serverMessage(err.error)||msg("Service privé indisponible.")); e.status=res.status;throw e;
  }
  return path==="job/download"?res:res.json();
}
export const diskSize=n=>(n/1048576).toLocaleString(msg("fr-CA"),{maximumFractionDigits:1})+msg(" Mio");
export function saved(key,fallback=null,storage=localStorage) {
  try{return JSON.parse(storage.getItem("pe2."+key))??fallback;}catch{return fallback;}
}
export function save(key,value,storage=localStorage) {
  storage.setItem("pe2."+key,JSON.stringify(value));
}

function initAlpha(){
  const languages=$(".language-switch");
  const picker=languages.cloneNode(true);
  for(const group of [languages,picker]){
    for(const choice of group.querySelectorAll("a")){
      const active=choice.lang===(english?"en":"fr");
      if(active)choice.setAttribute("aria-current","true");
      choice.addEventListener("click",event=>{
        if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
        event.preventDefault();
        if(!active)changeLanguage();
      });
    }
  }
  const panel=el("dialog","window modal alpha");
  panel.id="alpha";
  panel.setAttribute("aria-labelledby","alpha-title");
  const title=el("h2","",english?"Public alpha":"Alpha publique");
  title.id="alpha-title";
  const heading=el("div","title-row",title,picker);
  const tracker=!!$("#connect");
  const local=["127.0.0.1","localhost"].includes(location.hostname);
  const scope=tracker?
    (english?"Import your own tracker files or try the demo. Simulated checks won’t change your game.":"Importe tes fichiers de suivi ou essaie la démo. Les simulations ne modifient pas ta partie."):
    local||hosted?(english?"Build one patched disc from your three US PlayStation BIN files. The server deletes its copies of the originals before delivery. Your private download lasts 24 hours.":"Génère un disque patché à partir de tes trois BIN PlayStation US. Le serveur supprime ses copies des originaux avant la livraison. Ton téléchargement privé reste disponible 24 h."):
    (english?"Try the settings, export a seed and explore the tracker. Visit planetsechoes.com to build a disc.":"Teste les réglages, exporte une seed et explore le tracker. Pour générer un disque, va sur planetsechoes.com.");
  const warning=english?"Bugs and softlocks are possible. Back up your memory card. If you get stuck on foot, try Triangle → Echoes → Rescue.":"Des bugs et des blocages restent possibles. Fais une copie de ta carte mémoire. Si tu es coincé à pied, essaie Triangle → Echoes → Rescue.";
  const prompt=english?"Include the version, seed hash, platform and steps to reproduce. Keep race settings private. Never post discs, BIOS files, saves or private links.":"Indique la version, le hash, la plateforme et les étapes à reproduire. Garde les réglages de course privés. Ne publie jamais de disque, BIOS, sauvegarde ou lien privé.";
  const report=english?"Report a bug":"Signaler un bug";
  const github=link("https://github.com/lovenityjade/planetsechoes/issues/new?template=bug_report.yml","GitHub ↗");
  const discord=link("https://discord.gg/wew3qaqPbB","Discord ↗");
  for(const a of [github,discord]){a.target="_blank";a.rel="noopener noreferrer";}
  // A quick trip to the tracker can unload this page before "close" fires.
  const key="pe.alpha."+C.version;
  const remember=()=>{try{sessionStorage.setItem(key,"seen");}catch{}};
  panel.addEventListener("cancel",remember);
  const proceed=button(english?"Continue":"Continuer",()=>{
    remember();
    panel.close();
  },"primary");
  proceed.id="alpha-continue";
  proceed.autofocus=true;
  panel.append(heading,el("div","stack",el("div","small teal","PLANET’S ECHOES  ·  v"+C.version),
    el("p","",scope),el("p","caution",warning),el("div","bug-help",el("h3","",report),help(prompt)),
    actions(github,discord,proceed)));
  document.body.append(panel);
  const open=()=>panel.showModal();
  const header=$(".tools")||$(".topnav");
  const reportButton=button(report,open,"link");
  reportButton.id="report-bug";
  header.append(reportButton);
  let seen=false;
  try{seen=sessionStorage.getItem(key)==="seen";}catch{}
  if(!seen&&!location.hash.startsWith("#job="))open();
}
