import { C } from "./catalog.js";
import { FIRST, matchingPreset, settingsPane } from "./settings.js";
import { assert, canonical, derive, full, issues, makeFlags, parseFlags, parseTournament, simulate,
  tournament, typed } from "./seed.js";
import { clearSkin, discNumber, label, loadSkin } from "./disc.js";
import { $, $$, actions, api, button, close, copy, dialogInit, diskSize, displaySeal, download,
  downloadJSON, el, failure, fileJSON, heading, help, input, link, modal, notify, optionName, run, save, saved } from "./site.js";
import { chooseMusic, musicSource, soundConsent } from "./music.js";

const randomId=()=>crypto.getRandomValues(new Uint32Array(2)).join("").slice(0,10);
const state={seed:randomId(),level:2,length:1,custom:false,o:full(C.presets[2][1])};
const preview=()=>tournament(state.seed,state.o);
let service=false, verified=null, revision=0, timer, snapshot=null;
let skinDisc,media=new Map(),active=null;
const hasLink=/^#job=([\w-]{43})$/.exec(location.hash);
const fragments=new URLSearchParams(location.hash.slice(1));
const pages=settingsPane(state,update);
dialogInit();
$("#version").textContent="v"+C.version+" · Alpha";
$("#seed").value=state.seed;
$("#seed").oninput=e=>{state.seed=e.target.value;update();};
$("#reroll").onclick=()=>{state.seed=randomId();$("#seed").value=state.seed;update();};
$("#music").onclick=chooseMusic;
$("#disc-skin").onclick=()=>{
  if(!skinDisc){$("#skin-file").click();return;}
  modal("Interface PlayStation",help("Les graphismes viennent de ta piste locale. Ils disparaissent quand tu fermes la page."),
    actions(button("Retirer",()=>{skinDisc=null;clearSkin();musicSource(null);$("#skin-text").textContent="Interface PS1";close();}),
       button("Autre disque",()=>{close();$("#skin-file").click();})));
};
async function skin(file) {
  await loadSkin(file);
  skinDisc=file;
  $("#skin-text").textContent="Interface PS1 ✓";
  musicSource(file);
}
$("#skin-file").onchange=run(async e=>{
  const f=e.target.files[0];e.target.value="";
  if(!f)return;
  await skin(f);
  notify("Police, fenêtres et icônes chargées depuis ton disque.");
});

function page(name) {
  if(!["library","guide","generator"].includes(name))return;
  if(name==="library")library();
  if(name==="guide")guide();
  $$(".topnav [data-page]").forEach(b=>{
    const selected=b.dataset.page===name;
    if(selected)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");
    $("#"+b.dataset.page).hidden=!selected;
  });
  window.scrollTo(0,0);
}
$$(".topnav [data-page]").forEach(b=>b.onclick=()=>page(b.dataset.page));
document.addEventListener("keydown",e=>{
  if(e.key==="/"&&!e.ctrlKey&&!e.metaKey&&!$("#modal").open&&!$("#generator").hidden&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) {
    e.preventDefault();pages.search();
  }
});
function validation(type,msg,section) {
  const node=$("#validation");
  node.className="validation "+type;
  const dest=section?button(msg,()=>pages.enter(section),"link"):el("span","",msg);
  node.replaceChildren(dest);
}
function row(label,value) {return [el("dt","",label),el("dd","",String(value))];}
function readout(data) {
  const o=derive(structuredClone(state.o));
  $("#custom").textContent=state.custom?"Sur mesure":C.levels[state.level];
  const digest=data?.hash;
  $("#hash").textContent=digest??"········";
  displaySeal($("#seal"),data?.icons||[]);
  const prop=data?.tracker, isHidden=o.race||o.mystery;
  $("#readout").replaceChildren(
    ...row("Équipe",isHidden?"Mystère":prop?prop.party.join(", "):o.start),
    ...row("Niveau initial",isHidden?"?":"NV "+o.starting_level),
    ...row("Entrées",isHidden?"?":o.entrances),
    ...row("Logique",isHidden?"?":o.logic),
    ...row("Checks actifs",prop?.total??(isHidden?"Masqués":"—")));
}
function update() {
  const round=++revision;
  clearTimeout(timer);verified=null;snapshot=null;
  $("#create").disabled=true;
  $("#create").textContent=active?"Rouvrir ma partie":service?"Préparer le disque":"Exporter le tournoi";
  $("#export").textContent=service?"Exporter":"Flags";
  readout(null);
  let cfg;
  try{cfg=preview();}catch(e){validation("bad",e.message);return;}
  // Weighted rules and a subset of objectives are only known after the draw.
  const notes=state.o.mystery||state.o.random_goals?[]:issues(state.o);
  if(notes.length){
    validation("bad",notes[0][1],notes[0][0]);
    return;
  }
  validation("checking","Vérification des accès…");
  timer=setTimeout(async()=>{
    try{
      const data=service ? await api("preview",{method:"POST",body:{configuration:cfg}}) :
        await simulate(cfg.seed,cfg.settings);
      if(round!==revision)return;
      verified=data;snapshot=canonical(cfg);
      readout(data);
      validation("good",service?"Progression vérifiée":"Accès vérifiés en local");
      $("#create").disabled=false;
    }catch(e){
      if(round!==revision)return;
      validation("bad",e.message);
    }
  },170);
}
function requireReady() {
  const d=preview();
  assert(verified&&canonical(d)===snapshot,"Vérifie les réglages avant de continuer.");
  return d;
}
function restore(doc,level,length) {
  const cfg=parseTournament(doc),o=typed(cfg.settings);
  const profile=C.presets[level]?.[length]?{level,length}:matchingPreset(o);
  Object.assign(state,{seed:cfg.seed,o,...profile});
  $("#seed").value=state.seed;page("generator");pages.enter(FIRST,false);update();
}
function publicTracker(event) {
  if(!verified?.tracker||state.o.race) {
    event.preventDefault();
    if(state.o.race) {
      sessionStorage.removeItem("pe2.sim");
      location.href="tracker.html";
    } else notify("Corrige les réglages ou attends la fin du calcul.",true);
    return;
  }
  save("sim",verified.tracker,sessionStorage);
}
$("#tracker-link").onclick=publicTracker;

