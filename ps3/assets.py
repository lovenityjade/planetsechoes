from pathlib import Path
from psx.merge import CRC32, DIGESTS, SIZES
out=Path(".tmp/ps3")
with (out/"media.h").open("w") as f:
    for name,items in (("crcs",CRC32),("sizes",SIZES)):
        print("static const unsigned "+name+"[]={"+",".join(map(str,items))+"};",file=f)
    print("static const unsigned char shas[3][32]={",file=f)
    for s in DIGESTS:
        print("{"+",".join(map(str,bytes.fromhex(s)))+"},",file=f)
    print("};",file=f)

from PIL import Image, ImageDraw, ImageFont
import numpy as np
import zlib
import struct
from io import BytesIO
logo=Image.open("web/assets/planets-echoes.png").convert("RGBA")
icon=Image.new("RGB",(320,176),"#030930")
icon.paste(logo.resize((312,156),Image.Resampling.LANCZOS),(4,10),logo.resize((312,156),Image.Resampling.LANCZOS))
icon.save(out/"ICON0.PNG")
W,H=1280,720
y,x=np.mgrid[:H,:W]
glow=np.exp(-((x-630)**2+(y-160)**2)/190000)
image=Image.fromarray(np.stack([2+5*glow,5+28*glow,20+57*glow],axis=2).astype('uint8'))
draw=ImageDraw.Draw(image)
def panel(x,y,w,h):
    draw.rounded_rectangle((x-2,y-2,x+w+2,y+h+4),9,fill='#000314',outline='#000000')
    draw.rounded_rectangle((x,y,x+w,y+h),7,fill='#162661',outline='#c8d3ec',width=4)
    for j in range(h-12):
        t=1-j/(h-12)
        draw.line((x+6,y+6+j,x+w-6,y+6+j),fill=(5+int(19*t),10+int(30*t),54+int(96*t)))
def text(x,y,txt,size=23,color='#f1f6ff',bold=False):
    family='ChakraPetch-SemiBold' if bold else 'BarlowSemiCondensed-Medium'
    font=ImageFont.truetype('web/assets/fonts/'+family+'.ttf',size)
    draw.text((x,y),txt,font=font,fill=color,stroke_width=1,stroke_fill='#030729',anchor='lm')
aqua='#79f5e7'
logo.thumbnail((456,228),Image.Resampling.LANCZOS)
image.paste(logo,((W-logo.width)//2,18),logo)
text(102,86,"PS3   /   ALPHA",19,aqua,True)
text(1010,86,"planetsechoes.com",21)
panel(100,244,608,270)
panel(722,244,458,270)
panel(100,526,1080,112)
text(134,284,"Original discs",30,aqua,True)
text(753,284,"Local patch",30,aqua,True)
for i in range(3):
    yy=345+56*i
    draw.ellipse((137,yy-14,165,yy+14),fill='#e0ebff',outline='#9faed3',width=2)
    draw.ellipse((146,yy-5,156,yy+5),fill='#0d2169')
    text(183,yy,"CD "+str(i+1),24)
text(754,397,"One PS1 disc    /    BIN + CUE",24)
text(754,458,"/dev_hdd0/PSXISO",23,'#b3caf7')
text(104,668,"[ X ]   Build disc          [ Left / Right ]   Patch          [ Triangle ]   Rescan",22)
text(987,668,"[ O ]   Cancel / Exit",22)
image.save(out/"layout.png")
# Project typography fallback before a valid original menu archive is mounted.
font=ImageFont.truetype('web/assets/fonts/BarlowSemiCondensed-Medium.ttf',28)
data=bytearray()
for i in range(32,127):
    c=chr(i)
    cell=Image.new('L',(32,40))
    ImageDraw.Draw(cell).text((1,19),c,font=font,anchor='lm',fill=255)
    data.append(round(font.getlength(c)))
    data.extend(cell.tobytes())
payload=zlib.compress(image.convert('RGBA').tobytes()+data,6)
with (out/"screen.h").open("w") as f:
    print("static const unsigned char artwork[]={",file=f)
    for start in range(0,len(payload),32):print(",".join(map(str,payload[start:start+32]))+",",file=f)
    print("};",file=f)
