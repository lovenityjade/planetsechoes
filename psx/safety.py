"""Reject broken field bindings or stranded regions before packaging a CD.

The audit deliberately does not count the emergency return as a regular
path. It inspects the actual local exits and walks the retained triangle
adjacency in both directions, independently of the reward solver.
"""
import struct
from collections import defaultdict
from engine.data import AREAS
from engine.goals import GOALS
from engine.rooms import borders,ship_rooms
from engine.quality import verify
from . import menus, paths, state as st
from .vm import jump, setb, setw, bit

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

def floors(t,n,tri):
    """Check the actual PS1 pages and add only completed field movements.

    Intermediate jump frames never grant control. The only walkmesh edge
    added for a sequence is the one from its first to its last triangle.
    """
    from .passages import HEADER,ACTION,MAGIC,CLIMB,root,arrivals
    from .ladder import CLIMBERS
    area=t.floors[n]
    mesh=area.mesh
    field=mesh.field
    extra=memoryview(field.map.sections[4])[740:]
    require(len(extra)>=HEADER.size,n,"missing page directory")
    sig,count,current=HEADER.unpack_from(extra)
    require(sig==MAGIC and count==len(mesh.centers),n,"page header")
    offsets=struct.unpack_from(f"<{count}H",extra,HEADER.size)
    require(current==offsets[tri],n,"wrong initial page")
    pages=area.pages()
    graph=[adj.copy() for adj in mesh.adj]
    for i,at in enumerate(offsets):
        require(at==offsets[root(mesh,i)] and at%4==0 and at+4<=len(extra),n,"page offset")
    def check_point(q):
        x,y,z,k=q
        require(k in mesh.view and mesh.area[k] and mesh.visible((x,y,k,0)),n,"invisible landing")
    seen=set()
    require(len(area.rows)==len(t.doors[n]),n,"wrong number of exits")
    require(arrivals(area.rows,paths.REQUEST) in field.scripts[0,0],n,"missing entrance climb")
    for group,rows in pages.items():
        off=offsets[group]
        first,size,_=struct.unpack_from("<BBH",extra,off)
        require(first==rows[0].index-1 and size==len(rows) and 1<=size<=12,n,"invalid floor index")
        for j,p in enumerate(rows):
            index=first+j+1
            require(index not in seen and index==p.index,n,"overlapping floor indices")
            seen.add(index)
            require(t.doors[n][index-1]==(p.target,p.point,p.radius),n,"invalid physical exit")
            pos=off+4+ACTION.size*j
            require(extra[pos:pos+ACTION.size]==p.record(),n,"invalid passage record")
            check_point(p.point)
            if not p.motion:continue
            if p.hidden:
                require(p.target!=n and len(p.via)==1 and p.mate.mate is p,n,"invalid ladder transfer")
                x,y,z,k=p.hidden
                require(mesh.area[k] and (x,y,z)==mesh.centers[k],n,"bad ladder endpoint")
            else:require(p.target==n and p.mate.mate is p and p.mate in area.rows,n,"one-way crossing")
            require(routed(field.scripts[0,0],index,n).startswith(CLIMB),n,"missing movement request")
            start=p.point
            for q,facing in p.via:
                if q!=p.hidden:check_point(q)
                if facing is not None:
                    require(abs(q[2]-start[2])>=12,n,"short ladder")
                start=q
            require(start==(p.hidden or p.mate.point),n,"wrong crossing endpoint")
            for hero in [*range(1,10),*([field.ev.numModels] if t.options["sephiroth"] else [])]:
                body=field.scripts.get((hero,4),b"")
                for entering in ((False,True) if p.hidden else (False,)):
                    test=bytes((0x15,0x50,paths.REQUEST,255-index if entering else index,0))
                    k=body.find(test)
                    anim=3 if hero-1 in CLIMBERS else 1
                    require(k>=0 and body[k+7:].startswith(p.move(anim,entering=entering)),
                            n,"missing leader movement")
                    if p.motion=="ladder":
                        meta=field.map.sections[6]
                        require(meta[4+8*(hero-1)+3]>anim,n,"missing climbing clip")
            if not p.hidden:graph[p.point[3]].add(start[3])
    require(len(seen)==len(area.rows),n,"missing floor")
    return graph

def guarded_exit(program,branch,room,route):
    """Read back every access check and its refusal branch from the field VM."""
    if route.shortcut:return branch
    resume=setb(5,239,0)+b"\x33\x00\x4a\x00"+setw(4,st.LAST_ROOM,room)
    for key in route.needs:
        bank,index,b=st.OWN[key]
        test=bytes((0x15,bank<<4,index,b,10))
        require(branch.startswith(test) and len(branch)>=23,room,"missing entrance requirement")
        end=5+struct.unpack_from("<H",branch,5)[0]
        # WINDOW, MESSAGE and a backward jump to the local control loop.
        require(end==23 and branch[7]==0x50 and branch[17]==0x40 and branch[20]==0x13,
                room,"invalid refusal branch")
        target=len(program)-len(branch)+20-struct.unpack_from("<H",branch,21)[0]
        require(target>=0 and program.startswith(resume,target),room,"no control after refused passage")
        branch=branch[end:]
    return branch

