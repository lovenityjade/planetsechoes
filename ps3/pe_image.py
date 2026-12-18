"""Render native PS1 assets in the PS3 writer with a bounded RGB working set."""
from pathlib import Path
import struct

import _peimage
from psx.compress import unpack


def title(src, logo=None):
    if logo is None:
        logo = Path(__file__).with_name("logo.rgb").read_bytes()
    palette = [src[20+2*i:22+2*i] for i in range(256)]
    sword = b''.join(palette[i] for i in src[544:544+150*150])
    pixels = _peimage.indexed(sword, 150, 150, 200, 200, 105, 104, 86, 86,
                              256, 0, 1, 2, logo)
    return src[:20] + pixels[-512:] + struct.pack("<I4H",40012,0,0,100,200) + pixels[:-512]


def vram(data, at=0):
    grid = bytearray(512*1024*2)
    while at+12 <= len(data):
        size, x, y, w, h = struct.unpack_from("<I4H", data, at)
        if size != 12+2*w*h:
            break
        if w and h:
            if x+w > 1024 or y+h > 512 or at+size > len(data):
                raise ValueError("Invalid texture bounds")
            for i in range(h):
                a = 2*((y+i)*1024+x)
                b = at+12+i*2*w
                grid[a:a+2*w] = data[b:b+2*w]
        at += size
    return grid


class Page:
    def __init__(self, width, height):
        if width <= 0 or height <= 0 or width * height > 5000000 or max(width,height)>65534:
            raise ValueError("Invalid PSX page size")
        self.size = self.width, self.height = width, height
        self.channels = (0,1,2)
        self.data = bytearray(width*height*2)

    def paint(self, grid, ops, x0, y0):
        packed = bytearray(14*len(ops))
        for n,(x,y,u,v,pal,page,semi) in enumerate(ops):
            struct.pack_into("<7H",packed,n*14,x-x0,y-y0,u,v,pal,page,semi)
        _peimage.paint(grid,self.data,self.width,self.height,packed)

    def thumbnail(self, width,height,left,top,size,colors):
        return _peimage.indexed(self.data,*self.size,width,height,left,top,*size,colors,*self.channels)


def overworld(disc):
    data = unpack(disc.read("WORLD/WM0.TXZ"))
    grid = vram(data, struct.unpack_from("<I",data,12)[0]+2052)
    page = Page(216,168)
    clut = 2*(490*1024+240)
    palette = [grid[clut+2*i:clut+2*i+2] for i in range(16)]
    pairs = [palette[i&15]+palette[i>>4] for i in range(256)]
    for y in range(168):
        row = 2*((y+256)*1024+704)
        page.data[y*432:(y+1)*432] = b''.join(pairs[i] for i in grid[row:row+108])
    return page


def background(field):
    from psx.atlas import bounds, tiles, scenery
    grid = vram(unpack(field.disc.read("FIELD/"+field.name+".MIM")))
    data = field.map.sections[2]
    layers = getattr(field,"layers",None)
    view = bounds(field)
    x0,y0,w,h = view
    page = Page(w,h)
    distant = list(scenery(data,layers))
    if distant:
        xs,ys,*_ = zip(*distant)
        left,top = min(xs),min(ys)
        far = Page(max(xs)-left+16,max(ys)-top+16)
        far.paint(grid,distant,left,top)
        def axis(i,low,screen,bound):
            first,size = view[i],view[i+2]
            period,phase,factor = [struct.unpack_from("<h",field.map.sections[4],off+2*i)[0]
                                   for off in (24,32,40)]
            pad = min(size,screen)/2
            step = (size-2*pad)/(size-1)
            values = bytearray(2*size)
            for j in range(size):
                camera = first+size-pad if j==size-1 else j*step+(first+pad)
                coord = first+j+(phase>>4)-round(camera*(1-factor/256))-low
                if period>0:
                    coord %= period
                struct.pack_into("<H",values,2*j,coord if 0<=coord<bound else 65535)
            return values
        _peimage.backdrop(far.data,page.data,*far.size,axis(0,left,320,far.width),axis(1,top,240,far.height))
    ops = list(tiles(data,layers))
    if not ops:
        raise ValueError("No visible background")
    page.paint(grid,ops,x0,y0)
    return page,view
