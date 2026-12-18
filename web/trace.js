import { msg } from "./locale.js";
import { C } from "./catalog.js";
import { assert } from "./seed.js";

// A read-only snapshot. The PS1 module and BizHawk reader produce the same
// payload with a PE seal and checksum. PE3 adds visited routes for races.
const ranges=[[0x4f8,3],[0xbe4,8],[0xd04,118],[0xe64,64],[0xd8c,2],[0xeac,21]];
const codes=text=>Uint8Array.from(text.match(/../g)??[],v=>parseInt(v,16));
const hex=b=>Array.from(b,n=>n.toString(16).padStart(2,"0")).join("").toUpperCase();
const setBits=(save,flags)=>new Set(Object.entries(flags).filter(([,p])=>save[p[0]]&(1<<p[1])).map(([k])=>k));
function parseSave(save,manifest) {
  const view=new DataView(save.buffer,save.byteOffset,save.byteLength),abi=manifest.abi;
  assert(abi&&abi.base===0x8009c6e4&&abi.seal===0xd74,msg("Importe le tracker.json de cette partie pour activer la connexion."));
  assert(hex(save.subarray(abi.seal,abi.seal+6))==="5045"+manifest.hash,msg("Le hash de la partie en cours diffère du tracker."));
  const team=Array.from(save.subarray(0x4f8,0x4fb)).filter(x=>x!==255);
  // The flashback slot can be active, even alone. Hidden recruits do not
  // appear in the companion, but they still have a valid live save.
  assert(team.length && team.every(i=>i<9||i===10),msg("En attente d’une équipe valide."));
  const visited=setBits(save,abi.areas),arrivals={};
  if(manifest.discover){
    const regions=Object.keys(C.areas);
    for(const [i,area] of regions.entries()){
      if(!visited.has(area))continue;
      const key=regions[save[i<21?0xeac+i:0xe90+i-21]-1];
      assert(key&&manifest.routes.some(r=>r.origin===key)&&!Object.hasOwn(arrivals,key),
        msg("La liste des routes visitées est incomplète."));
      arrivals[key]=area;
    }
  }
  return {
    party:team.filter(x=>x<9).map(x=>C.heroes[x]),owned:setBits(save,abi.items),done:setBits(save,abi.locations),
    bosses:setBits(save,abi.bosses),approved:setBits(save,abi.approved),visited,arrivals,
    counters:Object.fromEntries(Object.entries(abi.counters).map(([k,off])=>[k,view.getUint16(off,true)])),
    fallen:new Set(C.heroes.filter((k,i)=>view.getUint16(0xd8c,true)&(1<<i))),
    room:view.getUint16(0xd5c,true),
    point:[0,2,4].map(offset=>view.getInt16(0xd6a+offset,true)),
    cleared:setBits(save,abi.flags).has("victory")
  };
}

export function readFrame(text,manifest) {
  const matches=Array.from(text.matchAll(/PE([23])\|([A-F0-9]{390}(?:[A-F0-9]{42})?)\|([A-F0-9]{4})/g));
  for(const match of matches.reverse()) {
    const bytes=codes(match[2]),check=bytes.reduce((n,v)=>(n*33+v)&65535,0);
    if(bytes.length!==(match[1]==="3"?216:195)||check!==parseInt(match[3],16))continue;
    if(manifest.discover&&match[1]!=="3")continue;
    const save=new Uint8Array(0x1000);
    let p=0;
    for(const [offset,n] of ranges) {save.set(bytes.subarray(p,p+n),offset);p+=n;}
    return parseSave(save,manifest);
  }
  throw Error(msg("En attente du relevé. Active Web tracker dans Echoes, puis ferme les menus."));
}

export function cardSlots(bytes,manifest) {
  assert(bytes.length===131072&&bytes[0]===77&&bytes[1]===67,msg("Choisis une carte mémoire PS1 brute de 128 Kio."));
  const seal=codes("5045"+manifest.hash),found=[];
  for(let block=1;block<16;block++) {
    if(bytes[block*128]!==0x51)continue;
    const begin=block*8192;
    for(let off=begin+0xd74;off<begin+0xd74+2048;off++) {
      if(!seal.every((x,i)=>bytes[off+i]===x))continue;
      const p=off-0xd74;
      const data=parseSave(bytes.slice(p,p+4096),manifest);
      found.push({block,data});break;
    }
  }
  assert(found.length,msg("Aucune sauvegarde de cette seed sur cette carte."));
  return found;
}

export function project(camera,point) {
  if(!Array.isArray(camera)||camera.length!==17||!point)return null;
  const uv=[0,1,2].map(i=>camera[9+i]+point.reduce((s,x,j)=>s+x*camera[3*i+j],0)/4096);
  if(uv[2]<=0||camera[15]<1||camera[16]<1)return null;
  return [0,1].map(i=>Math.max(0,Math.min(1,(camera[12]*uv[i]/uv[2]-camera[13+i])/camera[15+i])));
}
export async function tail(file) {
  return {frame:await file.slice(Math.max(0,file.size-32768)).text(), time:file.lastModified};
}

export function observe(read,manifest,onState,onError) {
  let closed=false,timer,stamp=0;
  async function sample() {
    try {
      const record=await read();
      if(closed)return;
      if(!record.frame)throw Error(msg("En attente du prochain relevé…"));
      const data=readFrame(record.frame,manifest);
      const stale=Date.now()-record.time>8000;
      if(stamp!==record.time||stale)onState(data,stale);
      stamp=record.time;
    } catch(e) {if(!closed)onError(e.message);}
    if(!closed)timer=setTimeout(sample,700);
  }
  sample();
  return ()=>{closed=true;clearTimeout(timer);};
}
