"""Read the original PS1 map textures and field tile tables at build time.

Only the user's private build gets graphics. Nothing here is a map facsimile.
"""
from collections import defaultdict
from io import BytesIO
import base64, re, struct, sys
if sys.platform!="ps3":
    import numpy as np
    from PIL import Image
from .compress import unpack

WIDTH,HEIGHT=160,112
SECTORS=9
# Location anchors are indexes in the disc's world positioning code, not pixels.
ANCHORS={
    "kalm":1,"farm":2,"mine":3,"fort":5,"junon":6,"underwater":6,"gelnika":63,
    "islands":8,"slums":0,"reactor":0,"church":0,"market":0,"tower":0,"highway":0,"raid":0,
    "costa":11,"corel":13,"prison":14,"saucer":14,"gongaga":15,"cosmo":16,"gi":16,
    "nibel":17,"basement":17,"mount":31,"rocket":18,"wutai":21,"pagoda":21,"dachao":21,
    "temple":7,"mideel":51,"forest":38,"bone":23,"capital":24,"altar":24,
    "snow":25,"glacier":26,"cliff":35,"maze":32,"weapons":42,"crater":32,
}

def world_coordinates(disc):
    z=disc.read("WORLD/WM0.EV")
    pattern=bytes.fromhex("1001")+b".."+bytes.fromhex("1001")+b".."+bytes.fromhex("080300011001")+b".."+bytes.fromhex("1001")+b".."+bytes.fromhex("0903")
    positions=[]
    for match in re.finditer(pattern,z,re.S):
        a,b,_,x,y=struct.unpack("<11H",match[0])[1::2]
        positions.append((a*8192+x,b*8192+y))
    if len(positions)!=74:raise ValueError("Unexpected world position scripts")
    return positions

def world_positions(disc):
    return [(round(x*6/8192),round(z*6/8192)) for x,z in world_coordinates(disc)]

def vram(z,offset=0):
    y=np.zeros((512,1024),"<u2")
    while offset+12<=len(z):
        length,x,v,w,h=struct.unpack_from("<I4H",z,offset)
        if length!=12+2*w*h:break
        if not h or not w:
            offset+=length
            continue
        if x+w>1024 or v+h>512:raise ValueError("Texture outside PlayStation VRAM")
        y[v:v+h,x:x+w]=np.frombuffer(z,"<u2",w*h,offset+12).reshape(h,w)
        offset+=length
    return y

