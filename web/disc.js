import { msg } from "./locale.js";
// Decode the player's own North American PS1 menu resources in browser memory.
// No extracted game images are shipped in this repository or saved in web storage.
const sizes = [747435024, 732657408, 659561952];
const RAW = 2352, BLOCK = 2048;
const u16 = (a, i) => a[i] | a[i+1] << 8;
const u32 = (a, i) => (u16(a,i) | u16(a,i+2) << 16) >>> 0;

export async function readXA(file, lba, length) {
  const first = lba * RAW;
  const n = Math.ceil(length / BLOCK);
  const bytes = new Uint8Array(await file.slice(first, first + n * RAW).arrayBuffer());
  if (bytes.length !== n * RAW) throw Error(msg("Piste PS1 tronquée."));
  const data = new Uint8Array(length);
  for (let i = 0; i < n; ++i) {
    const p = i * RAW + 24;
    data.set(bytes.subarray(p, p + Math.min(BLOCK, length - BLOCK*i)), i * BLOCK);
  }
  return data;
}

export async function discNumber(file) {
  const index = sizes.indexOf(file.size);
  if (index >= 0) {
    const cnf = new TextDecoder().decode(await readXA(file, 23, 68));
    if (cnf.startsWith("BOOT = cdrom:\\SCUS_941.6" + (3+index) + ";1")) return index + 1;
  }
  throw Error(msg("Sélectionne une piste BIN nord-américaine de Final Fantasy VII au format MODE2/2352."));
}

async function archive(data) {
  const result = [];
  let p = 0;
  while (p+6 <= data.length && result.length < 3) {
    const size = u16(data,p), length = u16(data,p+2);
    if (!size) break;
    const input = new Blob([data.slice(p+6,p+6+size)]);
    const reader = input.stream().pipeThrough(new DecompressionStream("gzip")).getReader();
    const part = new Uint8Array(length);
    let offset = 0;
    try {
      for (;;) {
        const {done, value} = await reader.read();
        if (done) break;
        part.set(value,offset);
        offset += value.length;
      }
    } finally { await reader.cancel(); }
    if (offset !== length) throw Error(msg("Archive du menu incomplète."));
    result.push(part);
    p += size+6;
  }
  return result;
}

export function canvas(w,h) {
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  return c;
}

export function texture(src, palette = 0) {
  if (u32(src,0) !== 16 || ![8,9].includes(u32(src,4))) throw Error(msg("Texture PS1 inconnue."));
  const pix = 8+u32(src,8), bits = src[4] === 8 ? 4 : 8;
  const w = u16(src,pix+8)*16/bits, h = u16(src,pix+10);
  if (!w || !h || w>1024 || h>512 || pix+12+w*h*bits/8 > src.length) throw Error(msg("Texture PS1 invalide."));
  const out = canvas(w,h), ctx = out.getContext("2d"), frame = ctx.createImageData(w,h);
  for (let i=0; i < w*h; ++i) {
    const byte = src[pix+12+Math.floor(i*bits/8)];
    const index = bits === 4 ? byte >> ((i%2)*4) & 15 : byte;
    const c = u16(src,20+2*((1<<bits)*palette+index));
    for (let n=0; n<3; n++) frame.data[4*i+n] = Math.round(((c >> (n*5)) & 31)*255/31);
    frame.data[4*i+3] = c ? 255 : 0;
  }
  ctx.putImageData(frame,0,0);
  return out;
}

export function clip(src,x,y,w,h) {
  const out = canvas(w,h);
  out.getContext("2d").drawImage(src,x,y,w,h,0,0,w,h);
  return out;
}

export async function resources(file) {
  await discNumber(file);
  const [icons, letters, widths] = await archive(await readXA(file,615,13266));
  if (icons?.length !== 33312 || letters?.length !== 32800 || widths?.length !== 1302)
    throw Error(msg("Ressources du menu incompatibles."));
  const choco = texture(await readXA(file,53973,2848));
  return {icons,letters,widths,choco};
}


