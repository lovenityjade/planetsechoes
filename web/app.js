import { msg } from "./locale.js";
import { localDisc, pcText } from "./pc.js";
import { paintJob as paintProgress, progressPanel, uploadDisc } from "./transfer.js";
import { C } from "./catalog.js";
import { FIRST, matchingPreset, settingsPane } from "./settings.js";
import { assert, canonical, derive, full, issues, makeFlags, parseFlags, parseTournament, simulate,
  tournament, typed } from "./seed.js";
import { clearSkin, discNumber, label, loadSkin } from "./disc.js";
import { $, $$, actions, api, button, close, copy, dialogInit, diskSize, displaySeal, download,
  downloadJSON, el, failure, fileJSON, heading, help, hosted, input, link, modal, notify, optionName, run, save, saved, trackerGuide } from "./site.js";
import { chooseMusic, musicSource, soundConsent } from "./music.js";

const randomId=()=>crypto.getRandomValues(new Uint32Array(2)).join("").slice(0,10);
const state={seed:randomId(),level:2,length:1,custom:false,o:full(C.presets[2][1])};
const preview=()=>tournament(state.seed,state.o);
let service=null, verified=null, revision=0, timer, snapshot=null;
const generator=()=>hosted||!!service;
let skinDisc,media=new Map(),active=null;
const hasLink=/^#job=([\w-]{43})$/.exec(location.hash);
const fragments=new URLSearchParams(location.hash.slice(1));
const pages=settingsPane(state,update);
dialogInit();
$("#version").textContent="v"+C.version+" · Alpha";
$("#seed").value=state.seed;
$("#seed").oninput=e=>{state.seed=e.target.value;update();};
$("#reroll").onclick=()=>{state.seed=randomId();$("#seed").value=state.seed;update();};
$("#seed-overview").onclick=()=>{
  const bad=$("#validation.bad");
  (bad||$("#summary")).scrollIntoView({block:bad?"center":"start"});
  (bad?.querySelector("button")||$("#summary")).focus({preventScroll:true});
};
$("#music").onclick=chooseMusic;
$("#disc-skin").onclick=()=>{
  if(!skinDisc){$("#skin-file").click();return;}
  modal(msg("Interface PlayStation"),help(msg("Les graphismes viennent de ta piste locale. Ils disparaissent quand tu fermes la page.")),
    actions(button(msg("Retirer"),()=>{skinDisc=null;clearSkin();musicSource(null);$("#skin-text").textContent=msg("Interface PS1");close();}),
       button(msg("Autre disque"),()=>{close();$("#skin-file").click();})));
};
async function skin(file) {
  await loadSkin(file);
  skinDisc=file;
  $("#skin-text").textContent=msg("Interface PS1 ✓");
  musicSource(file);
}
$("#skin-file").onchange=run(async e=>{
  const f=e.target.files[0];e.target.value="";
  if(!f)return;
  await skin(f);
  notify(msg("Police, fenêtres et icônes chargées depuis ton disque."));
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
function validation(type,message,section) {
  const node=$("#validation");
  node.className="validation "+type;
  if(type==="bad"&&!active)$("#summary-hash").textContent=msg("À corriger");
  const dest=section?button(message,()=>pages.enter(section),"link"):el("span","",message);
  node.replaceChildren(dest);
}
function row(label,value) {return [el("dt","",label),el("dd","",String(value))];}
function readout(data) {
  const o=derive(structuredClone(state.o));
  $("#custom").textContent=state.custom?msg("Sur mesure"):C.levels[state.level];
  const digest=data?.hash;
  $("#hash").textContent=digest??"········";
  $("#summary-hash").textContent=active?.hash??digest??"········";
  displaySeal($("#seal"),data?.icons||[]);
  const prop=data?.tracker, isHidden=o.race||o.mystery;
  const offset=o.scale_bias?" "+(o.scale_bias>0?"+":"")+o.scale_bias:"";
  $("#readout").replaceChildren(
    ...row(msg("Équipe"),isHidden?msg("Mystère"):prop?prop.party.join(", "):o.start),
    ...row(msg("Niveau initial"),isHidden?"?":msg("NV ")+o.starting_level),
    ...row("Boss",isHidden?"?":o.scaling+offset+" · "+o.boss_hp+" % "+msg("PV")),
    ...row(msg("Matérias"),isHidden?"?":o.materia_level),
    ...row(msg("Donjons"),isHidden?"?":o.dungeon_layout),
    ...row(msg("Entrées"),isHidden?"?":o.entrances),
    ...row(msg("Logique"),isHidden?"?":o.logic),
    ...row(msg("Checks actifs"),prop?.total??(isHidden?msg("Masqués"):"—")));
}
function update() {
  const round=++revision;
  clearTimeout(timer);verified=null;snapshot=null;
  $("#create").disabled=!active;
  $("#pc-build").disabled=true;
  $("#pc-build").hidden=$("#pc-note").hidden=!service?.local_build||!!active;
  $("#pc-build").textContent=pcText.title;
  $("#pc-note").textContent=pcText.hint;
  $("#create").textContent=active?msg("Rouvrir ma partie"):service?msg("Générer le disque"):
    hosted?msg("Reconnecter le générateur"):msg("Exporter le tournoi");
  $("#build-note").hidden=!generator()||!!active;
  $("#build-note").textContent=service?msg("3 BIN US → 1 CD PS1 · Lien privé 24 h"):
    msg("Serveur indisponible. Tes réglages restent ici.");
  $("#export").textContent=generator()?msg("Exporter"):"Flags";
  $("#flag-string").hidden=!generator();
  readout(null);
  let cfg;
  try{cfg=preview();}catch(e){validation("bad",e.message);return;}
  // Weighted rules and a subset of objectives are only known after the draw.
  const notes=state.o.mystery||state.o.random_goals?[]:issues(state.o);
  if(notes.length){
    validation("bad",notes[0][1],notes[0][0]);
    return;
  }
  validation("checking",msg("Vérification des accès…"));
  timer=setTimeout(async()=>{
    try{
      const data=service ? await api("preview",{method:"POST",body:{configuration:cfg}}) :
        await simulate(cfg.seed,cfg.settings);
      if(round!==revision)return;
      verified=data;snapshot=canonical(cfg);
      readout(data);
      validation("good",service?msg("Progression vérifiée"):msg("Accès vérifiés en local"));
      $("#create").disabled=false;
      $("#pc-build").disabled=!service||!!active;
    }catch(e){
      if(round!==revision)return;
      if(hosted&&service&&!active&&(!e.status||e.status>=500)){
        service=null;update();return;
      }
      validation("bad",e.message);
    }
  },170);
}
function requireReady() {
  const d=preview();
  assert(verified&&canonical(d)===snapshot,msg("Vérifie les réglages avant de continuer."));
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
    } else notify(msg("Corrige les réglages ou attends la fin du calcul."),true);
    return;
  }
  save("sim",verified.tracker,sessionStorage);
}
$("#tracker-link").onclick=publicTracker;

