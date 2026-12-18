"""Reject broken field bindings or stranded regions before packaging a CD.

The audit deliberately does not count the emergency return as a regular
path. It inspects the actual local exits and walks the retained triangle
adjacency in both directions, independently of the reward solver.
"""
import struct
from collections import defaultdict
from engine.data import AREAS
from engine.goals import GOALS
from engine.quality import verify
from . import menus, paths, state as st
from .vm import jump, setb, bit

def closure(start,edges):
    seen={start}
    fringe=[start]
    while fringe:
        for other in edges[fringe.pop()]:
            if other in seen:continue
            seen.add(other)
            fringe.append(other)
    return seen

def reversible(start,edges):
    incoming=defaultdict(set)
    for src,adjacent in enumerate(edges):
        for dest in adjacent:incoming[dest].add(src)
    return closure(start,edges)&closure(start,incoming)

def require(ok,room,why):
    if not ok:raise ValueError(f"Field safety check failed in {room}: {why}")

def routed(program,i,n):
    """Follow the actual VM conditional and its forward jump."""
    test=bytes((0x15,0x50,paths.REQUEST,i,0,5,0,0x11))
    pos=program.find(test)
    require(pos>=0,n,"missing exit input")
    ref=pos+len(test)
    seek=ref+struct.unpack_from("<H",program,ref)[0]
    require(program[seek:seek+4]==b"\x33\1\x4a\1",n,"unbound exit input")
    seek+=4
    if program[seek]==0x11:
        seek+=1
        seek+=struct.unpack_from("<H",program,seek)[0]
    return program[seek:]

def check_room(t,n):
    mesh=t.meshes[n]
    field=mesh.field
    room,x,y,tri,face=t.points[n]
    require(n==room and mesh.visible((x,y,tri,face)) and mesh.area[tri],n,"invalid spawn")
    both=reversible(tri,mesh.adj)
    def floor(x,y,i):
        require(i in both and mesh.area[i] and mesh.visible((x,y,i,0)),n,"unreachable floor")
    points=set()
    for j,(kind,pt) in enumerate(t.actors[n].items()):
        u,v,i,_=pt
        floor(u,v,i)
        require((u,v) not in points,n,"overlapping interactions")
        points.add((u,v))
        require(field.scripts[j+10,1]==setb(5,239,j+1)+b"\0",n,"missing talk command")
    program=field.scripts[0,0]
    data=field.map.sections[4]
    exits=set()
    rows=t.doors[n]
    require(0<len(rows)<=12,n,"missing or excess exits")
    require(all(struct.unpack_from("<H",data,56+24*j+18)[0]==0x7fff for j in range(12)),n,"retired gateway")
    for j,(target,point,radius) in enumerate(rows):
        u,v,z,i=point
        floor(u,v,i)
        require((u,v,z) not in exits,n,"overlapping exits")
        exits.add((u,v,z))
        require(struct.unpack_from("<HH",data,56+24*j+20)==(radius,0x4550) and
                0<radius<=1024,n,"door mask")
        require(struct.unpack_from("<4i",data,548+16*j)==(u,v,z,2 if target<=0 else 1),n,"missing arrow")
        branch=routed(program,j+1,n)
        if target>0:
            require(target in t.doors and branch.startswith(jump(*t.points[target])),n,"absent exit command")
            require(any(other==n for other,_,_ in t.doors[target]),n,"one-way local passage")
        elif target==0:
            require(jump(45,0,0,0,0) in branch[:96],n,"missing world exit")
        else:
            back=AREAS[t.routes[t.locations[n]].back].entry
            require(branch.startswith(jump(*t.points[back])),n,"missing decoupled passage")
    rescue=setb(3,st.MENU_RETURN,0)+setb(3,st.PENDING,0)+b"\x33\1\x4a\1"+jump(*t.points[72])
    require(rescue in program,n,"no rescue")
    return [target for target,_,_ in rows if target>=0]

def audit(t,p):
    result=verify(p)
    require(set(t.doors)==set(t.locations)|{72,74}==set(t.actors),0,"uncompiled room")
    graph={n:check_room(t,n) for n in t.doors}
    graph[0]=[AREAS[k].entry for k in p.routes]
    require(closure(0,graph)==set(t.locations)|{0},0,"unreachable room")
    require(graph[72]==[74] and graph[74]==[72] and "pilot" in t.actors[72],72,"crew or pilot missing")
    for k in p.routes:
        room=AREAS[k].entry
        require(0 in graph[room],room,"no world return")
        require("contact" in t.actors[menus.contact(k)],room,"missing local contact")
    for g in p.o["goals"]:
        contact=menus.contact(GOALS[g].area)
        require(bit(*st.VALIDATED[g]) in t.meshes[contact].field.scripts[0,0],contact,"missing NPC report")
    require(set(t.markers)==set(p.rewards),0,"missing tracker reference")
    for index,c in enumerate(p.checks):
        at=t.markers[c.id]
        require(at in t.actors[c.room].values(),c.room,"no physical interaction for check")
        require(bit(*st.done(index)) in t.meshes[c.room].field.scripts[0,0],c.room,"missing check command")
    return result | {"fields":len(graph)-1,"checks":len(p.checks),"physical_exits":True,"rescue":True}