def check_room(t,n):
    from .passages import BACK,PANEL,group_for,CLIMB
    mesh=t.meshes[n]
    field=mesh.field
    room,x,y,tri,face=t.points[n]
    require(n==room and mesh.visible((x,y,tri,face)) and mesh.area[tri],n,"invalid spawn")
    area=t.floors.get(n)
    both=reversible(tri,floors(t,n,tri) if area else mesh.adj)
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
    require(0<len(rows)<=(255 if area else 12),n,"missing or excess exits")
    key=t.locations.get(n)
    passage=bool(key and n==t.entry(key) and t.routes[key].back not in ("Highwind",key))
    require(sum(dst==BACK for dst,_,_ in rows)==int(passage),n,"unexpected decoupled exit count")
    require(all(struct.unpack_from("<H",data,56+24*j+18)[0]==0x7fff for j in range(12)),n,"retired gateway")
    for j,(target,point,radius) in enumerate(rows):
        u,v,z,i=point
        floor(u,v,i)
        require((u,v,z) not in exits,n,"overlapping exits")
        exits.add((u,v,z))
        if not area or group_for(mesh,point)==area.main:
            require(j<12 and struct.unpack_from("<HH",data,56+24*j+20)==(radius,0x4550) and
                    0<radius<=1024,n,"door mask")
            require(struct.unpack_from("<4i",data,548+16*j)==(u,v,z,2 if target in (0,-1) else 1),
                    n,"missing arrow")
        branch=routed(program,j+1,n)
        if target==PANEL:
            require(area and area.panels,n,"missing lift")
            for dest,end in area.panels.items():
                a,b,_,q=end.point
                require(jump(dest,a,b,q,end.facing) in branch,n,"missing floor button")
        elif target==n:
            require(area and area.rows[j].motion,n,"unexpected loop")
        elif target>0:
            landing=area.rows[j].arrival() if area else t.points[target]
            if area and t.locations[n]!=t.locations[target]:
                branch=guarded_exit(program,branch,n,t.routes[t.locations[target]])
            motion=CLIMB if area and area.rows[j].hidden else b""
            require(target in t.doors and branch.startswith(motion+jump(*landing)),n,"absent exit command")
            if area:
                mate=area.rows[j].mate
                require(mate in t.floors[target].rows and
                        (mate.mate is area.rows[j] or mate.target==PANEL and n in t.floors[target].panels),
                        n,"unpaired doorway")
            else:require(any(other==n for other,_,_ in t.doors[target]),n,"one-way local passage")
        elif target==0:
            require(jump(45,0,0,0,0) in branch[:96],n,"missing world exit")
        else:
            require(target==BACK and passage,n,"unexpected exit")
            destination=t.routes[key].back
            branch=guarded_exit(program,branch,n,t.routes[destination])
            back=t.entry(destination)
            require(branch.startswith(jump(*t.points[back])),n,"missing decoupled passage")
    rescue=setb(3,st.MENU_RETURN,0)+setb(3,st.PENDING,0)+b"\x33\1\x4a\1"+jump(*t.points[72])
    require(rescue in program,n,"no rescue")
    return [target for target,_,_ in rows if target>=0 and target!=n]+(list(area.panels) if area else [])

def audit(t,p):
    result=verify(p)
    ship=set(ship_rooms(p.o))
    require(set(t.doors)==set(t.locations)|ship==set(t.actors),0,"uncompiled room")
    graph={n:check_room(t,n) for n in t.doors}
    actual={(n,dest) for n,key in t.locations.items() for dest in graph[n]
            if dest and t.locations[dest]!=key}
    expected=set(borders(p.routes,p.o))
    require(actual==expected|{(b,a) for a,b in expected},0,"incorrect inter-area passages")
    # Even with all the optional inter-area doors locked, local exploration
    # must work and every room needs a way back to the world.
    for n,key in t.locations.items():
        graph[n]=[dest for dest in graph[n] if not dest or t.locations[dest]==key]
    graph[0]=[t.entry(k) for k in p.routes]
    reachable=set(t.locations)|{0}
    require(closure(0,graph)==reachable,0,"unreachable room")
    incoming=defaultdict(set)
    for n,exits in graph.items():
        for dest in exits:incoming[dest].add(n)
    require(closure(0,incoming)==reachable,0,"no independent way back")
    require(closure(72,graph)==ship and closure(72,incoming)==ship,72,"inaccessible cabin")
    require("pilot" in t.actors[72] and "training" in t.actors[74],72,"crew or pilot missing")
    for k in p.routes:
        room=t.entry(k)
        require(0 in graph[room],room,"no world return")
        require("contact" in t.actors[menus.contact(k,p.o)],room,"missing local contact")
    for g in p.o["goals"]:
        contact=menus.contact(GOALS[g].area,p.o)
        require(bit(*st.VALIDATED[g]) in t.meshes[contact].field.scripts[0,0],contact,"missing NPC report")
    require(set(t.markers)==set(p.rewards),0,"missing tracker reference")
    for index,c in enumerate(p.checks):
        at=t.markers[c.id]
        require(at in t.actors[c.room].values(),c.room,"no physical interaction for check")
        require(bit(*st.done(index)) in t.meshes[c.room].field.scripts[0,0],c.room,"missing check command")
    return result | {"fields":len(graph)-1,"checks":len(p.checks),"physical_exits":True,"rescue":True}
