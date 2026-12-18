import {english,msg} from "./locale.js";
import { $, actions, button, close, el, help, input, modal, run } from "./site.js";
import {discNumber} from "./disc.js";
import {progressPanel,stages} from "./transfer.js";

const tr=(en,fr)=>english?en:fr;
export const pcText={
  title:tr("Build on this PC","Générer sur ce PC"),
  hint:tr("No disc uploads · Chrome, Edge or Brave","Aucun envoi des disques · Chrome, Edge ou Brave"),
  privacy:tr("Only your seed and settings go to the server. Your three BIN files stay on this computer.",
    "Seuls la seed et ses réglages sont envoyés au serveur. Tes trois fichiers BIN restent sur cet ordinateur.")
};
const recommend=tr("Use an up-to-date Chromium browser on PC, such as Chrome, Edge or Brave.",
  "Utilise un navigateur Chromium à jour sur PC, comme Chrome, Edge ou Brave.");
const noSpace=tr("Insufficient browser storage. Free up space and use a regular window.",
  "Espace temporaire insuffisant. Libère de l’espace et utilise une fenêtre normale.");
const cancel=()=>button(msg("Annuler"),close);
const title=seal=>pcText.title+" · "+seal;

function compatible(){
  return !!(window.isSecureContext && window.WebAssembly && window.Worker && window.showSaveFilePicker
    && navigator.storage?.getDirectory && window.FileSystemFileHandle
    && navigator.locks && navigator.storage.estimate);
}

export function localDisc(config,seal){
  if(!compatible()){
    modal(pcText.title,el("p","teal",recommend),
      help(tr("This browser lacks a required feature. Firefox supports WebAssembly but lacks the direct save dialog used here. No discs were sent.",
        "Une fonction requise manque. Firefox prend en charge WebAssembly, mais pas le sélecteur utilisé ici pour enregistrer directement le ZIP. Aucun disque envoyé.")),
      actions(button(msg("Fermer"),close)));
    return;
  }
  const list=new Map(),rows=el("div","discs"),select=input("file");
  select.multiple=true;select.accept=".bin";select.hidden=true;select.id="pc-files";
  const build=button(tr("Build locally","Générer en local"),()=>start(config,seal,[...list.values()]),"primary");
  build.id="pc-start";
  function paint(){
    rows.replaceChildren();
    for(let i=1;i<=3;i++){
      const f=list.get(i);
      const row=el("div","disc-row",el("i","disc-symbol"),el("strong","","CD "+i),
        el("span",f?"teal":"",f?.name||msg("En attente")));
      if(f)row.append(button("×",()=>{list.delete(i);paint();},"square"));
      rows.append(row);
    }
    build.disabled=list.size!==3;
  }
  select.onchange=run(async()=>{
    const files=Array.from(select.files);select.value="";
    for(const file of files){
      const number=await discNumber(file);
      list.set(number,file);paint();
    }
  });
  modal(title(seal),el("p","teal",pcText.privacy),help(recommend),
    help(tr("Select all three US PS1 BIN files. Allow 3 GB of free space for temporary files and the ZIP. The first run downloads about 20 MB of tools.",
      "Choisis les trois BIN US de FFVII sur PS1. Prévois 3 Go libres pour les fichiers temporaires et le ZIP. Le premier lancement charge environ 20 Mo d’outils.")),
    select,button(msg("Choisir les pistes BIN"),()=>select.click()),rows,actions(cancel(),build));
  paint();
}

