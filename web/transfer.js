import { $, $$, api, diskSize, el } from "./site.js";
import { msg, serverMessage } from "./locale.js";
import { runner } from "./runner.js";

export const stages={queue:msg("En attente du générateur"),identify:msg("Vérification des trois disques"),
  merge:msg("Assemblage des données"),party:msg("Équipe et matérias"),battles:msg("Préparation des combats"),
  shops:msg("Stocks et prix des boutiques"),world:msg("Création des escales"),atlas:msg("Décodage des cartes PS1"),
  routes:msg("Entrées, objectifs et rencontres"),parity:msg("Calcul des secteurs du CD"),verify:msg("Lecture de contrôle"),
  verified:msg("Disque vérifié"),erase:msg("Suppression des originaux"),erased:msg("Originaux supprimés"),
  package:msg("Préparation du ZIP privé"),complete:msg("Partie prête"),
  upload:msg("Transfert de tes disques"),failed:msg("Échec de la génération")};

export function progressPanel(){
  const bar=el("progress");
  bar.max=100;bar.value=0;bar.setAttribute("aria-label",msg("Progression"));
  const phase=el("strong","phase");
  phase.setAttribute("aria-live","polite");
  const track=el("div","track",runner());
  track.setAttribute("aria-hidden","true");
  return el("div","progress",
    el("div","title-row",phase,el("b","percent","0 %")),
    track,bar,
    el("ol","milestones",...[msg("Transfert"),msg("Génération"),msg("Contrôle"),"ZIP"].map(v=>el("li","",v))),
    el("div","disc-stats",...[1,2,3].map(n=>el("span","",el("i","disc-symbol"),"CD "+n,el("small","")))),
    el("div","transfer-volume"));
}

function bytesReceived(job,disc){
  return job.received.includes(disc.disc)?disc.size:job.offsets[disc.disc]||0;
}
function change(node,text){
  if(node.textContent!==text)node.textContent=text;
}
export function paintJob(job,service){
  if(!$("#modal").open||!$(".progress"))return;
  const waiting=job.phase==="waiting";
  const total=service.media.reduce((sum,d)=>sum+d.size,0);
  const done=service.media.reduce((sum,d)=>sum+bytesReceived(job,d),0);
  const sent=Math.min(total,done+(job.sending||0));
  const percent=waiting?55*sent/total:Math.min(100,55+.45*job.progress);
  const which=waiting?0:job.progress<79?1:job.stage==="package"||job.stage==="complete"?3:2;
  change($(".phase"),job.localStage||stages[job.stage]||msg("Génération"));
  change($(".percent"),Math.floor(percent)+" %");
  $(".runner").style.left=percent+"%";
  $("progress").value=percent;
  $$(".milestones li").forEach((node,i)=>{
    node.classList.toggle("done",i<which);
    node.classList.toggle("current",i===which);
    if(i===which)node.setAttribute("aria-current","step");else node.removeAttribute("aria-current");
  });
  $$(".disc-stats span").forEach((node,i)=>{
    const n=i+1,verified=job.received.includes(n),disc=service.media[i];
    const bytes=bytesReceived(job,disc)+(n===job.track?job.sending||0:0);
    node.classList.toggle("checked",verified);
    change($("small",node),verified?"✓":Math.min(99,Math.floor(100*bytes/disc.size))+" %");
  });
  $(".transfer-volume").hidden=!waiting;
  if(waiting){
    job.baseline??={at:performance.now(),done};
    const seconds=(performance.now()-job.baseline.at)/1000;
    let detail=diskSize(sent)+" / "+diskSize(total);
    if(seconds>5&&done>job.baseline.done&&done<total){
      // Estimate only the transfer. A queued build has no known duration.
      const speed=(done-job.baseline.done)/seconds;
      const left=Math.ceil((total-done)/speed);
      detail+=" · "+diskSize(speed)+"/s · "+msg("Envoi restant ≈ ")+
        (left>=60?Math.ceil(left/60)+" min":left+" s");
    }
    change($(".transfer-volume"),detail);
  }
}

// Only the server's acknowledged offset can advance an upload. A lost
// acknowledgement and a cut in the middle of a request need different retries.
function put(job,file,n,start,end,draw){
  return new Promise((resolve,reject)=>{
    const req=new XMLHttpRequest();
    req.open("PUT","api/v2/job/disc/"+n);
    req.timeout=240000;
    req.setRequestHeader("Authorization","Bearer "+job.token);
    req.setRequestHeader("Content-Type","application/octet-stream");
    req.setRequestHeader("Content-Range","bytes "+start+"-"+(end-1)+"/"+file.size);
    job.abort=()=>req.abort();
    req.upload.onprogress=e=>{job.sending=e.loaded;draw();};
    req.responseType="json";
    req.onload=()=>{
      if(req.status===200&&req.response?.offsets?.[n]===end)resolve(req.response);
      else {
        const err=Error(serverMessage(req.response?.error)||msg("Disque refusé."));
        err.status=req.status;
        reject(err);
      }
    };
    req.onerror=req.ontimeout=()=>reject(Error(msg("Transfert interrompu. Rouvre le lien privé pour reprendre.")));
    req.onabort=()=>reject(Error(msg("Transfert arrêté.")));
    req.send(file.slice(start,end));
  });
}
export async function uploadDisc(job,service,file,n){
  if(!file||file.size!==service.media[n-1].size)throw Error(msg("Piste manquante."));
  job.track=n;
  let attempts=0;
  const draw=()=>paintJob(job,service);
  while(!job.received.includes(n)&&job.phase==="waiting"&&!job.stopping&&!job.paused){
    const start=job.offsets[n]||0,end=Math.min(start+service.chunk_size,file.size);
    job.localStage=msg("Envoi du disque ")+n+msg(" sur 3");
    draw();
    try{
      const response=await put(job,file,n,start,end,draw);
      Object.assign(job,response);
      attempts=0;
    }catch(e){
      if(job.stopping||job.paused)throw e;
      if(e.status&&e.status!==409&&e.status<500)throw e;
      if(++attempts>3)throw Error(msg("Transfert interrompu. Rouvre le lien privé pour reprendre."));
      job.localStage=msg("Reconnexion…");
      job.sending=0;draw();
      await new Promise(done=>setTimeout(done,750*2**(attempts-1)));
      if(job.stopping||job.paused)return;
      try{Object.assign(job,await api("job",{},job.token));}
      catch(err){if(err.status===404)throw err;}
    }finally{
      job.abort=null;job.sending=0;
    }
  }
  job.track=0;draw();
}
