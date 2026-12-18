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

const trackerSteps=[
  [["Import your seed","Extract your private ZIP. In the web tracker, choose Import and select tracker.json. Add maps.json for the PS1 maps. Check that the hash matches the title screen. The demo is separate from your run."],["Importe ta seed","Extrais ton ZIP privé. Dans le tracker web, clique sur Importer et sélectionne tracker.json. Ajoute maps.json pour les cartes PS1. Vérifie que le hash correspond à l’écran titre. La démo est indépendante de ta partie."]],
  [["Explore manually","Select a numbered square to see its checks. Click a check to simulate collecting it, or toggle an item or recruit to see which routes open. Reset simulation restores the latest reading. These changes never affect your save."],["Explore manuellement","Choisis un carré numéroté pour voir ses checks. Clique sur un check pour simuler sa collecte, ou active un objet ou une recrue pour voir les accès. Annuler la simulation rétablit le dernier relevé. Ta sauvegarde reste intacte."]],
  [["Enable live updates in DuckStation","Open the CUE from the same ZIP. Enable BIOS TTY logging and logging to file at Info level. The settings are TTYLogging = true under [BIOS], then LogToFile = true and LogLevel = Info under [Logging]."],["Active le suivi dans DuckStation","Ouvre le CUE du même ZIP. Active le journal TTY du BIOS et l’écriture du journal sur fichier au niveau Info. Les réglages sont TTYLogging = true sous [BIOS], puis LogToFile = true et LogLevel = Info sous [Logging]."]],
  [["Connect your game","On foot, open Triangle → Echoes, turn on Web tracker and close the menu. In your browser, choose Connect emulator → Follow a local log and select DuckStation’s active .log file."],["Relie ta partie","À pied, ouvre Triangle → Echoes, active Web tracker et ferme le menu. Dans le navigateur, choisis Relier l’émulateur → Suivre un journal local et sélectionne le fichier .log actif de DuckStation."]],
  [["Check the connection","Choose Here and walk into another room. The tracker should follow you. Updates pause in menus, battles and movies. If Last reading persists, check the hash and reopen the current log."],["Vérifie la connexion","Clique sur Ici et change de salle. Le tracker devrait te suivre. Les menus, combats et cinématiques suspendent les relevés. Si Dernier relevé persiste, vérifie le hash et rouvre le journal actif."]],
  [["No live log option?","Use Read a saved log for a one-time snapshot or follow the local bridge guide. Keep logs, memory cards, maps and private links to yourself."],["L’option de suivi manque ?","Choisis Lire un relevé enregistré pour un relevé ponctuel ou consulte le guide de la passerelle locale. Garde tes journaux, cartes mémoire, cartes du jeu et liens privés pour toi."]]
];

export function trackerGuide(){
  const list=el("ol","tracker-steps");
  for(const step of trackerSteps){
    const [title,body]=step[english?0:1];
    list.append(el("li","",el("strong","teal",title),el("p","",body)));
  }
  const bridge=link("https://github.com/lovenityjade/planetsechoes/tree/main/tracker",
    english?"Local bridge guide ↗":"Guide de la passerelle locale ↗");
  bridge.target="_blank";bridge.rel="noopener noreferrer";
  return el("div","tracker-guide",list,bridge);
}

