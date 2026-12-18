"""Small PS1 pixel buffers used by the PS3 prayer renderer."""
import struct


class Pixels:
    def __init__(self, w, h, data=None):
        self.shape = h,w
        self.rows = data if data is not None else [[0]*w for _ in range(h)]

    def copy(self):
        return Pixels(*self.shape[::-1],[row[:] for row in self.rows])

    def __getitem__(self, key):
        y,x = key
        if isinstance(y,int):
            return self.rows[y][x]
        rows = [r[x] for r in self.rows[y]]
        return Pixels(len(rows[0]) if rows else 0,len(rows),rows)

    def __setitem__(self, key, value):
        y,x = key
        if isinstance(value,int) and isinstance(x,slice):
            value = [value]*len(self.rows[y][x])
        self.rows[y][x] = value

    def tobytes(self):
        return b"".join(struct.pack(f"<{len(row)}H",*row) for row in self.rows)


def texture(src,palette=0):
    tag,mode,size=struct.unpack_from("<III",src)
    if tag!=16 or mode not in (8,9):
        raise ValueError("Unknown TIM")
    count=16 if mode==8 else 256
    clut=struct.unpack_from(f"<{count}H",src,20+2*count*palette)
    pos=8+size
    w,h=struct.unpack_from("<HH",src,pos+8)
    data=src[pos+12:pos+12+2*w*h]
    if len(data)!=2*w*h:
        raise ValueError("Truncated TIM")
    if mode==8:
        values=[clut[i] for v in data for i in (v&15,v>>4)]
    else:
        values=[clut[i] for i in data]
    width=len(values)//h
    return Pixels(width,h,[values[i:i+width] for i in range(0,len(values),width)])


def paint(image,x,y,stamp):
    h,w=stamp.shape
    if x<0 or y<0 or x+w>image.shape[1] or y+h>image.shape[0]:
        raise ValueError("Cut-in exceeds the native display")
    for i,row in enumerate(stamp.rows):
        target=image.rows[y+i]
        for j,c in enumerate(row):
            if c:
                target[x+j]=c


def expressions(d,face):
    from psx.compress import unpack
    data=unpack(d.read("FIELD/FIELD.TDB"))
    size,n,npal,images,palettes=struct.unpack_from("<IHHII",data)
    if size!=len(data) or face>=npal or 8*face+5>=n:
        raise ValueError("Invalid TDB")
    palette=[tuple((c>>k&31)*8 for k in (0,5,10))
             for c in struct.unpack_from("<16H",data,palettes+32*face)]
    return [[palette[i] for v in data[images+idx*512:images+(idx+1)*512] for i in (v&15,v>>4)]
            for idx in (8*face,8*face+5)]


def zack(d):
    from psx.layout import Layout
    from psx.models import Source, u32
    asset=Source(Layout(d),786)
    model=asset.models[2]
    h=model.body[4*model.header[23]+64:4*model.header[23]+96]
    if (model.meta[0],h[1],h[2])!=(9,3,115):
        raise ValueError("Unknown ZTRUCK model")
    data=asset.data
    off=u32(h,24)&0x7fffffff
    pos,tex,flags,control=struct.unpack_from("<4H",h,14)
    pos+=off
    points=[((31*x+7*y)//133+45,z*24//100+85,31*y-7*x)
            for x,y,z,_ in struct.iter_unpack("<4h",data[off+4:off+4+8*h[2]])]
    uv=list(struct.iter_unpack("BB",data[off+tex:off+tex+2*h[3]]))
    eyes=expressions(d,model.meta[0])
    screen=[(47+y//3,75+y//3,110+y//3) for y in range(96) for _ in range(96)]
    depth=[-1000000]*len(screen)

    def triangle(verts,rgb,coords,expr):
        x,y,z=zip(*verts)
        for py in range(max(0,min(y)),min(96,max(y)+1)):
            for px in range(max(0,min(x)),min(96,max(x)+1)):
                weights=[(px-x[i])*(y[j]-y[i])-(py-y[i])*(x[j]-x[i]) for i,j in ((1,2),(2,0),(0,1))]
                area=sum(weights)
                if area<0:
                    area=-area
                    weights=[-k for k in weights]
                if not area or min(weights)<0:
                    continue
                def interp(v):
                    return sum(a*b for a,b in zip(weights,v))//area
                at=py*96+px
                dist=interp(z)
                if dist<=depth[at]:
                    continue
                color=tuple(interp(v) for v in zip(*rgb))
                if max(color)<=24:
                    light=min(26,max(0,(z[1]-z[0])//180))
                    color=tuple(c+k+light for c,k in zip(color,(4,8,17)))
                if coords:
                    u,v=(interp(values)&31 for values in zip(*coords))
                    sample=eyes[expr][v*32+u]
                    if any(sample):
                        color=sample
                screen[at]=color
                depth[at]=dist

    textured=0
    for typ,count in enumerate(h[4:12]):
        n=(4,3,4,3,3,4,3,4)[typ]
        for _ in range(count):
            verts=[points[i] for i in data[pos:pos+n]]
            pos+=4
            nc=1 if typ in (2,3,4,5) else n
            rgb=[data[pos+4*i:pos+4*i+3] for i in range(nc)]*(n//nc)
            pos+=nc*4
            coords=None
            kind=0
            if typ<4:
                coords=[uv[i] for i in data[pos:pos+n]]
                pos+=4
                idx=data[off+control+textured]
                kind=data[off+flags+idx*4]&63
                textured+=1
            for i in range(n-2):
                triangle(verts[i:i+3],rgb[i:i+3],coords[i:i+3] if coords else None,kind)
    if pos!=off+flags:
        raise ValueError("Unexpected Zack polygon stride")
    result=Pixels(48,48)
    for y in range(48):
        for x in range(48):
            at=y*192+2*x
            r,g,b=(sum(c)//32 for c in zip(*(screen[at+j] for j in (0,1,96,97))))
            result[y,x]=r|(g<<5)|(b<<10)
    return result
