// A tiny original courier. Keep the four poses on one strip so the browser can
// animate the run independently of network updates and the PS1 music worklet.
import { el } from "./site.js";

const ink={
  x:"#23133e",z:"#97411c",a:"#ef791c",o:"#ffb329",
  y:"#ffde31",l:"#fff58b",w:"#fffde9",p:"#ff996a",b:"#6bdafa"
};
const head=[
  "   xx     xxx",
  "   xlxx  xlyx",
  " xxxylyxxlyox",
  " xylllyyyyoxx",
  "  xoyyylllllyxx",
  " xxyyyllwwwlllyx",
  "xlloyyyllyyyylyx",
  "xxoyyyyyyyxwxyyx",
  "  xoyyyyylxbxyyx",
  "  xoyyyypplxxlxxx",
  "   xoyylllllwxoaoox",
  "   xoyllwwwllxazxx",
  "  xoyylwwwwwxxzx",
  "  xoyylwwwwx",
];
const body=[
  "xxxx    xxx",
  "xlyyxxxxlyyxxxx",
  " xylyyylllyyyyxx",
  "  xoyyyllyyyyyllx",
  " xxyyoyyyyyyyllwx",
  "xlllyoyyyyyyllwwx",
  "xxooyoyyyyylwwwwx",
  "  xxxoyyooyllwwx",
  "     xaaooooolx",
  "      xxzzaaxx",
  "        xxxx"
];
const wings=[
  ["xxxxxx","xwwlllyxx"," xllyyyyox"," xloyyyoox","  xloyoax","   xzoax","    xxx"],
  ["     xxxx","  xxxllllx"," xlllyyyyox","xlyyyyooyox","xxlloooyax","  xzzzzxx"],
  ["     xxxx","    xllllyx","    xlyyyoox","   xlyyyyoox","   xlyoyyox","  xlxloyax","  xxxoaxx","    xxx"],
  ["   xxxxx","  xlwlllyx"," xwlllyyyox"," xlyyyoyyox","xlllyoyoax","xxxoozaxx","   xxx"]
];
const strides=[
  ["     xxxx xxx","    xzax  xaox","   xzxx   xzaxx","   xax     xaoox","   xxx      xxxx"],
  ["    xxxx   xxx","   xazx   xaox","  xzxx    xzax","  xax    xaooox","  xxx    xxxxxx"],
  ["   xxx    xxx","   xzax  xzaxx","    xzaxx  xzox","    xaox    xxx","    xxxx"],
  ["      xxx  xxx","     xzax  xaox","    xzx     xzax","   xax      xaoox","   xxx      xxxxx"]
];
export function runner(){
  const width=29,height=28;
  const strip=el("canvas");
  strip.width=width*4;strip.height=height;
  const ctx=strip.getContext("2d");
  function stamp(rows,x,y){
    rows.forEach((row,j)=>Array.from(row).forEach((c,i)=>{
      if(!ink[c])return;
      ctx.fillStyle=ink[c];ctx.fillRect(x+i,y+j,1,1);
    }));
  }
  for(let frame=0;frame<4;frame++){
    const x=frame*width,bob=frame%2;
    stamp(strides[frame],2+x,22-bob);
    stamp(body,x+1,13-bob);
    stamp(head,x+10,1-bob);
    stamp(wings[frame],3+x,12+frame%2);
    if(frame===0||frame===3){
      ctx.fillStyle="#c9eaff";
      ctx.fillRect(x+1,24,2,1);ctx.fillRect(x+4,26,1,1);
    }
  }
  return el("div","runner",strip);
}