const issues = [
  ["Signalements et risques","Reports and risks",[
    ["Entraînement sur PS3","PS3 battle practice","Lors d’un essai sur PS3, l’image s’est figée au début du combat contre Grunt dans les quartiers du Highwind. La console a aussi cessé de répondre sur le réseau. La cause reste inconnue. Sauvegarde avant de t’entraîner et indique le modèle de console et le mode de lancement dans ton signalement.","In one physical PS3 test, the picture froze as the Grunt fight started in the Highwind crew quarters. The console also stopped responding on the network. The cause is unknown. Save before practice and include your console model and launch method in any report."],
    ["Décor abîmé après le menu","Damaged scenery after closing the menu","Un correctif restaure les textures après le tracker de cartes. Si le décor reste corrompu dans DuckStation, précise la salle, le menu ouvert, le moteur graphique et la version de l’émulateur. Joins une capture recadrée.","A fix restores textures after viewing tracker maps. If scenery stays corrupted in DuckStation, include the room, menu, renderer and emulator version. Attach a cropped screenshot."],
    ["Blocage en exploration","Stuck while exploring","La vérification du disque ne garantit pas que chaque parcours est jouable. À pied, essaie R1 pour changer de passage, puis Carré. Si tu restes coincé, utilise Triangle → Echoes → Rescue. Garde une sauvegarde manuelle séparée quand les règles le permettent.","Disc checks cannot guarantee every route is playable. On foot, press R1 to cycle exits, then Square. If stuck, try Triangle → Echoes → Rescue. Keep a separate manual save when the rules allow it."],
    ["Boss en Débutant","Beginner bosses","Les boss ont été renforcés après des victoires en un coup avec Ice 3. Instant reste actif. Si le problème revient, indique le boss, les niveaux de l’équipe, le sort et les dégâts infligés et reçus.","Bosses were adjusted after reports of one-hit wins with Ice 3. Instant remains enabled. If this happens again, include the boss, party levels, spell and damage dealt and received."]
  ]],
  ["Fonctionnalités partielles","Partial features",[
    ["Donjons et entrées","Dungeons and entrances","Original conserve les chemins d’exploration avec les mécanismes du scénario ouverts. Le mélange des entrées agit entre régions. Les anciens fichiers sans choix de donjon utilisent Compact, qui raccourcit les trajets.","Original keeps exploration paths with story locks open. Entrance shuffle works between regions. Older files without a layout use Compact, which shortens routes."],
    ["Gold Saucer et élevage","Gold Saucer and breeding","Random Date propose une courte scène en télécabine. À la ferme, les couples sont prédéfinis et l’écurie accueille six chocobos.","Random Date offers a short gondola scene. The farm uses preset breeding pairs and has six stalls."],
    ["Final Showdown et Sapphire Weapon","Final Showdown and Sapphire Weapon","Les prières affichent des portraits. Sapphire Weapon utilise un modèle recoloré d’Ultimate Weapon avec son propre combat.","Prayers appear as portrait cards. Sapphire Weapon uses a recolored Ultimate Weapon model with its own encounter."],
    ["Tracker web en direct","Live web tracker","Le suivi automatique utilise le journal de DuckStation. Active Web tracker dans Echoes et configure le journal. Les relevés s’arrêtent pendant les menus, combats et cinématiques. Le tracker intégré fonctionne hors ligne.","Automatic updates use the DuckStation log. Enable Web tracker in Echoes and configure logging. Updates pause during menus, battles and cutscenes. The in-game tracker works offline."],
    ["Sauvegarde automatique","Auto Save","Le jeu écrit après une progression à un point sûr, dans le fichier 15 de la carte 1. Une erreur suspend les écritures. Ironman utilise une suspension à usage unique. No Saving désactive les sauvegardes.","Progress is saved at safe checkpoints in slot 15 on card 1. An error pauses writes. Ironman uses a single-use suspend save. No Saving disables saves."]
  ]],
  ["Fonctionnalités absentes","Unavailable features",[
    ["Doublons jouables et Turks","Playable duplicates and Turks","Recruit copies donne +5 en Force et Vitalité au héros déjà recruté. Impossible de jouer deux exemplaires du même héros. Les quatre Turks débloquent une attaque de soutien collective. Ils ne peuvent pas rejoindre l’équipe active.","Recruit copies grants +5 Strength and Vitality to an existing recruit. You cannot field two copies of one hero. The four Turks unlock a shared support attack and cannot join the active party."],
    ["Formats et langues du jeu","Disc formats and game languages","Le générateur accepte uniquement les trois pistes BIN US d’origine en MODE2/2352. Les fichiers ISO, CHD, les autres régions et la traduction française du jeu ne sont pas pris en charge. Le site est bilingue.","The generator accepts only the three original US MODE2/2352 BIN tracks. ISO files, CHD files, other regions and French in-game text are unsupported. The website is bilingual."]
  ]],
  ["À valider","Still under test",[
    ["Consoles et combinaisons de règles","Consoles and rule combinations","Les deux voies de victoire ont été atteintes sous DuckStation. TheLovenityJade a confirmé que le jeu fonctionne sur ses consoles PS3 et PS Vita. La PS1 et la PS2 restent à tester. L’équilibrage et la fin de partie restent à vérifier pour l’ensemble des combinaisons.","Both victory paths have reached the credits in DuckStation. TheLovenityJade confirmed the game runs on her PS3 and PS Vita. PS1 and PS2 hardware tests are still pending. Balance and completion have yet to be verified across all rule combinations."]
  ]]
];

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
    local||hosted?(english?"If “Build on this PC” is available, use Chrome, Edge or Brave with your three US PlayStation BIN files. Only the server option uploads your discs and provides a private 24-hour link.":"Si « Générer sur ce PC » est disponible, utilise Chrome, Edge ou Brave avec tes trois BIN PlayStation US. Seule l’option serveur transfère tes disques et fournit un lien privé valable 24 h."):
    (english?"Try the settings, export a seed and explore the tracker. Visit planetsechoes.com to build a disc.":"Teste les réglages, exporte une seed et explore le tracker. Pour générer un disque, va sur planetsechoes.com.");
  const warning=english?"Bugs and softlocks are possible. Back up your memory card. If you get stuck on foot, try Triangle → Echoes → Rescue.":"Des bugs et des blocages restent possibles. Fais une copie de ta carte mémoire. Si tu es coincé à pied, essaie Triangle → Echoes → Rescue.";
  const prompt=english?"Include the version, seed hash, platform and steps to reproduce. Keep race settings private. Never post discs, BIOS files, saves or private links.":"Indique la version, le hash, la plateforme et les étapes à reproduire. Garde les réglages de course privés. Ne publie jamais de disque, BIOS, sauvegarde ou lien privé.";
  const report=english?"Report a bug":"Signaler un bug";
  const github=link("https://github.com/lovenityjade/planetsechoes/issues/new?template=bug_report.yml","GitHub ↗");
  const discord=link("https://discord.gg/wew3qaqPbB","Discord ↗");
  for(const a of [github,discord]){a.target="_blank";a.rel="noopener noreferrer";}
  const caption=english?"Known Issues":"Problèmes connus";
  const details=el("dialog","window modal alpha");
  details.id="known-issues";
  details.setAttribute("aria-labelledby","issues-title");
  const titleIssues=el("h2","",caption);
  titleIssues.id="issues-title";
  const close=button(english?"Close":"Fermer",()=>details.close(),"primary");
  const body=el("div","stack",el("div","small teal","ALPHA · v"+C.version+" · 2026-12-18"),
    el("p","caution",english?"Fixes apply to newly generated discs. Keep your original ZIP and back up your memory card before switching builds.":"Les correctifs concernent les disques nouvellement générés. Conserve ton ZIP d’origine et copie ta carte mémoire avant de changer de version."));
  const lang=english?1:0;
  for(const group of issues){
    body.append(el("h3","teal",group[lang]));
    for(const item of group[2])body.append(el("p","",el("strong","",item[lang])," — ",item[lang+2]));
  }
  const list=link("https://github.com/lovenityjade/planetsechoes/blob/main/KNOWN_ISSUES.md"+(english?"#english":"#français"),"GitHub ↗");
  list.target="_blank";list.rel="noopener noreferrer";
  const bug=github.cloneNode(true);
  bug.textContent=report+" ↗";
  body.append(help(prompt),actions(list,bug,button(english?"Close":"Fermer",()=>details.close(),"link")));
  details.append(el("div","title-row",titleIssues,close),body);
  document.body.append(details);
  const showIssues=()=>{details.showModal();details.scrollTop=0;};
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
  const disclosure=$(".development-note");
  if(!english)disclosure.textContent="TheLovenityJade a développé le randomizer Planet’s Echoes avec l’aide de l’IA pour la programmation et les tests.";
  panel.append(heading,el("div","stack",el("div","small teal","PLANET’S ECHOES  ·  v"+C.version),
    disclosure.cloneNode(true),
    el("p","",scope),el("p","caution",warning),button(english?"Known Issues · Partial and unavailable features":"Problèmes connus · Fonctions partielles et absentes",showIssues,"link teal"),el("div","bug-help",el("h3","",report),help(prompt)),
    actions(github,discord,proceed)));
  document.body.append(panel);
  const open=()=>panel.showModal();
  const header=$(".tools")||$(".topnav");
  const reportButton=button(report,open,"link");
  reportButton.id="report-bug";
  const issuesButton=button(caption,showIssues,"link");
  issuesButton.id="show-issues";
  header.append(issuesButton,reportButton);
  let seen=false;
  try{seen=sessionStorage.getItem(key)==="seen";}catch{}
  if(!seen&&!location.hash.startsWith("#job="))open();
}
