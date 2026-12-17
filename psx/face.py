"""Render the head from the player's ZTRUCK character bank.
Vertex colours and expression maps use the same BSX/TDB layout as the field.
The retail menu has no portrait for this character.
"""
import struct
import numpy as np
from .compress import unpack
from .layout import Layout
from .models import Source,u32

def expressions(d,face):
    data=unpack(d.read("FIELD/FIELD.TDB"))
    size,n,npal,images,palettes=struct.unpack_from("<IHHII",data)
    if size!=len(data) or face>=npal:raise ValueError("Missing face")
    palette=np.frombuffer(data,"<u2",16,palettes+32*face)
    result=[]
    for idx in (8*face,8*face+5):
        if idx>=n:raise ValueError("Missing TDB texture")
        packed=np.frombuffer(data,"u1",512,images+idx*512)
        index=np.stack((packed&15,packed>>4),axis=1).reshape(32,32)
        colors=palette[index]
        result.append(np.stack([(colors>>j&31)*8 for j in (0,5,10)],axis=2))
    return result

def zack(d):
    asset=Source(Layout(d),786)
    model=asset.models[2]
    h=model.body[4*model.header[23]+64:4*model.header[23]+96]
    if (model.meta[0],h[1],h[2])!=(9,3,115):
        raise ValueError("Unknown ZTRUCK model")
    data=asset.data
    off=u32(h,24)&0x7fffffff
    p,tex,flags,control=struct.unpack_from("<4H",h,14)
    p+=off
    raw=np.frombuffer(data,"<i2",4*h[2],off+4).reshape(-1,4).astype(np.int64)
    uv=np.frombuffer(data,"u1",2*h[3],off+tex).reshape(-1,2).astype(np.int64)
    eyes=expressions(d,model.meta[0])
    x,y,z=raw.T[:3]
    # Render an orthographic three-quarter view at double resolution.
    points=np.stack(((31*x+7*y)//133+45,z*24//100+85,31*y-7*x),axis=1)
    screen=np.full((96,96,3),[47,75,110],dtype=np.int64)
    screen+=np.arange(96)[:,None,None]//3
    depth=np.full((96,96),-1000000,dtype=np.int64)
    def triangle(verts,rgb,texcoords,expr):
        x,y,d=verts.T
        x0,y0=max(x.min(),0),max(y.min(),0)
        x1,y1=min(x.max()+1,96),min(y.max()+1,96)
        if x0>=x1 or y0>=y1:return
        yy,xx=np.mgrid[y0:y1,x0:x1]
        def edge(i,j):
            return (xx-x[i])*(y[j]-y[i])-(yy-y[i])*(x[j]-x[i])
        a,b,c=edge(1,2),edge(2,0),edge(0,1)
        size=int((a+b+c)[0,0])
        if not size:return
        w=np.stack([a,b,c],axis=2)
        if size<0:size=-size;w=-w
        z=w@d//size
        buf=depth[y0:y1,x0:x1]
        valid=(w.min(2)>=0)&(z>buf)
        color=w@rgb//size
        dark=(color.max(2)<=24)
        if dark.any():
            # Side lighting separates Zack's black hair from the deep blue frame.
            light=np.maximum(0,(-verts[0,2]+verts[1,2])//180)
            color[dark]+=np.array([4,8,17])+min(light,26)
        if texcoords is not None:
            uv=w@texcoords//size
            tex=eyes[expr][uv[:,:,1]&31,uv[:,:,0]&31]
            color=np.where((tex.sum(2)>0)[:,:,None],tex,color)
        screen[y0:y1,x0:x1][valid]=color[valid]
        buf[valid]=z[valid]
    textured=0
    for typ,count in enumerate(h[4:12]):
        n=(4,3,4,3,3,4,3,4)[typ]
        for _ in range(count):
            indexes=list(data[p:p+n])
            p+=4
            nc=1 if typ in (2,3,4,5) else n
            rgb=np.frombuffer(data,"u1",nc*4,p).reshape(-1,4)[:,:3].astype(np.int64)
            if nc==1:rgb=np.tile(rgb,(n,1))
            p+=nc*4
            coords=None
            kind=0
            if typ<4:
                coords=uv[list(data[p:p+n])]
                p+=4
                idx=data[off+control+textured]
                kind=data[off+flags+idx*4]&63
                textured+=1
            for seq in ([[0,1,2],[1,2,3]] if n==4 else [[0,1,2]]):
                triangle(points[indexes][seq],rgb[seq],coords[seq] if coords is not None else None,kind)
    if p!=off+flags:raise ValueError("Unexpected Zack polygon stride")
    rgb=screen.reshape(48,2,48,2,3).sum((1,3))//32
    return (rgb[:,:,0]|(rgb[:,:,1]<<5)|(rgb[:,:,2]<<10)).astype("<u2")