function start(config,seal,discs){
  const panel=progressPanel(),bar=$("progress",panel),phase=$(".phase",panel);
  $(".disc-stats",panel).remove();
  $(".milestones li",panel).textContent=tr("Local files","Fichiers locaux");
  const note=help(tr("Keep this window open. Closing cancels the build.","Garde cette fenêtre ouverte. La fermer annule la génération."));
  modal(title(seal),panel,note,actions(cancel()));
  const controller=new AbortController(),signal=controller.signal;
  const dialog=$("#modal");
  let worker;
  const stop=()=>{controller.abort();worker?.terminate();};
  dialog.addEventListener("close",stop,{once:true});
  window.addEventListener("pagehide",stop,{once:true});
  const paint=(text,n)=>{
    phase.textContent=text;
    $(".percent",panel).textContent=n+" %";
    bar.value=n;$(".runner",panel).style.left=n+"%";
    const step=n<9?0:n<79?1:n<95?2:3;
    panel.querySelectorAll("li").forEach((li,i)=>li.className=i<step?"done":i===step?"current":"");
  };
  paint(tr("Checking settings","Vérification des réglages"),0);
  const aborted=new Promise(resolve=>signal.addEventListener("abort",resolve,{once:true}));
  async function build(){
    const response=await fetch("api/v2/patch",{method:"POST",signal,headers:{"Content-Type":"application/json"},
      body:JSON.stringify(config),cache:"no-store",redirect:"error",credentials:"omit"});
    if(!response.ok)throw Error(tr("Seed verification failed. Reload and try again.","Échec de la vérification. Recharge le site et réessaie."));
    const recipe=new Uint8Array(await response.arrayBuffer());
    const doc=JSON.parse(new TextDecoder().decode(recipe));
    if(doc.seal!==seal||doc.format!=="pepatch/1")throw Error(msg("Le hash a changé. Recharge la page avant tout transfert."));
    const root=await navigator.storage.getDirectory();
    const name="pe-local-v1";
    // Exclusive origin lock makes cleanup after a closed tab safe.
    async function cleanup(){
      try{await root.removeEntry(name,{recursive:true});}
      catch(e){if(e.name!=="NotFoundError")throw e;}
    }
    await cleanup();
    const estimate=await navigator.storage.estimate();
    if(estimate.quota-estimate.usage<880000000)throw Error(noSpace);
    const directory=await root.getDirectoryHandle(name,{create:true});
    try{
      if(signal.aborted)return;
      const result=new Promise((resolve,reject)=>{
        worker=new Worker(new URL("./wasm/worker.js",location.href),{type:"module"});
        worker.onerror=()=>reject(Error(tr("Could not load the local engine. Reload the site.","Chargement du moteur impossible. Recharge le site.")));
        worker.onmessage=({data})=>{
          if(data.error){
            const disc=data.error.match(/Disc ([123]) integrity mismatch/);
            reject(Error(disc?tr("Disc "+disc[1]+" failed CRC32 or SHA-256 verification.","Le disque "+disc[1]+" ne passe pas la vérification CRC32 ou SHA-256."):
              data.error.includes("QuotaExceeded")?noSpace:tr("Local build failed during ","Échec de la génération locale à l’étape ")+phase.textContent));
          }else if(data.sha256)resolve(data);
          else paint(stages[data.stage]||tr("Loading WebAssembly","Chargement de WebAssembly"),data.progress);
        };
        worker.postMessage({directory,discs,recipe,config:new TextEncoder().encode(JSON.stringify(config)),race:doc.race,seal});
      });
      const done=await Promise.race([aborted,result]);
      if(!done||signal.aborted)return;
      worker.terminate();
      const save=button(tr("Save ZIP","Enregistrer le ZIP"),run(async()=>{
        save.disabled=true;
        try{
          const handle=await window.showSaveFilePicker({suggestedName:"Planets-Echoes-"+seal+".zip",
            types:[{description:"Planet’s Echoes",accept:{"application/zip":[".zip"]}}],excludeAcceptAllOption:true});
          if(!/\.zip$/i.test(handle.name))throw Error(tr("Choose a ZIP file.","Choisis un fichier ZIP."));
          signal.throwIfAborted();
          save.textContent=tr("Saving…","Enregistrement…");
          await done.archive.stream().pipeTo(await handle.createWritable(),{signal});
          if(!signal.aborted)modal(title(seal),el("p","teal",tr("Saved to ","Archive enregistrée dans ")+handle.name),
            help(tr("Extract the ZIP. Open the CUE to play.","Extrais le ZIP. Ouvre le CUE pour jouer.")),actions(button(msg("Fermer"),close)));
          stop();
        }catch(e){
          save.disabled=false;save.textContent=tr("Save ZIP","Enregistrer le ZIP");
          if(e.name!=="AbortError"&&!signal.aborted)throw e;
        }
      }),"primary");
      save.id="pc-save";
      modal(title(seal),el("p","teal",tr("Disc verified. Save your archive before closing.","Disque vérifié. Enregistre ton archive avant de fermer.")),
        help(tr("One BIN/CUE disc and the tracker files. No server copy.","Un disque BIN/CUE et les fichiers du tracker. Aucune copie sur le serveur.")),
        el("details","",el("summary","",msg("SHA-256 du disque")),el("code","wrap",done.sha256)),
        actions(cancel(),save));
      await aborted;
    }finally{
      worker?.terminate();
      await cleanup();
    }
  }
  navigator.locks.request("pe-disc-v1",{ifAvailable:true},lock=>{
    if(!lock)throw Error(tr("Another tab is building a disc.","Une autre fenêtre génère déjà un disque."));
    return build();
  }).catch(e=>{
    if(!signal.aborted)modal(title(seal),el("p","warning",e.message),help(recommend),actions(button(msg("Fermer"),close)));
  }).finally(()=>{
    dialog.removeEventListener("close",stop);
    window.removeEventListener("pagehide",stop);
  });
}