function exportSeed(doc,seal="custom") {
  downloadJSON(doc,"Planets-Echoes-"+seal+".json");
}
$("#export").onclick=run(()=>service?exportSeed(requireReady(),verified.hash):flagString());
$("#import").onclick=()=>$("#import-file").click();
$("#import-file").onchange=run(async e=>{
  const file=e.target.files[0];e.target.value="";
  if(!file)return;
  restore(await fileJSON(file));
  notify("Seed importée. Le hash va être recalculé.");
});
const getShelf=()=>saved("library",[]);
$("#save").onclick=run(()=>{
  const doc=requireReady(), id=verified.hash;
  const name=input("text",state.custom?"Partie "+id:C.levels[state.level]+" · "+C.lengths[state.length]+" · "+id,"Nom de ma seed");
  name.maxLength=70;
  const confirm=run(()=>{
    const text=name.value.trim();
    assert(text,"Donne un nom à cette seed.");
    const list=getShelf();
    list.unshift({name:text,created:Date.now(),id,doc,level:state.level,length:state.length,custom:state.custom});
    save("library",list);close();notify("Seed enregistrée dans ce navigateur.");
  });
  name.onkeydown=e=>{if(e.key==="Enter")confirm();};
  modal("Sauvegarder ma seed",help("Les réglages et le numéro resteront sur cet appareil. Exporte un fichier JSON pour conserver une copie de tournoi."),
    name,actions(button("Annuler",close),button("Sauvegarder",confirm,"primary")));
  name.focus();name.select();
});
async function flagString() {
  const area=el("textarea");
  area.rows=5;area.spellcheck=false;area.setAttribute("aria-label","Flags PE2");
  area.value=await makeFlags(state.o);
  const go=button("Appliquer",run(async ()=>{
    const settings=await parseFlags(area.value.trim());
    restore(tournament(state.seed,settings));close();notify("Réglages appliqués. Numéro de seed conservé.");
  }),"primary");
  modal("Flag String",help("La chaîne PE2 reproduit les réglages en gardant ton numéro de seed. Le fichier de tournoi contient les deux."),
    area,actions(button("Copier",copy(area)),go));
}
$("#flag-string").onclick=run(flagString);

