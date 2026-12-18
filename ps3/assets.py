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
import os
app=os.environ.get("STUDIO")=="1"
solo=os.environ.get("CONSOLE")=="1"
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
logo.thumbnail((385,190),Image.Resampling.LANCZOS)
image.paste(logo,((W-logo.width)//2,12),logo)
text(102,88,"PS3   /   PREVIEW" if app else "PS3   /   ONLINE ALPHA" if solo else "PS3   /   ALPHA",19,aqua,True)
text(1001,88,"planetsechoes.com",21)
if app:
    panel(100,204,686,413)
    panel(800,204,380,413)
elif solo:
    panel(100,204,650,320)
    panel(764,204,416,320)
    panel(100,536,1080,102)
    text(134,241,"Seed settings",29,aqua,True)
    text(798,241,"Planet Shards",29,aqua,True)
    text(798,329,"Return to Bugenhagen to win.",24)
    text(798,377,"Original discs   /   PSXISO",21,aqua,True)
    text(798,479,"Local build    /    No disc upload",22,'#c6d9ff')
else:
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
# Kenney, Input Prompts Pixel 16x (CC0), packed tilemap.
# https://kenney-assets.itch.io/input-prompts-pixel-16
sheet=Image.open(Path(__file__).with_name("prompts.png")).convert("RGBA")
def tile(x,y):
    return sheet.crop((16*x,16*y,16*x+16,16*y+16))
def face(x):
    # The two adjacent tiles contain complementary halves of one symbol.
    return Image.alpha_composite(tile(x,17),tile(x+1,17))
buttons=dict(cross=face(23),circle=face(19),triangle=face(17),square=face(21),
             pad=tile(0,1),start=tile(21,20),l1=tile(19,18),r1=tile(20,18))
def prompt(x,keys,label):
    for key in keys.split():
        sprite=buttons[key].resize((48,48),Image.Resampling.NEAREST)
        image.paste(sprite,(x,641),sprite)
        x+=47
    text(x+4,665,label,22)
if solo and not app:
    prompt(104,'cross','Build')
    prompt(228,'pad','Edit')
    prompt(341,'l1 r1','Digit')
    prompt(508,'square','Roll')
    prompt(633,'triangle','Rescan')
    prompt(795,'start','Save')
    prompt(980,'circle','Cancel / Exit')
elif not app:
    prompt(104,'cross','Build disc')
    prompt(338,'pad','Select patch')
    prompt(629,'triangle','Rescan')
    prompt(980,'circle','Cancel / Exit')
image.save(out/"layout.png")
# Project typography fallback before a valid original menu archive is mounted.
font=ImageFont.truetype('web/assets/fonts/BarlowSemiCondensed-Medium.ttf',25 if app else 28)
data=bytearray()
for i in range(32,256 if app else 127):
    c=chr(i) if chr(i).isprintable() else " "
    # Reuse C1 control slots in the studio font only (see display.h).
    if app:
        c={128:"œ",129:"Œ",130:"’",131:"–",132:"—"}.get(i,c)
    cell=Image.new('L',(32,40))
    ImageDraw.Draw(cell).text((1,19),c,font=font,anchor='lm',fill=255)
    data.append(round(font.getlength(c)))
    data.extend(cell.tobytes())
payload=zlib.compress(image.convert('RGBA').tobytes()+data,6)
with (out/"screen.h").open("w") as f:
    print("static const unsigned char artwork[]={",file=f)
    for start in range(0,len(payload),32):print(",".join(map(str,payload[start:start+32]))+",",file=f)
    print("};",file=f)
    if app:
        for key, sprite in buttons.items():
            print(f"static const unsigned char icon_{key}[]={{", file=f)
            print(",".join(map(str, sprite.tobytes())), "};", file=f)
