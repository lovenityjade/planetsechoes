import { msg } from "./locale.js";
// A small, bounded player for the instrument bank and world theme on the user's
// US PS1 disc. No sample, sequence, or recording is distributed with the site.
import { readXA, discNumber } from "./disc.js";

const lengthTable=[192,96,48,24,12,6,3,32,16,8,4];
const check=ok=>{if(!ok)throw Error(msg("La séquence musicale du disque est incompatible."));};
const word=(a,i)=>a[i]|(a[i+1]<<8);
function inflate(input) {
  const out=new Uint8Array(707332);
  let pos=0;
  for(let i=4;i<input.length;){
    const mask=input[i++];
    for(let k=0;k<8&&i<input.length;k++){
      if(mask&(1<<k))out[pos++]=input[i++];
      else {
        const address=input[i]|(input[i+1]&240)<<4,back=(pos+0xfee-address)&4095;
        let length=(input[i+1]&15)+3;
        i+=2;
        check(back>0&&pos+length<=out.length);
        while(length--){out[pos]=pos<back?0:out[pos-back];pos++;}
      }
    }
  }
  check(pos===out.length);
  return out;
}

function instrument(index,bank,data) {
  const base=index*64;
  const first=bank.getUint32(base,true)-0xff0;
  const repeat=bank.getUint32(base+4,true)-0xff0;
  const pitch=Array.from({length:12},(_,i)=>bank.getUint32(base+16+4*i,true)/4096);
  check(first>=32&&repeat>=first&&pitch.every(n=>n>0&&n<64));
  const wave=[];
  const filters=[[0,0],[60,0],[115,-52],[98,-55],[122,-60]];
  let one=0,two=0,p=first,flags;
  do {
    check(p+16<=data.length&&wave.length<120000);
    const info=data[p],shift=info&15;
    flags=data[p+1];
    check((info>>4)<5&&shift<13);
    const [a,b]=filters[info>>4];
    for(let j=0;j<28;++j) {
      const v=data[p+2+(j>>1)]>>(4*(j&1))&15;
      const residual=((v>=8?v-16:v)<<12)>>shift;
      const value=residual+((a*one+b*two+32)>>6);
      two=one;one=Math.max(-32768,Math.min(32767,value));
      wave.push(one/32768);
    }
    p+=16;
  }while(!(flags&1));
  const loop=flags&2?(repeat-first)/16*28:-1;
  check(loop<wave.length);
  return {wave:Float32Array.from(wave),loop,pitch,attack:bank.getUint8(base+8),
    sustain:bank.getUint8(base+11),release:bank.getUint8(base+12)};
}

function channel(s,start,tempos) {
  let t=0,p=start,oct=4,patch=0,duration=0,legato=false,whole=false;
  let gain=127,level=127,pan=64,attack=null,delay=0,depth=0,last;
  let notes=[],volume=[],balance=[],repeat=[],positions=new Map();
  for(let n=0;n<16384;n++){
    check(p<s.length&&t<=30000);
    positions.set(p,t);
    const op=s[p++];
    if(op<154) {
      const ticks=duration||lengthTable[op%11], key=Math.floor(op/11);
      duration=0;
      const end=t+ticks-(legato||whole?0:2);
      if(key<12){
        check(oct>=0&&oct<12);
        last={time:t,end,key,oct,patch,attack,depth,delay,legato};
        notes.push(last);
      }else if(key===12&&last)last.end=end;
      else if(key===13)last=null;
      t+=ticks;
      continue;
    }
    switch(op) {
      case 0xa1: patch=s[p++];attack=null;break;
      case 0xa2: duration=s[p++];break;
      case 0xa3: gain=s[p++];break;
      case 0xa5: oct=s[p++];break;
      case 0xa6: oct++;break;
      case 0xa7: oct--;break;
      case 0xa8: level=s[p++];volume.push([t,level*gain/16384,false]);break;
      case 0xa9: {
        const slide=s[p++]||256;
        volume.push([t,level*gain/16384,false]);
        level=s[p++];volume.push([t+slide,level*gain/16384,true]);
        break;
      }
      case 0xaa: pan=s[p++];balance.push([t,(pan-64)/64]);break;
      case 0xad: attack=s[p++];break;
      case 0xb4: delay=s[p];p+=3;break;
      case 0xb5: depth=s[p++];break;
      case 0xb6: depth=0;break;
      case 0xc2: break;
      case 0xc8: repeat.push({p,n:1});break;
      case 0xc9: {
        const count=s[p++]||256,top=repeat.at(-1);
        check(top);
        if(top.n++<count)p=top.p;else repeat.pop();
        break;
      }
      case 0xcc:legato=true;break;
      case 0xcd:legato=false;break;
      case 0xd0:whole=true;break;
      case 0xd1:whole=false;break;
      case 0xe8:tempos.set(t,word(s,p));p+=2;break;
      case 0xea:case 0xfd:case 0xfe:p+=2;break;
      case 0xee:{
        const dest=p+2+((word(s,p)<<16)>>16);
        check(positions.has(dest));
        return {notes,volume,balance,loop:positions.get(dest),end:t};
      }
      default:check(false);
    }
  }
  check(false);
}

export async function readScore(file) {
  await discNumber(file);
  const [packed,bank,data]=await Promise.all([readXA(file,3070,448253),
    readXA(file,480,8192),readXA(file,219,483232)]);
  const s=inflate(packed).subarray(678672,688016);
  check(new TextDecoder().decode(s.slice(0,4))==="AKAO"&&word(s,4)===14&&word(s,6)+16===s.length&&word(s,16)===65535);
  const tempos=new Map(),channels=[];
  for(let n=0;n<16;n++)channels.push(channel(s,22+2*n+word(s,20+2*n),tempos));
  const {loop,end}=channels[0];
  check(loop===3456&&end===23808&&channels.every(c=>c.end===end&&c.loop===loop));
  const clock=new Float64Array(end+1);
  let interval=0;
  for(let t=0;t<end;t++) {
    if(tempos.has(t))interval=65536/tempos.get(t)*(0x44e8*8/33868800);
    check(interval>.002&&interval<.08);
    clock[t+1]=clock[t]+interval;
  }
  const patches=new Map(),attr=new DataView(bank.buffer);
  for(const c of channels)for(const note of c.notes)if(!patches.has(note.patch))
    patches.set(note.patch,instrument(note.patch,attr,data));
  return {channels,clock,patches,duration:clock[end],loop:clock[loop]};
}