function library() {
  const section=$("#library");
  section.replaceChildren(el("div","title-row",el("h1","","Mes seeds"),
    actions(button("Importer un fichier",()=>$("#import-file").click()),button("Importer des flags",run(flagString)))),
    help("Tes parties sont conservées dans ce navigateur. Pour un tournoi, partage uniquement le JSON entre les organisateurs."));
  const list=getShelf();
  if(!list.length)section.append(el("div","empty",heading("Aucune sauvegarde"),help("Crée ta première seed et utilise « Sauvegarder la seed »."),
    button("Nouvelle partie",()=>page("generator"),"primary")));
  list.forEach((s,i)=>{
    const date=new Date(s.created).toLocaleDateString("fr-CA");
    section.append(el("article","library-entry",
      el("div","",el("h3","",s.name),help(date+" · "+s.id+" · "+s.doc.seed+" · v"+s.doc.version)),
      actions(button("Rejouer",run(()=>restore(s.doc,s.level,s.length)),"primary"),
        button("Nouveau numéro",run(()=>restore({...s.doc,seed:randomId()},s.level,s.length))),
        button("Exporter",()=>exportSeed(s.doc,s.id)),
        button("Supprimer",()=>modal("Retirer cette seed ?",help(s.name),actions(
          button("Annuler",close),button("Supprimer",()=>{
            list.splice(i,1);save("library",list);close();library();
          },"danger")))))));
  });
}

function guide() {
  const section=$("#guide");
  section.replaceChildren(el("div","title-row",el("h1","","Guide de vol"),button("Générateur",()=>page("generator"))),
    help("Planet’s Echoes est un mode d’exploration pour les trois disques nord-américains de Final Fantasy VII sur PlayStation."));
  const articles=[
    ["Préparer la partie","Choisis une difficulté puis une durée. La recherche trouve aussi les options en anglais. Une condition de victoire prend effet seulement après ton rapport au PNJ. Pour finir sans Sephiroth, choisis les éclats de la Planète et la victoire directe, puis rejoins Bugenhagen."],
    ["Conserver ou partager une seed","Le JSON reprend le numéro, les règles et la version. Les flags gardent uniquement les options. Le hash et les cinq icônes servent à vérifier la partie sur l’écran titre. Le mode course masque les journaux et les aperçus sensibles. Garde le fichier de tournoi privé jusqu’à la fin de la course."],
    ["Utiliser les disques",service?"Le générateur privé traite trois fichiers BIN MODE2/2352. Le navigateur les classe avant le transfert. Chaque piste est contrôlée sur le serveur, puis les copies sont supprimées après génération. Conserve ton lien pendant 24 h ou supprime ton téléchargement immédiatement.":"Cette page permet de préparer, simuler et exporter une partie. Importe son JSON dans le générateur privé pour produire ton disque. Le site public ne reçoit aucun fichier de jeu."],
    ["Jouer","Extrais le ZIP privé dans un dossier vide et ouvre le fichier CUE dans DuckStation avec ta configuration habituelle. Vérifie le hash. Le disque cible le format 80 minutes. La compatibilité matérielle PS1, PS2, PS3 et Vita reste à vérifier sur chaque appareil."],
    ["À bord du Highwind","Les destinations suivent les entrées de la seed. Consulte l’équipage et parle aux habitants. Les rumeurs ne révèlent jamais l’emplacement exact d’un recrutement secret. Les rencontres ordinaires démarrent désactivées par défaut."],
    ["S’entraîner","Sur le pont, ouvre Carré → Crew quarters, puis Carré → Battle practice. Choisis ton adversaire pour gagner de l’EXP, des AP et des gils selon tes réglages, même avec les rencontres désactivées. Ces combats restent facultatifs et ne comptent pas comme checks. Les conséquences d’une défaite s’appliquent aussi à bord. Cette option disparaît en mode Pacifist."],
    ["Tracker","Utilise R1 dans les zones d’exploration pour consulter le tracker de la partie. Utilise Carré pour les actions de zone. Le tracker web peut aussi importer tracker.json puis maps.json depuis l’archive privée. Ses simulations n’écrivent rien dans le jeu."],
    ["Interface et musique","Clique sur Interface PS1 et sélectionne une piste d’origine pour charger les éléments graphiques locaux. Le bouton de musique ouvre les conditions et les commandes d’écoute. Rien n’est lu avant ton accord."],
    ["État de l’alpha","Des générations complètes et les deux voies de victoire ont été testées sous DuckStation. Les réglages expérimentaux sont en cours d’intégration. Un disque généré et vérifié peut encore contenir un problème de gameplay. Signale-le avec le hash et les réglages, sans joindre de disque ni de BIOS."]
  ];
  for(const [title,body] of articles)section.append(el("article","chapter",heading(title),el("p","",body)));
  section.append(actions(link("https://discord.gg/wew3qaqPbB","Discord ↗"),link("https://github.com/lovenityjade/planetsechoes","Sources et crédits ↗"),button("Conditions",()=>terms())));
}


