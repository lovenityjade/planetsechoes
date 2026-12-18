import { msg } from "./locale.js";
import { $, $$, modal, help, button, actions, close, notify, run } from "./site.js";
import { readScore } from "./score.js";

let disc,ctx,node,ready,consent=false,enabled=false,mute=false,round=0;
function refresh() {
  for(const control of $$("#music,.music-toggle")){
    control.textContent=enabled?msg("♪ Couper"):mute?msg("♪ Reprendre"):msg("♪ Musique");
    control.setAttribute("aria-pressed",String(enabled));
  }
}
async function start() {
  if(!consent||!disc||mute)return;
  if(!ctx)ctx=new AudioContext({latencyHint:"playback"});
  const seq=++round;
  if(!node) {
    const now=ctx;
    ready??=now.audioWorklet.addModule("./mixer.js");
    const [score]=await Promise.all([readScore(disc),ready,now.resume()]);
    if(seq!==round||!disc||mute)return;
    node=new AudioWorkletNode(ctx,"pe-theme",{numberOfInputs:0,numberOfOutputs:1,outputChannelCount:[2],
      processorOptions:{score}});
    node.onprocessorerror=()=>{enabled=false;refresh();notify(msg("Erreur de lecture du thème."),true);};
    node.connect(ctx.destination);
  } else await ctx.resume();
  node.port.postMessage(.48);enabled=true;refresh();
}
export function soundConsent() {
  consent=true;
  if(!ctx&&window.AudioContext)ctx=new AudioContext({latencyHint:"playback"});
  if(ctx)ctx.resume().catch(()=>{});
  run(start)();
}
export function musicSource(file) {
  if(!file){
    round++;node?.disconnect();node=null;disc=null;enabled=false;mute=false;
    if(ctx)ctx.close().catch(()=>{});
    ctx=null;ready=null;refresh();return;
  }
  disc=file;
  if(!node)run(start)();
}
export function chooseMusic() {
  if(enabled) {
    mute=true;enabled=false;node.port.postMessage(0);refresh();
    const current=ctx;
    setTimeout(()=>{if(mute&&current===ctx)current.suspend().catch(()=>{});},65);
    return;
  }
  if(disc){mute=false;run(start)();return;}
  modal("Main Theme",help(msg("Choisis un de tes trois disques PS1 US pour écouter le thème de la carte du monde. Les instruments et la partition sont lus localement. Le lecteur reproduit la spatialisation et la réverbération de façon approximative.")),
    actions(button(msg("Plus tard"),close),button(msg("Choisir une piste BIN"),()=>{close();$("#skin-file").click();},"primary")));
}