function exportSeed(doc,seal="custom") {
  downloadJSON(doc,"Planets-Echoes-"+seal+".json");
}
$("#export").onclick=run(()=>generator()?exportSeed(requireReady(),verified.hash):flagString());
$("#import").onclick=()=>$("#import-file").click();
$("#import-file").onchange=run(async e=>{
  const file=e.target.files[0];e.target.value="";
  if(!file)return;
  restore(await fileJSON(file));
  notify(msg("Seed importée. Le hash va être recalculé."));
});
const getShelf=()=>saved("library",[]);
$("#save").onclick=run(()=>{
  const doc=requireReady(), id=verified.hash;
  const name=input("text",state.custom?msg("Partie ")+id:C.levels[state.level]+" · "+C.lengths[state.length]+" · "+id,msg("Nom de ma seed"));
  name.maxLength=70;
  const confirm=run(()=>{
    const text=name.value.trim();
    assert(text,msg("Donne un nom à cette seed."));
    const list=getShelf();
    list.unshift({name:text,created:Date.now(),id,doc,level:state.level,length:state.length,custom:state.custom});
    save("library",list);close();notify(msg("Seed enregistrée dans ce navigateur."));
  });
  name.onkeydown=e=>{if(e.key==="Enter")confirm();};
  modal(msg("Sauvegarder ma seed"),help(msg("Cette sauvegarde reste dans ton navigateur. Exporte un fichier JSON pour conserver une copie de tournoi.")),
    name,actions(button(msg("Annuler"),close),button(msg("Sauvegarder"),confirm,"primary")));
  name.focus();name.select();
});
async function flagString() {
  const area=el("textarea");
  area.maxLength=65535;area.rows=5;area.spellcheck=false;area.setAttribute("aria-label",msg("Flags PE2"));
  area.value=await makeFlags(state.o);
  const go=button(msg("Appliquer"),run(async ()=>{
    const settings=await parseFlags(area.value.trim());
    restore(tournament(state.seed,settings));close();notify(msg("Réglages appliqués. Numéro de seed conservé."));
  }),"primary");
  modal("Flag String",help(msg("La chaîne PE2 reproduit les réglages en gardant ton numéro de seed. Le fichier de tournoi contient les deux.")),
    area,actions(button(msg("Copier"),copy(area)),go));
}
$("#flag-string").onclick=run(flagString);