let accepted=false;
function terms(next=()=>{}) {
  const text=el("div","terms",
    el("p","","Planet’s Echoes est une création indépendante de TheLovenityJade. Ce mode de jeu non officiel n’est ni affilié à Square Enix ni approuvé par cette société. Final Fantasy VII et les éléments d’origine appartiennent à leurs ayants droit."),
    el("p","","Utilise tes propres copies des trois disques US. Conserve tes originaux et tes sauvegardes. Ne publie ni les pistes, ni le jeu modifié, ni les fichiers de carte extraits de ta copie."),
    el("p","","Le site public lit l’habillage sur ton appareil. Seul le service privé reçoit tes pistes, après une action explicite. Il supprime ses copies à la fin du traitement ou après une heure d’inactivité du transfert."),
    el("p","","Ton lien privé expire 24 h après génération. Toute personne qui le détient peut récupérer ou effacer l’archive. Le code de téléchargement ne figure ni dans la seed, ni dans les flags."),
    el("p","","Cette alpha peut contenir des bugs. En acceptant, tu autorises également la lecture du Main Theme depuis ta copie. Tu peux couper la musique à tout moment."));
  modal("Conditions d’utilisation",text,actions(button("Fermer",close),button("J’accepte",()=>{
    accepted=true;close();soundConsent();next();
  },"primary")));
}
$("#terms").onclick=()=>terms();
$("#music").onclick=()=>accepted?chooseMusic():terms(()=>{if(!skinDisc)chooseMusic();});

const stages={queue:"En attente du générateur",identify:"Vérification des trois disques",
  merge:"Assemblage des données",party:"Équipe et matérias",battles:"Préparation des combats",
  shops:"Stocks et prix des boutiques",world:"Création des escales",atlas:"Décodage des cartes PS1",
  routes:"Entrées, objectifs et rencontres",parity:"Calcul des secteurs du CD",verify:"Lecture de contrôle",
  verified:"Disque vérifié",package:"Emballage de la partie",complete:"Partie prête",
  upload:"Transfert de tes disques",failed:"Échec de la génération"};
