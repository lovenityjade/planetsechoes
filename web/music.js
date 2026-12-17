import { $, modal, help, button, actions, input, close, run } from "./site.js";
let track, disc, enabled=false, consent=false;
const player = new Audio();
player.loop=true;
player.volume=.32;
function refresh() {
  $("#music").textContent=enabled?"♪ Couper":"♪ Musique";
  $("#music").setAttribute("aria-pressed",String(enabled));
}
async function play() {
  if(!consent)return;
  if(track){await player.play();enabled=true;refresh();}
}
export function soundConsent() {consent=true;play().catch(()=>{});}
export function musicSource(file){disc=file;}
export function chooseMusic(){
  if(enabled){player.pause();enabled=false;refresh();return;}
  if(track){run(play)();return;}
  const file=input("file");
  file.accept="audio/*";file.hidden=true;
  file.onchange=run(async ()=>{
    const f=file.files[0];if(!f)return;
    player.src=track=URL.createObjectURL(f);
    await play();close();
  });
  modal("Main Theme",help("Choisis un fichier audio de ta bibliothèque pour l’écouter en boucle. Le fichier reste sur ton appareil."),file,actions(button("Choisir un morceau",()=>file.click(),"primary")));
}
