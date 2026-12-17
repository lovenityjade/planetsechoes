import { C } from "./catalog.js";
import { label } from "./disc.js";
import { canonical } from "./seed.js";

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
  field.onchange=()=>{
    if(!field.checkValidity()){field.reportValidity();field.value=value;return;}
    value=Number(field.value);change(value);
  };
  return field;
}
export function heading(text) {return el("h2","",label(text));}
export const help = s=>el("p","hint",s);
export const actions = (...list)=>el("div","buttons",...list);
export const optionName = k=>C.areas[k]?.name??k;
export const placeName = c=>optionName(c.area)+" · "+c.label;
export const kinds={ground:"Au sol",chest:"Coffre",npc:"Mission",recruit:"Rencontre",boss:"Boss",
                    game:"Mini-jeu",shop:"Boutique",arena:"Arène",puzzle:"Énigme"};
export function crystal(color="green") {
  const icon=el("i","gem "+color);
  icon.setAttribute("aria-hidden","true");
  return icon;
}
export function displaySeal(container,icons) {
  container.replaceChildren(...icons.map(n=>{
    const orb=el("i","coin coin-"+n);
    orb.dataset.icon=String(n);
    orb.title="Icône "+(n+1);
    orb.style.setProperty("--image","var(--seal"+n+")");
    return orb;
  }));
  container.setAttribute("aria-label","Icônes "+icons.map(n=>n+1).join(", "));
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
  body.replaceChildren(...content);
  box.scrollTop=0;
  if(!box.open) box.showModal();
  return body;
}
export function close() {$("#modal").close();}
export function dialogInit() {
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
  if(!file||file.size>limit) throw Error("Le fichier est trop volumineux.");
  try {return JSON.parse(await file.text());}
  catch {throw Error("Fichier JSON illisible.");}
}
export function copy(node) {
  return run(async ()=>{
    node.focus();node.select();
    await navigator.clipboard.writeText(node.value);
    notify("Copié dans le presse-papiers.");
  });
}
export function ascii(s) {
  return String(s).normalize("NFD").replace(/\p{Diacritic}/gu,"").toLowerCase();
}
export function link(href,text) {
  const a=el("a","",text);a.href=href;return a;
}
export async function api(path,options={},token) {
  const headers = {...options.headers};
  if(token) headers.Authorization="Bearer "+token;
  if(options.body!==undefined&&!(options.body instanceof Blob)){
    headers["Content-Type"]="application/json";
    options={...options,body:JSON.stringify(options.body)};
  }
  const res=await fetch("api/v2/"+path,{...options,headers,credentials:"omit",cache:"no-store",referrerPolicy:"no-referrer"});
  if(!res.ok) {
    const err=await res.json().catch(()=>({}));
    const e=Error(err.error||"Service privé indisponible."); e.status=res.status;throw e;
  }
  return path==="job/download"?res:res.json();
}
export const diskSize=n=>(n/1048576).toLocaleString("fr-CA",{maximumFractionDigits:1})+" Mio";
export function saved(key,fallback=null,storage=localStorage) {
  try{return JSON.parse(storage.getItem("pe2."+key))??fallback;}catch{return fallback;}
}
export function save(key,value,storage=localStorage) {
  storage.setItem("pe2."+key,JSON.stringify(value));
}