function library() {
  const section=$("#library");
  section.replaceChildren(el("div","title-row",el("h1","",msg("Mes seeds")),
    actions(button(msg("Importer un fichier"),()=>$("#import-file").click()),button(msg("Importer des flags"),run(flagString)))),
    help(msg("Tes parties sont conservées dans ce navigateur. Pour un tournoi, partage uniquement le JSON entre les organisateurs.")));
  const list=getShelf();
  if(!list.length)section.append(el("div","empty",heading(msg("Aucune sauvegarde")),help(msg("Crée ta première seed et utilise « Sauvegarder la seed ».")),
    button(msg("Nouvelle partie"),()=>page("generator"),"primary")));
  list.forEach((s,i)=>{
    const date=new Date(s.created).toLocaleDateString(msg("fr-CA"));
    section.append(el("article","library-entry",
      el("div","",el("h3","",s.name),help(date+" · "+s.id+" · "+s.doc.seed+" · v"+s.doc.version)),
      actions(button(msg("Rejouer"),run(()=>restore(s.doc,s.level,s.length)),"primary"),
        button(msg("Nouveau numéro"),run(()=>restore({...s.doc,seed:randomId()},s.level,s.length))),
        button(msg("Exporter"),()=>exportSeed(s.doc,s.id)),
        button(msg("Supprimer"),()=>modal(msg("Retirer cette seed ?"),help(s.name),actions(
          button(msg("Annuler"),close),button(msg("Supprimer"),()=>{
            list.splice(i,1);save("library",list);close();library();
          },"danger")))))));
  });
}