def decode(pixels):
    rgb=np.stack([((pixels>>i)&31)*255//31 for i in (0,5,10)],axis=2).astype("u1")
    return Image.fromarray(rgb)

def overworld(disc):
    if sys.platform=="ps3":
        from pe_image import overworld as render
        return render(disc)
    z=unpack(disc.read("WORLD/WM0.TXZ"))
    offset=struct.unpack_from("<I",z,12)[0]+4+2048
    y=vram(z,offset)
    raw=y[256:424,704:758].view("u1")
    px=np.stack([raw&15,raw>>4],axis=2).reshape(168,216)
    # CLUT 0x7a8f, tpage 0x1b, as selected by the US world overlay.
    return decode(y[490,240:256][px])

def visible(param,state,layers):
    group=param&63
    if not group:return True
    return state in (0,1) if layers is None else bool(state&layers.get(group,0))

def scenery(data,layers):
    """PS1 layer 2, the distant scenery behind the walkable field.

    Texture-page commands end a run of sprites in the PS1 ordering
    table. Split each 32-pixel sprite into four ordinary tiles to share
    depth, palette and transparency handling. Use the resting scroll
    position so a sky cannot change the field's camera or marker bounds.
    """
    a,b,c,e=struct.unpack_from("<4I",data)
    if len(data)-e<10:return
    section=count=start=0
    pos=16
    while pos<a and section<=2:
        tag=struct.unpack_from("<H",data,pos)[0]
        if tag==0x7fff:
            section+=1
            pos+=2
            continue
        _,index,size=struct.unpack_from("<3H",data,pos)
        pos+=6
        if section!=2:continue
        if tag!=0x7ffe:
            count+=size
            continue
        if b+2*index>=c or e+10*count>len(data):
            raise ValueError("Invalid field backdrop")
        page=struct.unpack_from("<H",data,b+2*index)[0]
        for i in range(start,count):
            x,y,u,v,pal,param,state=struct.unpack_from("<hhBBHBB",data,e+10*i)
            if not visible(param,state,layers):continue
            for dy in (0,16):
                for dx in (0,16):
                    yield x+dx,y+dy,u+dx,v+dy,pal,page,bool(param&0x80)
        start=count

def tiles(data,layers=None):
    a,b,c,e=struct.unpack_from("<4I",data)
    if not 16<=a<=b<=c<=e<=len(data):raise ValueError("Invalid background sprites")
    ends=[]
    pos=16
    while pos<a:
        tag=struct.unpack_from("<H",data,pos)[0]
        if tag==0x7fff:break
        if tag==0x7ffe:ends.append(sum(struct.unpack_from("<2H",data,pos-4)))
        pos+=6
    tex=list(struct.unpack_from(f"<{(c-b)//2}H",data,b))
    part=0
    for i,(x,y,u,v,pal) in enumerate(struct.iter_unpack("<hhBBH",data[a:b])):
        if part+1<min(len(ends),len(tex)) and i>=ends[part]:part+=1
        if tex and abs(x)<4096 and abs(y)<4096:
            yield x,y,u,v,pal,tex[part],False
    # Preserve the static foreground, using the first state for animated tiles.
    extra=struct.iter_unpack("<hhBBHHHBB",data[c:e])
    for x,y,u,v,pal,page,depth,param,state in sorted(extra,key=lambda v:-v[6]):
        if abs(x)<4096 and abs(y)<4096 and visible(param,state,layers):
            yield x,y,u,v,pal,page,bool(param&0x80)

def blend(back,front,mode):
    """PS1 5-bit blending for a semi-transparent field sprite."""
    # In a translucent primitive the CLUT entries still decide which
    # individual texels are blended. Other nonzero entries stay opaque.
    b=back.astype(np.int16)
    f=front.view(np.int16)
    out=np.zeros_like(front)
    for shift in (0,5,10):
        bg,fg=(b>>shift)&31,(f>>shift)&31
        if mode==0:channel=(bg+fg)>>1
        elif mode==1:channel=np.minimum(bg+fg,31)
        elif mode==2:channel=np.maximum(bg-fg,0)
        else:channel=np.minimum(bg+(fg>>2),31)
        out|=channel.astype(np.uint16)<<shift
    return np.where(front&0x8000,out,front)

def paint(grid,canvas,ops,xmin,ymin):
    h,w=canvas.shape
    x,y,u,v,pal,tpage,semi=np.asarray(ops,dtype=np.int32).T
    if np.any(((tpage>>7)&3)==3):raise ValueError("Unknown PS1 texture depth")
    # Each batch shares its pixel depth. Gather from each GPU page, then
    # composite only nontransparent destinations in layer order.
    result=np.empty((len(x),16,16),"<u2")
    for depth in range(3):
        mask=((tpage>>7)&3)==depth
        if not np.any(mask):continue
        src=tpage[mask,None,None]
        clut=pal[mask,None,None]
        col=u[mask,None,None]+np.arange(16,dtype=np.int32)[None,None,:]
        row=v[mask,None,None]+np.arange(16,dtype=np.int32)[None,:,None]
        px=grid[(((src&16)<<4)+row)%512,((src&15)*64+(col>>(2-depth)))%1024]
        if depth==2:result[mask]=px
        else:
            bits=4<<depth
            ids=(px>>((col&((4>>depth)-1))*bits))&((1<<bits)-1)
            values=grid[(clut>>6)&511,((clut&63)*16+ids)%1024]
            # A completely unused tile at the end of some PS1 pages
            # has a bright green entry zero. Keep the floor beneath it.
            empty=(ids==0).all(axis=(1,2)) & ((values[:,0,0]&0x7fff)==0x03e0)
            values[empty]=0
            result[mask]=values
    for i,(dx,dy,*_) in enumerate(ops):
        sx,sy=dx-xmin,dy-ymin
        if not (0<=sx<=w-16 and 0<=sy<=h-16):continue
        layer=result[i]
        target=canvas[sy:sy+16,sx:sx+16]
        # Keep the source mask. A subtractive layer can produce solid
        # black even where the destination originally had a color.
        pixels=blend(target,layer,(tpage[i]>>5)&3) if semi[i] else layer
        np.copyto(target,pixels,where=layer!=0)
def backdrop(field,grid,canvas,view,ops):
    # A single atlas page covers all camera positions. Sweep one PSX
    # viewport across the room using the actual scroll and wrap factors
    # for the distant layer. The main floor and its markers never move.
    xs,ys,*_=zip(*ops)
    left,top=min(xs),min(ys)
    w,h=max(xs)-left+16,max(ys)-top+16
    if w*h>5000000:raise ValueError("Unexpected backdrop in "+field.name)
    far=np.zeros((h,w),"<u2")
    paint(grid,far,ops,left,top)
    trigger=field.map.sections[4]
    def axis(i,low,screen):
        first,size=view[i],view[i+2]
        period,phase,factor=[struct.unpack_from("<h",trigger,off+2*i)[0] for off in (24,32,40)]
        pad=min(size,screen)/2
        camera=np.linspace(first+pad,first+size-pad,size)
        coord=first+np.arange(size)+(phase>>4)-np.rint(camera*(1-factor/256)).astype(int)-low
        if period>0:coord%=period
        return coord
    x,y=axis(0,left,320),axis(1,top,240)
    cols,rows=(x>=0)&(x<w),(y>=0)&(y<h)
    canvas[np.ix_(rows,cols)]=far[np.ix_(y[rows],x[cols])]

def background(field):
    if sys.platform=="ps3":
        from pe_image import background as render
        return render(field)
    grid=vram(unpack(field.disc.read("FIELD/"+field.name+".MIM")))
    # Keep the camera frame even when an animated curtain is hidden.
    # Drawing the first tile of every pose would cover both Junon lifts.
    layers=getattr(field,"layers",None)
    data=field.map.sections[2]
    view=bounds(field)
    ops=list(tiles(data,layers))
    if not ops:raise ValueError("No visible background in "+field.name)
    xmin,ymin,w,h=view
    if w*h>5000000:raise ValueError("Unexpected bounds in "+field.name)
    canvas=np.zeros((h,w),"<u2")
    far=list(scenery(data,layers))
    if far:backdrop(field,grid,canvas,view,far)
    paint(grid,canvas,ops,xmin,ymin)
    return decode(canvas),view

def bounds(field):
    xs,ys,*_=zip(*tiles(field.map.sections[2]))
    return min(xs),min(ys),max(xs)-min(xs)+16,max(ys)-min(ys)+16

def project(field,point,bounds):
    x,y,tri,_=point
    verts=[struct.unpack_from("<hhh",field.map.sections[1],4+tri*24+i*8) for i in range(3)]
    p,q,r=verts
    def weight(a,b):return (a[0]-x)*(b[1]-y)-(a[1]-y)*(b[0]-x)
    weights=[weight(q,r),weight(r,p),weight(p,q)]
    z=sum(v[2]*w for v,w in zip(verts,weights))/(sum(weights) or 1)
    m=struct.unpack_from("<10h3iIH",field.map.sections[3])
    u,v,depth=(m[10+j]+sum(m[3*j+i]*val for i,val in enumerate((x,y,z)))/4096 for j in range(3))
    x0,y0,w,h=bounds
    if depth<=0:return -1.,-1.
    return (m[14]*u/depth-x0)/w,(m[14]*v/depth-y0)/h


def thumb(image,colors=256):
    """Nine sectors per background including a 256-color PlayStation CLUT."""
    ratio=min(WIDTH/image.width,HEIGHT/image.height)
    size=tuple(max(1,min(k,round(i*ratio))) for i,k in zip(image.size,(WIDTH,HEIGHT)))
    left,top=(WIDTH-size[0])//2,(HEIGHT-size[1])//2
    if sys.platform=="ps3":
        raw=image.thumbnail(WIDTH,HEIGHT,left,top,size,colors)
    else:
        raw=reduce_page(image,colors,left,top,size)
    if len(raw)!=SECTORS*2048:raise ValueError("Invalid map format")
    def locate(x,y):
        return (left+round(min(1,max(0,x))*(size[0]-1)),top+round(min(1,max(0,y))*(size[1]-1)))
    return raw,locate,(left,top,*size)

def reduce_page(image,colors,left,top,size):
    canvas=Image.new("RGB",(WIDTH,HEIGHT))
    canvas.paste(image.resize(size,Image.Resampling.LANCZOS),(left,top))
    if sys.platform=="emscripten":
        from pe_browser import quantize
        pixels,pal=quantize(canvas,colors)
    else:
        reduced=canvas.quantize(colors,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE)
        pixels=reduced.tobytes()
        pal=np.array(reduced.getpalette(),dtype="<u2").reshape(-1,3)
    pal=pal>>3
    clut=np.array((pal[:,0]|(pal[:,1]<<5)|(pal[:,2]<<10)|0x8000),dtype="<u2")
    return pixels+clut.tobytes().ljust(512,b"\0")

def png(image):
    resized=image.copy()
    resized.thumbnail((640,480),resample=Image.Resampling.LANCZOS)
    f=BytesIO()
    resized.save(f,format="PNG",compress_level=1)
    return "data:image/png;base64,"+base64.b64encode(f.getvalue()).decode("ascii")

def maps(layout,terrain,plan,progress=lambda x:None,*,export=False):
    from engine.rooms import ship_rooms
    from .layout import append_sectors
    from .native import colors
    d=layout.d
    charts={}
    catalog={"format":"planets-echoes/maps/1","hash":plan.seal,"maps":{}}
    def add(key,image,markers,view=None):
        # Original can have hundreds of cameras. A field page uses the
        # first 232 palette entries and carries its own 48-byte camera
        # in the unused tail. The guest reads it only while viewing it.
        stream=bool(view and layout.expanded)
        raw,point,fit=thumb(image,232 if stream else 256)
        if view:
            m=layout[key].map.sections[3]
            camera=bytes(m[:32])+struct.pack("<5h4Bxx",struct.unpack_from("<h",m,36)[0],*view,*fit)
            if stream:
                if max(raw[:WIDTH*HEIGHT])>=232:raise ValueError("Atlas camera overlaps a color")
                raw=raw[:-48]+camera
                charts["camera",key]=None
            else:charts["camera",key]=camera
        lba,size=append_sectors(d,raw)
        charts[key]=(lba,{k:point(*v) for k,v in markers.items()})
        if export:
            catalog["maps"][str(key)]={"image":png(image),"markers":{
                k:[round(max(0,min(1,axis)),5) for axis in v] for k,v in markers.items()}}
            if view:
                matrix=struct.unpack_from("<10h3iIH",layout[key].map.sections[3])
                catalog["maps"][str(key)]["camera"]=[*matrix[:9],*matrix[10:13],matrix[14],*view]
    positions=world_positions(d)
    wm=overworld(d)
    anchors={}
    for area,r in plan.routes.items():
        x,y=positions[ANCHORS[r.origin]]
        anchors[area]=(x/wm.width,y/wm.height)
    if plan.o["map_tracker"]:
        add("world",wm,anchors)
        if export and plan.race_routes:
            points=catalog["maps"]["world"]["markers"]
            catalog["maps"]["world"]["markers"]={r.origin:points[k] for k,r in plan.routes.items()}
    byroom=defaultdict(list)
    for c in plan.checks:
        if not c.hidden:byroom[c.room].append(c.id)
    if plan.o["map_tracker"] or plan.o["minimap"]:
        rooms=[*terrain.locations,*ship_rooms(plan.o)]
        for j,n in enumerate(rooms):
            field=layout[n]
            im,b=background(field)
            if sys.platform=="ps3":
                if plan.o["palettes"]:im.channels=colors(plan,n)
            elif plan.o["palettes"]:
                channels=im.convert("RGB").split()
                im=Image.merge("RGB",tuple(channels[i] for i in colors(plan,n)))
            if sys.platform!="ps3" and not im.getbbox():raise ValueError(f"Empty map for {n}")
            markers={key:project(field,terrain.markers[key],b) for key in byroom[n]}
            markers["@entry"]=project(field,terrain.points[n][1:],b)
            if any(not (0<=x<=1 and 0<=y<=1) for x,y in markers.values()):
                raise ValueError(f"Unprojectable marker on {n}")
            add(n,im,markers,b)
            progress((j+1)/len(rooms))
    return charts,catalog
