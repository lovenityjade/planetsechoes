// Real-time, bounded 16-voice sequencer. One Web Audio worklet serves the
// entire song. Audio generation never blocks the upload or the form.
function compile(score,rate) {
  const frame=t=>Math.round(score.clock[Math.min(score.clock.length-1,t)]*rate);
  const result=[];
  for(const c of score.channels){
    const levels=[];
    for(const [t,x,ramp] of c.volume) {
      const at=frame(t);
      while(levels.length&&levels.at(-1).at>=at)levels.pop();
      levels.push({at,value:x,ramp});
    }
    for(let i=0;i<levels.length;i++){
      const p=levels[i],n=levels[i+1];
      p.step=n?.ramp?(n.value-p.value)/(n.at-p.at):0;
    }
    const pan=c.balance.map(([t,x])=>({at:frame(t),right:(1+x)*.5}));
    let a=0,b=0;
    for(const n of c.notes){
      const start=frame(n.time),end=frame(n.end);
      const patch=score.patches.get(n.patch);
      const attack= Math.min((end-start)*.35,rate*Math.max(.001,2**((n.attack??patch.attack)/4-11)*.112));
      const release= Math.floor(rate*(n.legato?.005:Math.min(.12,.0015*2**(patch.release-2))));
      const vol=[];
      while(levels[a+1]?.at<=start)a++;
      for(let j=a;j<levels.length&&levels[j].at<end+release;j++)vol.push(levels[j]);
      if(!vol.length)vol.push({at:start,value:1,step:0});
      while(pan[b+1]?.at<=start)b++;
      const p=pan[b]?.right??.5;
      const speed=Math.min(3.999,patch.pitch[n.key]*2**(n.oct-6))*44100/rate;
      const decay=patch.sustain>=90?1:Math.exp(-(2**((64-patch.sustain)/4)*.12)/rate);
      result.push({start,end,speed,release,attack,decay,vol,wave:patch.wave,loop:patch.loop,
        left:1-p,right:p,delay:frame(n.time+n.delay),depth:n.depth*.00047});
    }
  }
  return result.sort((a,b)=>a.start-b.start);
}

function buffer(size,rate) {
  return {line:new Float32Array(Math.max(1,Math.round(size*rate/44100))),pos:0,damp:0};
}
function reverb(rate,off) {
  const early=[1439,1597,1759,1973,2063,2213].map(n=>buffer(n+off,rate));
  const diffuse=[311,173,67].map(n=>buffer(n+off,rate));
  return signal=>{
    let total=0;
    for(let j=0;j<early.length;j++){
      const e=early[j],sample=e.line[e.pos];
      e.damp=.68*sample+.32*e.damp;
      e.line[e.pos]=signal+e.damp*.75;
      if(++e.pos>=e.line.length)e.pos=0;
      total+=sample;
    }
    for(let j=0;j<diffuse.length;j++){
      const e=diffuse[j],sample=e.line[e.pos];
      const v=total+.48*sample;
      e.line[e.pos]=v;
      if(++e.pos>=e.line.length)e.pos=0;
      total=sample-.48*v;
    }
    return total*.048;
  };
}

export class Mixer {
  constructor(score,rate) {
    this.notes=compile(score,rate);
    this.voices=[];
    this.loop=Math.round(score.loop*rate);
    this.end=Math.round(score.duration*rate);
    this.loopIndex=this.notes.findIndex(n=>n.start>=this.loop);
    this.vibrato=2*Math.PI*4.45/rate;
    this.next=0;this.time=0;
    this.roomL=reverb(rate,0);this.roomR=reverb(rate,31);
    this.gain=0;
  }
  render(left,right,volume=.48) {
    let t=this.time;
    for(let i=0;i<left.length;i++,t++){
      if(t>=this.end) {
        t=this.loop;this.next=this.loopIndex;this.voices.length=0;
      }
      while(this.next<this.notes.length&&this.notes[this.next].start<=t) {
        const note=this.notes[this.next++];
        this.voices.push({note,env:0,cursor:0,a:0});
      }
      let l=0,r=0;
      for(let j=this.voices.length-1;j>=0;j--) {
        const v=this.voices[j],n=v.note, length=n.wave.length;
        if(t>=n.end+n.release||(v.cursor>=length&&n.loop<0)) {
          this.voices[j]=this.voices.at(-1);this.voices.pop();
          continue;
        }
        if(v.cursor>=length)v.cursor=n.loop+(v.cursor-length)%(length-n.loop);
        const k=Math.floor(v.cursor),fract=v.cursor-k,first=n.wave[k];
        const next=k+1===length?(n.loop<0?0:n.wave[n.loop]):n.wave[k+1];
        if(t-n.start<n.attack)v.env=Math.min(1,(t-n.start+1)/n.attack);
        else v.env*=n.decay;
        while(v.a+1<n.vol.length&&n.vol[v.a+1].at<=t)v.a++;
        const a=n.vol[v.a];
        const gain=(a.value+a.step*(t-a.at))*(t>=n.end?1-(t-n.end)/n.release:1);
        const sample=(first+(next-first)*fract)*gain*v.env;
        l+=sample*n.left;r+=sample*n.right;
        v.cursor+=t>=n.delay&&n.depth?n.speed*(1+n.depth*Math.sin((t-n.delay)*this.vibrato)):n.speed;
      }
      this.gain+=(volume-this.gain)*.006;
      const mono=(l+r)*.5;
      left[i]=(l+this.roomL(mono))*this.gain;
      right[i]=(r+this.roomR(mono))*this.gain;
    }
    this.time=t;
  }
}
if(typeof AudioWorkletProcessor!=="undefined") {
  class PlanetTheme extends AudioWorkletProcessor {
    constructor(opts) {
      super();
      this.mixer=new Mixer(opts.processorOptions.score,sampleRate);
      this.volume=.48;this.port.onmessage=e=>{this.volume=e.data;};
    }
    process(_input,[output]) {
      this.mixer.render(output[0],output[1],this.volume);
      return true;
    }
  }
  registerProcessor("pe-theme",PlanetTheme);
}