function guide() {
  const section=$("#guide");
  section.replaceChildren(el("div","title-row",el("h1","",msg("Guide de vol")),button(msg("Générateur"),()=>page("generator"))),
    help(msg("Planet’s Echoes est un mode d’exploration pour les trois disques nord-américains de Final Fantasy VII sur PlayStation.")));
  const tutorial=el("article","chapter",heading(msg("Guide du tracker web")),trackerGuide(),
    actions(link("tracker.html",msg("Tracker")+" ↗")));
  section.append(actions(button(msg("Guide du tracker web"),()=>tutorial.scrollIntoView())));
  const articles=[
    [msg("Préparer la partie"),msg("Choisis une difficulté puis une durée. La recherche trouve aussi les options en anglais. Une condition de victoire prend effet seulement après ton rapport au PNJ. Pour finir sans Sephiroth, choisis les éclats de la Planète et la victoire directe, puis rejoins Bugenhagen.")],
    [msg("Conserver ou partager une seed"),msg("Le JSON reprend le numéro, les règles et la version. Les flags gardent uniquement les options. Le hash et les cinq icônes servent à vérifier la partie sur l’écran titre. Le mode course masque les journaux et les aperçus sensibles. Garde le fichier de tournoi privé jusqu’à la fin de la course.")],
    [msg("Utiliser les disques"),service?msg("Choisis « Générer le disque » et sélectionne tes trois fichiers BIN US au format MODE2/2352, dans n’importe quel ordre. Le serveur vérifie les pistes et génère un seul CD. Si le transfert est interrompu, rouvre ton lien privé et resélectionne les pistes manquantes dans l’heure. Ton ZIP est disponible 24 h. Tu peux aussi l’effacer immédiatement."):msg("Tu peux préparer, simuler et exporter une partie hors ligne. Pour créer un disque, importe ton JSON sur planetsechoes.com lorsque le générateur est disponible.")],
    [msg("Jouer"),msg("Extrais le ZIP privé et vérifie le hash à l’écran titre. TheLovenityJade a confirmé que le jeu fonctionne sur ses consoles PS3 et PS Vita. La PS1 et la PS2 restent à tester. Si tu utilises DuckStation, ouvre le fichier CUE.")],
    [msg("Choisir le parcours"),msg("Dans Exploration → Donjons, Original conserve les embranchements, les échelles et les détours. Les mécanismes du scénario sont déjà ouverts. Compact raccourcit les trajets entre les checks. Les deux formats gardent les clés de la seed. Avec Entrance Shuffle en mode Decoupled, la flèche Passage peut mener à une autre région. Si une clé manque, tu peux repartir par World map.")],
    [msg("Piloter le Highwind"),msg("Sur le pont, parle au pilote avec Rond et choisis Take the helm. En vol, tourne avec la croix directionnelle et avance avec Rond. Quand un nom apparaît, appuie sur Carré pour entrer. Croix permet d’atterrir sur l’herbe. Triangle te ramène sur le pont.")],
    [msg("Pourquoi « Requires Highwind » ?"),msg("Tu peux voler dès que le pilote te confie les commandes. Si tu vois « Requires Highwind », ce passage exige l’objet clé Highwind. Vérifie le tracker d’objets. Avec Progressive Vehicles, c’est le quatrième véhicule à trouver, après le Buggy, le Tiny Bronco et le sous-marin.")],
    [msg("Se repérer à bord"),msg("En mode Original, passe par Crew quarters pour rejoindre le pont extérieur, la salle des opérations ou l’écurie. L’officier des opérations rappelle ta mission et les PNJ à qui faire ton rapport. Dans Triangle → Echoes → Map, Carré affiche ta salle. Avec Map Tracker, utilise les flèches pour voir les autres salles sans déplacer le groupe.")],
    [msg("Explorer à pied"),msg("Approche une flèche. Si plusieurs chemins sont à portée, R1 fait défiler les choix. Carré prend le passage indiqué, y compris pour grimper ou sauter. Utilise Rond devant un coffre, un objet ou un habitant. L’équipage explique les objectifs. Écoute les rumeurs pour retrouver les recrues secrètes.")],
    [msg("En cas de blocage"),msg("À pied, ouvre Triangle → Echoes → Rescue et confirme avec Rond pour retourner au Highwind. Croix annule. Tu conserves tes objets et tes checks. Le retour ne donne aucun soin ni récompense. Si le menu ne s’ouvre plus, charge ta dernière sauvegarde après avoir vérifié que la carte n’est plus en cours d’écriture.")],
    [msg("Sauvegarde automatique"),msg("Auto Save est activée par défaut. Après une progression, le jeu écrit au prochain arrêt sûr sur la carte 1, fichier 15. Tu peux la couper ou la réactiver dans Triangle → Echoes → Auto Save. Un point d’exclamation indique une erreur. Vérifie la carte et réessaie depuis la même ligne. Ironman et No Saving désactivent cette option.")],
    [msg("Rencontres et entraînement"),msg("Les rencontres ordinaires sont désactivées au départ par défaut. Utilise Triangle → Echoes → Encounters pour changer ce réglage si la fréquence le permet. Sur le pont, prends la sortie Crew quarters et parle à l’instructeur pour lancer Battle practice. Ces combats ne donnent aucun check. Les règles de défaite s’appliquent aussi à bord.")],
    ["Tracker",msg("À pied, ouvre Triangle → Echoes. La grande carte du monde accessible avec Select affiche les carrés des checks. Dans le tracker, utilise L1 et R1 pour changer d’onglet et L2 et R2 pour zoomer. Dans une région, Select passe à la prochaine salle où il reste un check. Sur le Web, importe tracker.json et maps.json depuis ton archive privée. Les simulations laissent ta partie intacte.")],
    [msg("Contrôle qualité"),msg("Le générateur privé vérifie que les objets nécessaires sont accessibles avant chaque étape et que les objectifs ont un PNJ. Il contrôle les sorties dans les deux sens sur le terrain du disque. Le retour de secours ne compte jamais comme chemin de progression. Ces contrôles ne prédisent pas la difficulté des combats.")],
    [msg("Interface et musique"),msg("Clique sur Interface PS1 et sélectionne une piste d’origine pour charger les éléments graphiques locaux. Le bouton de musique ouvre les conditions et les commandes d’écoute. Rien n’est lu avant ton accord.")],
    [msg("État de l’alpha"),msg("Des générations complètes et les deux voies de victoire ont été testées sous DuckStation. Les réglages expérimentaux sont en cours d’intégration. Un disque généré et vérifié peut encore contenir un problème de gameplay. Signale-le avec le hash et les réglages, sans joindre de disque ni de BIOS.")]
  ];
  for(const [title,body] of articles)section.append(el("article","chapter",heading(title),el("p","",body)));
  section.append(tutorial);
  section.append(actions(link("https://discord.gg/wew3qaqPbB","Discord ↗"),link("https://github.com/lovenityjade/planetsechoes",msg("Sources et crédits ↗")),button(msg("Conditions"),()=>terms())));
}