// Same code points as the North American field font. Width and padding come
// from the third archive, while the glyphs retain their native antialiasing.
const alphabet = Array.from({length:95}, (_,i)=>String.fromCharCode(32+i)).join("")+
  " ÄÅÇÉÑÖÜáàâäãåçéèêëíìîïñóòôöõúùûü♥°¢£↔→♪ßα  ´¨≠ÆØ∞±≤≥¥µ∂ΣΠπ⌡ªºΩæø¿¡¬√ƒ≈∆«»… ÀÃÕŒœ–—“”‘’÷◊ÿŸ⁄ ‹›ﬁﬂ■‧‚„‰ÂÊÁËÈÍÎÏÌÓÔ ÒÚÛÙıˆ˜¯˘˙˚¸˝˛ˇ";
let loaded;
let loading = 0;
export function label(text, palette = 14) {
  const el = document.createElement("span");
  el.className = "glyph";
  el.textContent = text;
  el.dataset.letters = text;
  el.dataset.palette = palette;
  if (loaded) drawLabel(el);
  return el;
}
function drawLabel(el) {
  const line = el.dataset.letters;
  if (!line) return;
  const codes = Array.from(line, c => alphabet.indexOf(c));
  if (codes.some(i=>i<0)) return;
  const font = loaded.fonts[el.dataset.palette] || loaded.fonts[14];
  const advance = codes.map(id=>loaded.widths[id] & 31);
  const w = advance.reduce((a,b)=>a+b,0)+3;
  const out=canvas(w,12), ctx=out.getContext("2d");
  let x=0;
  codes.forEach((id,i)=>{
    ctx.drawImage(font, (id%21)*12, Math.floor(id/21)*12, 12,12, x+(loaded.widths[id]>>5),0,12,12);
    x+=advance[i];
  });
  out.setAttribute("aria-hidden","true");
  el.setAttribute("aria-label",line);
  const original = document.createElement("span");
  original.className = "sr-only";
  original.textContent = line;
  el.replaceChildren(original,out);
}

const varImage = (name,c) => document.documentElement.style.setProperty("--"+name, 'url("'+c.toDataURL()+'")');

export async function loadSkin(file) {
  const round = ++loading;
  const r = await resources(file);
  r.fonts = {14:texture(r.letters,14),12:texture(r.letters,12)};
  r.portraits = await Promise.all([53951,53953,53955,53957,53959,53961,53963,53965,53967].map(
    async pos=>texture(await readXA(file,pos,2848))));
  if (round !== loading) return;
  loaded=r;
  const sheet = texture(r.icons,1);
  varImage("point",clip(sheet,224,8,24,14));
  varImage("choco",r.choco);
  for(let i=0;i<12;++i)
    varImage("seal"+i,clip(sheet,96+(i%2)*16,112+Math.floor(i/2)*16,16,16));
  for (let i=0;i<9;++i) varImage("hero"+i,r.portraits[i]);
  const frame = canvas(24,24), ctx=frame.getContext("2d");
  for (const [u,v,x,y] of [[0,232,0,0],[0,224,8,0],[8,232,16,0],[0,240,0,8],
                          [24,240,16,8],[16,224,0,16],[16,232,8,16],[24,224,16,16]]) {
    ctx.drawImage(sheet,u,v,8,8,x,y,8,8);
  }
  varImage("frame",frame);
  document.documentElement.classList.add("psx");
  document.querySelectorAll("[data-letters]").forEach(drawLabel);
  return r;
}

export function clearSkin() {
  loaded = undefined;
  ++loading;
  document.querySelectorAll("[data-letters]").forEach(el=>el.textContent=el.dataset.letters);
  document.documentElement.classList.remove("psx");
  for(const prop of Array.from(document.documentElement.style))
    if(/^--(point|hero\d+|choco|frame|seal\d+)$/.test(prop)) document.documentElement.style.removeProperty(prop);
}
