// Dedicated worker. Fetch only same-origin program files, never upload input.
import {loadPyodide} from "./pyodide.mjs";
const root=new URL("./",import.meta.url).href;
const reader=new FileReaderSync();
let files=[],scratch=[],last=-1;
const parts=[];
self.pePart=buf=>{
  const view=buf.getBuffer("u8");
  try{parts.push(view.data.slice());}finally{view.release();}
};
self.peTrack=()=>parts.push(null);
self.peSize=i=>i<3?files[i].size:scratch[i-3].getSize();
self.peRead=(i,pos,buffer)=>{
  const view=buffer.getBuffer("u8");
  try {
    const n=Math.min(view.data.length,peSize(i)-pos);
    if(n<=0)return 0;
    if(i<3)view.data.set(new Uint8Array(reader.readAsArrayBuffer(files[i].slice(pos,pos+n))));
    else if(scratch[i-3].read(view.data.subarray(0,n),{at:pos})!==n)throw Error("Short read");
    return n;
  }finally{view.release();}
};
self.peWrite=(i,pos,buffer)=>{
  const view=buffer.getBuffer("u8");
  try {
    const n=scratch[i-3].write(view.data,{at:pos});
    if(n!==view.data.length)throw Error("Short write");
    return n;
  }finally{view.release();}
};
self.peResize=n=>scratch[0].truncate(n);
self.peProgress=(stage,ratio)=>{
  const progress=Math.floor(100*ratio);
  if(progress>last){last=progress;postMessage({stage,progress});}
};
async function loadCodecs(){
  const wasi={fd_close:()=>8,fd_write:()=>8,fd_seek:()=>8,proc_exit(){throw Error("Codec stopped");}};
  const {instance}=await WebAssembly.instantiate(await (await fetch(root+"codecs.wasm")).arrayBuffer(),
    {wasi_snapshot_preview1:wasi});
  const lib=instance.exports;
  lib._initialize();
  lib.pe_init();
  self.peCodec=(fn,buf,cap,offset)=>{
    const view=buf.getBuffer("u8");
    const size=view.data.length;
    const ptr=lib.malloc(size+8),dst=lib.malloc(cap+8);
    try {
      if(!ptr||!dst)throw Error("Out of memory");
      new Uint8Array(lib.memory.buffer,ptr,size).set(view.data);
      let n;
      if(fn==="pe_fix"){
        lib.pe_fix(ptr);
        return new Uint8Array(lib.memory.buffer,ptr,size).slice();
      }
      if(fn==="pe_scan")n=4*lib.pe_scan(ptr,offset,size/2352,dst,cap/4);
      else n=lib[fn](ptr,size,dst,cap);
      if(n<0||n>cap)throw Error("Invalid codec output");
      return new Uint8Array(lib.memory.buffer,dst,n).slice();
    }finally{lib.free(ptr);lib.free(dst);view.release();}
  };
}
self.onunhandledrejection=event=>{
  postMessage({error:String(event.reason).slice(-500)});
};
self.onmessage=async({data})=>{
  files=data.discs;
  self.peRecipe=data.recipe;
  self.peConfig=data.config;
  self.peRace=data.race;
  self.peSeal=data.seal;
  let result;
  try{
    peProgress("runtime",0);
    const [py,,bundle]=await Promise.all([loadPyodide({indexURL:root}),loadCodecs(),
      fetch(root+"engine.zip").then(r=>r.arrayBuffer())]);
    await py.loadPackage(["numpy","pillow"]);
    py.unpackArchive(bundle,"zip",{extractDir:"/pe"});
    const file=await data.directory.getFileHandle("track",{create:true});
    scratch.push(await file.createSyncAccessHandle());
    result=py.runPython("import sys; sys.path.insert(0,'/pe'); import pe_browser; pe_browser.run()");
  }catch(err){
    console.error(err.message);
    postMessage({error:String(err.message).slice(-1200)});
  }finally{
    for(const handle of scratch)handle.close();
  }
  if(result){
    const file=await (await data.directory.getFileHandle("track")).getFile();
    const archive=new Blob(parts.map(part=>part??file),{type:"application/zip"});
    postMessage({sha256:result,archive});
  }
};