let accepted=false,acceptedPC=false;
function terms(next=()=>{},pc=false) {
  const text=el("div","terms",
    pc?el("p","teal",pcText.privacy):null,
    el("p","",msg("Planet’s Echoes est une création indépendante de TheLovenityJade. Ce mode de jeu non officiel n’est ni affilié à Square Enix ni approuvé par cette société. Final Fantasy VII et les éléments d’origine appartiennent à leurs ayants droit.")),
    el("p","",msg("Utilise tes propres copies des trois disques US. Conserve tes originaux et tes sauvegardes. Ne publie ni les pistes, ni le jeu modifié, ni les fichiers de carte extraits de ta copie.")),
    pc?null:el("p","",hosted?msg("L’interface et la musique sont lues sur ton appareil. « Envoyer et générer » transfère tes trois pistes au serveur via Cloudflare. Les copies serveur sont supprimées avant la livraison, en cas d’échec, sur demande ou après une heure de transfert inactif."):
      msg("L’interface et la musique sont lues sur ton appareil. « Envoyer et générer » envoie tes pistes au générateur local. Ses copies sont supprimées avant la livraison, en cas d’échec, sur demande ou après une heure de transfert inactif.")),
    pc?null:el("p","",msg("Ton lien privé expire 24 h après génération. Toute personne qui le détient peut récupérer ou effacer l’archive. Le code de téléchargement ne figure ni dans la seed, ni dans les flags.")),
    el("p","",msg("Cette alpha peut contenir des bugs. En acceptant, tu autorises également la lecture du Main Theme depuis ta copie. Tu peux couper la musique à tout moment.")));
  modal(msg("Conditions d’utilisation"),text,actions(button(msg("Fermer"),close),button(msg("J’accepte"),()=>{
    if(pc)acceptedPC=true;else accepted=true;
    close();soundConsent();next();
  },"primary")));
}
$("#terms").onclick=()=>terms();
$("#music").onclick=()=>accepted?chooseMusic():terms(()=>{if(!skinDisc)chooseMusic();});

