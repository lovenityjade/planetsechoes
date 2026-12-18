"""Walking connections between the retained US fields.

Door arrows use retail field primitives and foreground projections. Their
captions live in disabled gateway records. The field VM takes a transition
only at the marked place, so even two doors with the same destination
cannot trap a player in a map-load loop.
"""
import math
import struct
from engine.data import AREAS
from engine.rooms import TITLES,entry,neighbors,title,original,ship_rooms
from .passages import BACK,CLIMB,PANEL,OUTDOORS
from . import atlas, state as st, travel
from .ff7.ff7text import encode
from .terrain import gates,dist
from .vm import jump,setb

REQUEST=237

def links(p,room,key):
    ship=ship_rooms(p.o)
    if room in ship:
        return [n for n in ship if n!=74] if room==74 else [74]
    targets=neighbors(key,p.o)[room]
    if room==entry(key,p.o):
        targets=[0]+targets
        if p.routes[key].back not in ("Highwind",key):targets.append(BACK)
    elif original(p.o) and room in OUTDOORS:targets=[0]+targets
    return targets

def locations(mesh,start,actors,targets):
    """Prefer the retained doorways, sliding arrows onto walkable floor.
    The player can approach from either direction with no forced transition.
    """
    field=mesh.field
    scale=field.ev.scale
    tris=mesh.components[start[2]]
    usable=sorted(mesh.view&tris or tris)
    points=[(*mesh.centers[k],k) for k in usable if mesh.area[k]]
    if len(points)<2*(len(targets)+len(actors)+1):
        # The gondola and a few ledges have only one visible triangle.
        for k in usable:
            if not mesh.area[k]:continue
            xyz=mesh.centers[k]
            for v in mesh.polys[k]:
                p=tuple(round((x+2*y)/3) for x,y in zip(xyz,v))
                if mesh.visible((*p[:2],k,0)):points.append((*p,k))
    def screen(q):
        x,y=atlas.project(field,q,mesh.bounds)
        return x*mesh.bounds[2],y*mesh.bounds[3]
    projected=[screen(start),*(screen(a) for a in actors)]
    view={p:screen((*p[:2],p[3],0)) for p in points}
    doors={}
    for i,dest,_ in gates(field):
        a,b,c,u,v,w=struct.unpack_from("<6h",field.map.sections[4],56+24*i)
        if dest<65:dest=0
        if field.name=="FSHIP_4" and targets==[72]:dest=72
        doors.setdefault(dest,[]).append(((a+u)//2,(b+v)//2,(c+w)//2))
    used=[]
    radius=max(65,min(580,round(scale*.39)))
    # Place real exits first so a synthetic link cannot steal their spot.
    chosen={}
    for dest in sorted(targets,key=lambda n:n not in doors):
        def score(q):
            sx,sy=view[q]
            gap=min(math.hypot(sx-x,sy-y) for x,y in projected)
            separate=min([math.dist(p[:3],q[:3])/scale for p in used],default=1)
            old=min([math.dist(q[:3],g) for g in doors.get(dest,())],default=0)
            d=dist(q,start)/scale
            room=min(math.sqrt(mesh.area[q[3]])/scale,.4)
            return (min(1,gap/32)*2+min(1,separate/.78)*2+min(1,d/.58)
                    +room*.6-len(mesh.adj[q[3]])*.08-old/scale*(1.3 if dest in doors else 0)
                    -max(0,d-2.4)*.64)
        # In COSMO the original entrance sits behind the campfire. Its
        # two narrow triangles admit the mesh search but repel the player.
        # Keep the exit on the same side of the fire as the arrival.
        if field.name=="FSHIP_4" and len(targets)>1:
            # Use the position inside each retail doorway. The bridge
            # uses a field script instead of a physical gateway line.
            anchor={72:46,66:29,73:17,76:12}[dest]
            q=next(p for p in points if p[3]==anchor)
        elif field.name=="COSMO" and dest in (525,541):
            q=next(p for p in points if p[3]=={525:232,541:137}[dest])
        else:q=max(points,key=score)
        chosen[dest]=q
        used.append(q)
        projected.append(view[q])
        points=[v for v in points if v[:2]!=q[:2]]
    return [(n,chosen[n],radius) for n in targets]

def install(mesh,start,actors,targets,options=None):
    rows=locations(mesh,start,actors,targets)
    data=bytearray(mesh.field.map.sections[4])
    # No vanilla arrow should point toward a retired story event.
    data[536:]=bytes(204)
    for i in range(12):
        struct.pack_into("<18sH4x",data,56+i*24,b"",0x7fff)
    for i,(n,(x,y,z,tri),radius) in enumerate(rows):
        label=title(n,options) if options else TITLES[n]
        name=encode("☐ "+label,True,False)
        if len(name)>18:raise ValueError("Door label too long "+label)
        struct.pack_into("<18s3H",data,56+24*i,name,0x7fff,radius,0x4550)
        struct.pack_into("<4i",data,548+16*i,x,y,z,2 if n<=0 else 1)
    mesh.field.map.sections[4]=data
    return rows

def listen(s,targets):
    for i,n in enumerate(targets,1):
        with s.when(5,REQUEST,0,i):s.goto("exit/"+str(i))

def follow(s,t,p,room,key,targets):
    def guard(destination):
        # A locked crossing must return control on the current floor.
        # Checking only after the jump strands a walker at the far exit.
        from .actions import gate
        route=p.routes[destination]
        if not route.shortcut:gate(s,route.needs,"resume")
    floor=t.floors.get(room)
    for i,n in enumerate(targets,1):
        s.label("exit/"+str(i)).emit(0x33,1,0x4a,1)
        if n==0:s.goto("home")
        elif n==PANEL:
            from .menus import pages
            options=[(title(v,p.o),"floor/"+str(v)) for v in links(p,room,key)]
            pages(s,"levels","Choose floor",options,"resume")
            for dest,end in floor.panels.items():
                x,y,_,tri=end.point
                s.label("floor/"+str(dest)).emit(jump(dest,x,y,tri,end.facing)).goto("resume")
        elif n==room:s.emit(CLIMB).goto("resume")
        elif n==BACK:
            destination=p.routes[key].back
            guard(destination)
            s.emit(jump(*t.points[entry(destination,p.o)])).goto("resume")
        elif n>0 and floor:
            if t.locations[n]!=key:guard(t.locations[n])
            portal=floor.rows[i-1]
            if portal.hidden:s.emit(CLIMB)
            s.emit(jump(*portal.arrival())).goto("resume")
        else:s.emit(jump(*t.points[n])).goto("resume")
    if key is None:return
    s.label("home").emit(0x33,1,0x4a,1)
    # Preserve the party's mode of travel. A direct approach returns to
    # the airship at its exact position. Walking in uses the US WM exit.
    wm=t.foot_exit(room,key)
    if wm:
        with s.test(st.OPTION["airborne"]):
            with s.when(13,253,0,0):s.emit(jump(wm,0,0,0,0))
    s.emit(travel.board()).goto("resume")
