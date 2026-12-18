"""Walking connections between the retained US fields.

Door arrows use retail field primitives and foreground projections. Their
captions live in disabled gateway records. The field VM takes a transition
only at the marked place, so even two doors with the same destination
cannot trap a player in a map-load loop.
"""
import math
import struct
from engine.data import AREAS
from . import atlas, state as st, travel
from .ff7.ff7text import encode
from .terrain import gates,dist
from .vm import jump,setb

# Each room after the first has the indicated parent, by room index.
# Dungeons use successive passages by default. Towns branch from the
# square. Explicit branches replace doors whose cutscenes were retired.
PARENTS={
    "farm":(0,0),"mine":(0,1,2),"fort":(0,1,2),"junon":(0,1,0,3),
    "gelnika":(0,1,1),"islands":(0,1,2,3,4),"slums":(0,0,0),
    "reactor":(0,1,1),"church":(0,1,0,3),"market":(0,0,1,3),
    "tower":(0,1,2,3,4),"highway":(0,1),"corel":(0,0,2,3),
    "prison":(0,0,1),"saucer":(0,0,1,0,0),"gongaga":(0,1,1),
    "cosmo":(0,1,1),"nibel":(0,0,0,3),"mount":(0,1,2),"rocket":(0,1,2),
    "wutai":(0,0,0),"pagoda":(0,1),"dachao":(0,1,1),"temple":(0,1,2,3),
    "mideel":(0,1,1),"bone":(0,1),"capital":(0,0,2,0),"glacier":(0,1,1),
    "weapons":(0,0,0),"crater":(0,1,2,2,4),
}
TITLES={room:title for area in AREAS.values() for room,title in area.rooms}
TITLES.update({431:"Priscilla's",72:"Bridge",74:"Crew quarters",0:"World map",-1:"Passage"})
REQUEST=237

def neighbors(key):
    a=AREAS[key]
    ids=[i for i,_ in a.rooms]
    graph={n:[] for n in ids}
    parents=PARENTS.get(key,[0]*(len(ids)-1) if a.shop is not None else range(len(ids)-1))
    for i,j in enumerate(parents,1):
        assert j<i
        graph[ids[i]].append(ids[j])
        graph[ids[j]].append(ids[i])
    if len(parents)!=len(ids)-1:raise ValueError("Missing walk connection in "+key)
    return graph

def links(p,room,key):
    if room==72:return [74]
    if room==74:return [72]
    targets=neighbors(key)[room]
    if room==AREAS[key].entry:
        targets=[0]+targets
        if p.routes[key].back not in ("Highwind",key):targets.append(-1)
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
        if field.name=="FSHIP_4":dest=72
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
        if field.name=="COSMO" and dest in (525,541):
            q=next(p for p in points if p[3]=={525:232,541:137}[dest])
        else:q=max(points,key=score)
        chosen[dest]=q
        used.append(q)
        projected.append(view[q])
        points=[v for v in points if v[:2]!=q[:2]]
    return [(n,chosen[n],radius) for n in targets]

def install(mesh,start,actors,targets):
    rows=locations(mesh,start,actors,targets)
    data=bytearray(mesh.field.map.sections[4])
    # No vanilla arrow should point toward a retired story event.
    data[536:]=bytes(204)
    for i in range(12):
        struct.pack_into("<18sH4x",data,56+i*24,b"",0x7fff)
    for i,(n,(x,y,z,tri),radius) in enumerate(rows):
        name=encode("☐ "+TITLES[n],True,False)
        if len(name)>18:raise ValueError("Door label too long "+TITLES[n])
        struct.pack_into("<18s3H",data,56+24*i,name,0x7fff,radius,0x4550)
        struct.pack_into("<4i",data,548+16*i,x,y,z,2 if n<=0 else 1)
    mesh.field.map.sections[4]=data
    return rows

def listen(s,targets):
    for i,n in enumerate(targets,1):
        with s.when(5,REQUEST,0,i):s.goto("exit/"+str(n))

def follow(s,t,p,room,key,targets):
    for n in targets:
        s.label("exit/"+str(n)).emit(0x33,1,0x4a,1)
        if n==0:s.goto("home")
        else:
            dest=n if n>0 else AREAS[p.routes[key].back].entry
            s.emit(jump(*t.points[dest])).goto("resume")
    if key is None:return
    s.label("home").emit(0x33,1,0x4a,1)
    # Preserve the party's mode of travel. A direct approach returns to
    # the airship at its exact position. Walking in uses the US WM exit.
    wm=t.foot.get(p.routes[key].origin)
    if wm:
        with s.test(st.OPTION["airborne"]):
            with s.when(13,253,0,0):s.emit(jump(wm,0,0,0,0))
    s.emit(travel.board()).goto("resume")