const joburl=token=>location.origin+location.pathname+"#job="+token;
function privateLink(job) {
  const node=input("password",joburl(job.token),msg("Lien privé de récupération"));
  node.readOnly=true;node.autocomplete="off";
  const reveal=button(msg("Afficher"),()=>{
    const hidden=node.type==="password";
    node.type=hidden?"text":"password";
    reveal.textContent=hidden?msg("Masquer"):msg("Afficher");
    reveal.setAttribute("aria-expanded",String(hidden));
    if(hidden){node.focus();node.select();}
  },"link");
  reveal.setAttribute("aria-expanded","false");
  return el("div","private-link",el("div","title-row",el("span","teal",msg("Lien privé sans compte")),reveal),
    el("div","form-row",node,button(msg("Copier"),copy(node))),help(msg("Garde ce lien pour retrouver le téléchargement. Toute personne qui le possède peut aussi l’effacer.")));
}
function cancelJob(job) {
  modal(msg("Supprimer maintenant ?"),help(msg("Le transfert ou la génération s’arrêtera. Les fichiers privés et le lien de cette partie seront effacés.")),
    actions(button(msg("Retour"),()=>showJob(job)),button(msg("Tout effacer"),run(async ()=>{
      job.stopping=true;job.abort?.();clearTimeout(job.timer);
      try{await api("job",{method:"DELETE"},job.token);}
      catch(e){if(e.status!==404){job.stopping=false;showJob(job);throw e;}}
      clearJob(job);notify(msg("Fichiers supprimés. Le lien privé est fermé."));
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
        try{handle=await window.showSaveFilePicker({suggestedName:name,types:[{description:msg("Partie PS1"),accept:{"application/zip":[".zip"]}}]});}
        catch(e){if(e.name==="AbortError")return;}
      }
      b.textContent=msg("Téléchargement…");
      const response=await api("job/download",{},job.token);
      const size=Number(response.headers.get("content-length"));
      let bytes=0;
      const stream=response.body.pipeThrough(new TransformStream({
        transform(chunk,controller){
          bytes+=chunk.length;controller.enqueue(chunk);
          b.textContent=msg("Téléchargement ")+(size?Math.floor(bytes*100/size)+" %":diskSize(bytes));
        },
        flush(){
          // Abort the writable stream before an incomplete file replaces the
          // player's destination, including on a truncated response body.
          if(!bytes||(size&&bytes!==size))throw Error(msg("Téléchargement incomplet. Réessaie avant l’expiration du lien."));
        }
      }));
      if(handle) await stream.pipeTo(await handle.createWritable());
      else download(await new Response(stream,{headers:{"Content-Type":"application/zip"}}).blob(),name);
    } finally {b.textContent=msg("Télécharger le ZIP");b.disabled=false;}
  });
}
const paintJob=job=>paintProgress(job,service);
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
      else if(job.phase==="ready")notify(msg("Ta seed est prête. Rouvre ta partie pour la télécharger."));
    }
    paintJob(job);
    if(job.phase==="building")job.timer=setTimeout(()=>poll(job),600);
  } catch(e) {
    if(e.status===404) {clearJob(job);failure(e);}
    else if(active===job&&!job.stopping){
      job.localStage=msg("Reconnexion…");paintJob(job);
      job.timer=setTimeout(()=>{job.localStage=null;poll(job);},3500);
    }
  }
}
async function transfer(job){
  job.paused=false;job.transferring=true;job.localStage=null;job.baseline=null;
  showJob(job);
  try{
    for(let n=1;n<=3&&job.phase==="waiting";n++){
      if(!job.received.includes(n))await uploadDisc(job,service,media.get(n),n);
      if(job.stopping)return;
      if(job.paused)throw Error(msg("Transfert en pause."));
    }
    job.localStage=null;job.transferring=false;
    if(job.phase==="waiting"){
      const pause=$(".pause-transfer");
      if(pause)pause.disabled=true;
      Object.assign(job,await api("job/start",{method:"POST"},job.token));
    }
    if(job.stopping)return;
    if($("#modal").open&&$(".progress"))showJob(job);
    if(job.phase==="building")poll(job);
  }catch(e){
    job.transferring=false;job.localStage=null;
    if(job.stopping)return;
    try{Object.assign(job,await api("job",{},job.token));}
    catch(err){
      if(err.status===404){clearJob(job);failure(err);return;}
    }
    if(job.stopping)return;
    showJob(job,job.paused?msg("Transfert en pause."):e.message);
    if(job.phase==="building")poll(job);
  }
}
function musicToggle(){
  const node=button($("#music").textContent,chooseMusic,"link music-toggle");
  node.hidden=!skinDisc;
  return node;
}
function uploadPrompt(job=null,message="") {
  const cfg=job?null:requireReady(), hash=job?.hash||verified.hash;
  const received=job?.received||[],choose=input("file");
  choose.accept=".bin";choose.multiple=true;choose.hidden=true;
  if(skinDisc)discNumber(skinDisc).then(n=>{if(!media.has(n)){media.set(n,skinDisc);paint();}}).catch(failure);
  const rows=el("div","discs");
  const volume=el("span","teal");
  const music=musicToggle();
  const create=button(job?msg("Reprendre et générer"):msg("Envoyer et générer"),run(async()=>{
    if(!accepted){terms(()=>uploadPrompt(job));return;}
    create.disabled=true;
    try {
      if(!job) {
        const response=await api("job",{method:"POST",body:{configuration:cfg,accepted:true}});
        if(response.hash!==hash){
          await api("job",{method:"DELETE"},response.token);
          throw Error(msg("Le hash a changé. Recharge la page avant tout transfert."));
        }
        active={...response,stopping:false};
        history.replaceState(null,"",joburl(active.token));
        $("#create").textContent=msg("Rouvrir ma partie");
        $("#build-note").hidden=true;
      }
      await transfer(active);
    }finally{create.disabled=false;}
  }),"primary");
  function paint() {
    rows.replaceChildren();let count=0;
    for(let n=1;n<=3;n++){
      const f=media.get(n),done=received.includes(n);
      const offset=job?.offsets[n]||0;
      const status=done?msg("Vérifié"):(f?f.name+" · "+diskSize(f.size):msg("En attente"))+
        (offset?" · "+msg("Reprise à ")+diskSize(offset):"");
      const item=el("div","disc-row",el("i","disc-symbol"),el("strong","","CD "+n),
        el("span",f||done?"teal":"",status));
      if(f&&!done)item.append(button("×",()=>{media.delete(n);paint();},"square"));
      if(done||f)count++;
      rows.append(item);
    }
    create.disabled=count!==3;
    volume.textContent=count+" / 3";
    music.hidden=!skinDisc;
  }
  choose.onchange=run(async()=>{
    const files=Array.from(choose.files);choose.value="";
    try{
      for(const f of files){
        const num=await discNumber(f);
        if(received.includes(num))continue;
        media.set(num,f);
        if(!skinDisc)await skin(f);
      }
    }finally{paint();}
  });
  const block=modal(msg("Disques de la seed ")+hash,
    help(msg("Sélectionne les trois pistes BIN de ta copie PS1 US. Les fichiers sont classés automatiquement. Le transfert ne commence qu’avec le bouton de génération.")),
    message?el("p","warning",message):null,choose,
    el("div","title-row",button(msg("Choisir les pistes BIN"),()=>choose.click()),volume),rows,
    job?help(msg("Resélectionne les pistes manquantes. La reprise est possible pendant une heure après le dernier bloc reçu.")):
      help(msg("Le serveur effacera ses trois copies avant de rendre le ZIP disponible pendant 24 h.")),
    actions(music,button(msg("Fermer"),close),create));
  if(job)block.append(privateLink(job),button(msg("Supprimer maintenant"),()=>cancelJob(job),"danger"));
  paint();
}
function showJob(job,message) {
  if(job.phase==="waiting"&&!job.transferring) {uploadPrompt(job,message);return;}
  const remove=button(msg("Supprimer maintenant"),()=>cancelJob(job),"danger");
  const status=job.phase;
  if(status==="ready"){
    const date=new Date(job.expires*1000).toLocaleString(msg("fr-CA"));
    modal(msg("Partie prête · ")+job.hash,
      el("p","teal",msg("Les copies serveur des trois disques ont été supprimées.")),
      help(msg("Le ZIP contient un seul disque BIN/CUE et les fichiers du tracker. Ouvre le CUE dans DuckStation après extraction.")),
      el("p","",job.report.sectors.toLocaleString(msg("fr-CA"))+msg(" secteurs · Expire le ")+date),
      el("details","",el("summary","",msg("SHA-256 du disque")),el("code","wrap",job.report.sha256)),
      privateLink(job),actions(musicToggle(),remove,button(msg("Télécharger le ZIP"),downloadJob(job),"primary")),
      button(msg("Nouvelle seed en conservant le lien"),()=>modal(msg("Nouvelle seed"),privateLink(job),
        help(msg("Copie le lien avant de continuer. Il restera valable jusqu’à son expiration.")),
        actions(button(msg("Retour"),()=>showJob(job)),button(msg("Continuer"),()=>clearJob(job),"primary"))),"link"));
    return;
  }
  if(status==="failed"){
    modal(msg("Génération interrompue"),help(msg("Le serveur a supprimé les fichiers de la tentative. Ferme ce lien pour recommencer avec ta configuration.")),
      actions(button(msg("Fermer le lien"),()=>cancelJob(job))));
    return;
  }
  const pause=job.transferring?button(msg("Pause"),()=>{
    job.paused=true;job.abort?.();pause.disabled=true;
  },"pause-transfer"):null;
  modal(msg("Génération · ")+job.hash,progressPanel(),
    help(job.transferring?msg("Garde cette page ouverte pendant le transfert des trois fichiers."):msg("Tu peux maintenant fermer cette page et revenir avec ton lien privé.")),
    privateLink(job),actions(musicToggle(),pause,remove));
  paintJob(job);
}
$("#pc-build").onclick=run(()=>{
  const config=requireReady(), seal=verified.hash;
  const open=()=>localDisc(config,seal);
  if(!acceptedPC)terms(open,true);else open();
});
$("#create").onclick=run(()=>{
  if(active)return showJob(active);
  if(hosted&&!service){location.reload();return;}
  const cfg=requireReady();
  if(!service){exportSeed(cfg,verified.hash);notify(msg("Fichier prêt à importer dans le générateur privé."));return;}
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
  if(hosted||location.hostname==="localhost"||location.hostname==="127.0.0.1") {
    try{
      const info=await api("status",{signal:AbortSignal.timeout(10000)});
      if(info.version===C.version&&info.media?.length===3&&Number.isSafeInteger(info.chunk_size)
          &&info.chunk_size>0&&info.chunk_size<=8*1024**2)service=info;
    }catch{service=null;}
  }
  if(service) {
    $("#flag-string").hidden=false;
    if(hasLink){
      try{
        const token=hasLink[1];
        active={...await api("job",{},token),token};
        showJob(active);
        if(active.phase==="building")poll(active);
      }catch(e){if(e.status===404)history.replaceState(null,"",location.pathname);failure(e);}
    }
  }else{
    $("#flag-string").hidden=true;
    if(hasLink)notify(hosted?msg("Serveur indisponible. Garde ton lien privé et réessaie."):
      msg("Ouvre ce lien dans le service privé qui a produit la partie."),true);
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