const joburl=token=>location.origin+location.pathname+"#job="+token;
function privateLink(job) {
  const node=input("text",joburl(job.token),"Lien privé de récupération");node.readOnly=true;
  return el("div","private-link",el("label","teal","Lien privé sans compte"),
    el("div","form-row",node,button("Copier",copy(node))),help("Garde ce lien pour retrouver le téléchargement. Toute personne qui le possède peut aussi l’effacer."));
}
function cancelJob(job) {
  modal("Supprimer maintenant ?",help("Le transfert ou la génération s’arrêtera. Les fichiers privés et le lien de cette partie seront effacés."),
    actions(button("Retour",()=>showJob(job)),button("Tout effacer",run(async ()=>{
      job.stopping=true;job.abort?.();clearTimeout(job.timer);
      try{await api("job",{method:"DELETE"},job.token);}
      catch(e){if(e.status!==404){job.stopping=false;showJob(job);throw e;}}
      clearJob(job);notify("Fichiers supprimés. Le lien privé est fermé.");
    }),"danger")));
}
function clearJob(job) {
  job.stopping=true;clearTimeout(job.timer);
  active=null;media.clear();
  history.replaceState(null,"",location.pathname);close();update();
}
function downloadJob(job) {
  return run(async event=>{
    const b=event.currentTarget;b.disabled=true;
    let handle;
    try {
      const name="Planets-Echoes-"+job.hash+".zip";
      if(typeof window.showSaveFilePicker==="function"&&navigator.userActivation.isActive) {
        try{handle=await window.showSaveFilePicker({suggestedName:name,types:[{description:"Partie PS1",accept:{"application/zip":[".zip"]}}]});}
        catch(e){if(e.name==="AbortError")return;}
      }
      b.textContent="Téléchargement…";
      const response=await api("job/download",{},job.token);
      const size=Number(response.headers.get("content-length"));
      let bytes=0;
      const stream=response.body.pipeThrough(new TransformStream({transform(chunk,controller){
        bytes+=chunk.length;controller.enqueue(chunk);b.textContent="Téléchargement "+Math.floor(bytes*100/size)+" %";
      }}));
      if(handle) await stream.pipeTo(await handle.createWritable());
      else download(await new Response(stream,{headers:{"Content-Type":"application/zip"}}).blob(),name);
      if(bytes!==size)throw Error("Téléchargement incomplet. Réessaie avant l’expiration du lien.");
    } finally {b.textContent="Télécharger le ZIP";b.disabled=false;}
  });
}
function progressPanel() {
  const bar=el("progress");bar.max=100;bar.value=0;bar.setAttribute("aria-label","Progression");
  return el("div","progress",el("div","title-row",el("strong","phase",""),el("b","percent","0 %")),
    el("div","track",el("div","runner",el("i","plume"),el("i","foot"),el("i","foot alt"))),bar);
}
function paintJob(job) {
  if(!$("#modal").open||!$(".progress"))return;
  const percent=Math.max(0,Math.min(100,job.localProgress??(30+.70*job.progress)));
  $(".phase").textContent=job.localStage||stages[job.stage]||"Génération";
  $(".percent").textContent=Math.floor(percent)+" %";
  $(".runner").style.left="calc("+percent+"% - "+(.48*percent)+"px)";
  $("progress").value=percent;
}
async function poll(job) {
  clearTimeout(job.timer);
  if(job.stopping||active!==job)return;
  try{
    const old=job.phase;
    const data=await api("job",{},job.token);
    if(active!==job||job.stopping)return;
    Object.assign(job,data);
    if(old!==job.phase) {
      if($("#modal").open&&$(".progress"))showJob(job);
      else if(job.phase==="ready")notify("Ta seed est prête. Rouvre ta partie pour la télécharger.");
    }
    paintJob(job);
    if(job.phase==="building")job.timer=setTimeout(()=>poll(job),600);
  } catch(e) {
    if(e.status===404) {clearJob(job);failure(e);}
    else job.timer=setTimeout(()=>poll(job),3500);
  }
}
function uploadDisc(job,n) {
  const file=media.get(n);
  if(!file)throw Error("Piste manquante.");
  return new Promise((resolve,reject)=>{
    const req=new XMLHttpRequest();
    req.open("PUT","api/v2/job/disc/"+n);
    req.setRequestHeader("Authorization","Bearer "+job.token);
    req.setRequestHeader("Content-Type","application/octet-stream");
    job.abort=()=>req.abort();
    req.upload.onprogress=e=>{
      job.localProgress=10*(job.received.length+e.loaded/file.size);
      job.localStage="Envoi du disque "+n+" sur 3";
      paintJob(job);
    };
    req.responseType="json";
    req.onload=()=>req.status===200?resolve(req.response):reject(Error(req.response?.error||"Disque refusé."));
    req.onerror=()=>reject(Error("Transfert interrompu. Rouvre le lien privé pour reprendre."));
    req.onabort=()=>reject(Error("Transfert arrêté."));
    req.send(file);
  });
}
async function transfer(job) {
  job.transferring=true;job.localProgress=0;
  showJob(job);
  try {
    for(let n=1;n<=3;n++) {
      if(job.stopping)return;
      if(job.received.includes(n))continue;
      const data=await uploadDisc(job,n);
      Object.assign(job,data);
    }
    job.localProgress=undefined;job.localStage=null;
    if(job.stopping)return;
    Object.assign(job,await api("job/start",{method:"POST"},job.token));
    job.transferring=false;
    if(job.stopping)return;
    paintJob(job);poll(job);
  } catch(e) {
    job.transferring=false;
    if(job.stopping)return;
    try {Object.assign(job,await api("job",{},job.token));}catch{ /* Retry from the passwordless link. */ }
    showJob(job,e.message);
  }
}
function uploadPrompt(job=null,message="") {
  const cfg=job?null:requireReady(), hash=job?.hash||verified.hash;
  const received=job?.received||[],choose=input("file");
  choose.accept=".bin";choose.multiple=true;choose.hidden=true;
  if(skinDisc)discNumber(skinDisc).then(n=>{if(!media.has(n)){media.set(n,skinDisc);paint();}});
  const rows=el("div","discs");
  const create=button("Envoyer et générer",run(async()=>{
    if(!accepted){terms(()=>uploadPrompt(job));return;}
    create.disabled=true;
    try {
      if(!job) {
        const response=await api("job",{method:"POST",body:{configuration:cfg,accepted:true}});
        active={...response,stopping:false};
        history.replaceState(null,"",joburl(active.token));
        $("#create").textContent="Rouvrir ma partie";
      }
      await transfer(active);
    }finally{create.disabled=false;}
  }),"primary");
  function paint() {
    rows.replaceChildren();let ok=true;
    for(let n=1;n<=3;n++){
      const f=media.get(n),done=received.includes(n);
      const status=done?"Vérifié":f?f.name+" · "+diskSize(f.size):"En attente";
      const item=el("div","disc-row",el("i","disc-symbol"),el("strong","","CD "+n),
        el("span",f||done?"teal":"",status));
      if(f&&!done)item.append(button("×",()=>{media.delete(n);paint();},"square"));
      if(!done&&!f)ok=false;
      rows.append(item);
    }
    create.disabled=!ok;
  }
  choose.onchange=run(async()=>{
    const files=Array.from(choose.files);choose.value="";
    for(const f of files){
      const num=await discNumber(f);
      if(received.includes(num))continue;
      media.set(num,f);
      if(!skinDisc)await skin(f);
    }
    paint();
  });
  const block=modal("Disques de la seed "+hash,
    help("Sélectionne les trois pistes BIN de ta copie PS1 US. Les fichiers sont classés automatiquement. Le transfert ne commence qu’avec le bouton de génération."),
    message?el("p","warning",message):null,choose,button("Choisir les pistes BIN",()=>choose.click()),rows,
    actions(button("Fermer",close),create));
  if(job)block.append(privateLink(job),button("Supprimer maintenant",()=>cancelJob(job),"danger"));
  paint();
}
function showJob(job,message) {
  if(job.phase==="waiting"&&!job.transferring) {uploadPrompt(job,message);return;}
  const remove=button("Supprimer maintenant",()=>cancelJob(job),"danger");
  const status=job.phase;
  if(status==="ready"){
    const date=new Date(job.expires*1000).toLocaleString("fr-CA");
    modal("Partie prête · "+job.hash,
      el("p","teal","Les copies serveur des trois disques ont été supprimées."),
      help("Le ZIP contient un seul disque BIN/CUE et les fichiers du tracker. Ouvre le CUE dans DuckStation après extraction."),
      el("p","",job.report.sectors.toLocaleString("fr-CA")+" secteurs · Expire le "+date),
      el("details","",el("summary","","SHA-256 du disque"),el("code","wrap",job.report.sha256)),
      privateLink(job),actions(remove,button("Télécharger le ZIP",downloadJob(job),"primary")));
    return;
  }
  if(status==="failed"){
    modal("Génération interrompue",help("Le serveur a supprimé les fichiers de la tentative. Ferme ce lien pour recommencer avec ta configuration."),
      actions(button("Fermer le lien",()=>cancelJob(job))));
    return;
  }
  modal("Génération · "+job.hash,progressPanel(),help(job.transferring?"Garde cette page ouverte pendant le transfert des trois fichiers.":"Tu peux maintenant fermer cette page et revenir avec ton lien privé."),privateLink(job),actions(remove));
  paintJob(job);
}
$("#create").onclick=run(()=>{
  if(active)return showJob(active);
  const cfg=requireReady();
  if(!service){exportSeed(cfg,verified.hash);notify("Fichier prêt à importer dans le générateur privé.");return;}
  if(!accepted)terms(()=>uploadPrompt());else uploadPrompt();
});
async function start() {
  if(fragments.has("flags")&&!hasLink){
    try{restore(tournament(fragments.get("seed")||state.seed,await parseFlags(fragments.get("flags"))));}
    catch(e){failure(e);}
  }
  if(!saved("draft",null,sessionStorage)&&!fragments.has("flags"))update();
  else if(!fragments.has("flags")) {
    const draft=saved("draft",null,sessionStorage);
    try{restore(draft.cfg,draft.level,draft.length);}catch{update();}
  }
  if(location.hostname==="localhost"||location.hostname==="127.0.0.1") {
    try{service=(await api("status")).version===C.version;}catch{service=false;}
  }
  if(service) {
    $("#flag-string").hidden=false;
    if(hasLink){
      try{
        const token=hasLink[1];
        active={...await api("job",{},token),token};
        showJob(active);
        if(active.phase==="building")poll(active);
      }catch(e){history.replaceState(null,"",location.pathname);failure(e);}
    }
  }else{
    $("#flag-string").hidden=true;
    if(hasLink)notify("Ouvre ce lien dans le service privé qui a produit la partie.",true);
  }
  update();
}
window.addEventListener("pagehide",()=>{
  try{
    const cfg=preview();
    save("draft",{cfg,level:state.level,length:state.length,custom:state.custom},sessionStorage);
    if(verified?.tracker&&!state.o.race)save("sim",verified.tracker,sessionStorage);
    else sessionStorage.removeItem("pe2.sim");
  }catch{}
});
start().catch(failure);

