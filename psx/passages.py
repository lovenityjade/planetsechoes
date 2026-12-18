"""Two-way PS1 field passages for the long layout.

Keep each end of a doorway, including repeated exits to the same screen.
A field's original walk triangles distinguish levels that overlap on screen.
A crossing within a field runs on the current leader through the field VM.
"""
from collections import defaultdict
from dataclasses import dataclass
import math
import struct

from engine.dungeons import COPIES,TRAILS
from engine.rooms import borders,neighbors,title
from . import atlas
from .ff7.field import instructionSize
from .ff7.ff7text import encode
from .terrain import gates
from .footholds import STEPS,LANDINGS,OUTDOORS,CHAINS,DOOR_LADDERS
from .vm import Script,u16,setb

MAGIC=b"PEXT"
HEADER=struct.Struct("<4sHH")
ACTION=struct.Struct("<18s3H4ihhHH")
LIFTS={232,233}
CLIMB=bytes((0x06,0,0x44))  # PRQEW, party slot zero, script four
PANEL=-2
WORLD=0
BACK=-1

@dataclass(eq=False)
class Port:
    target:int
    point:tuple
    label:str
    radius:int
    motion:str=""
    facing:int=128
    mate:object=None
    index:int=0
    via:tuple=()
    hidden:tuple=()
    def pair(self,other):
        self.mate=other
        other.mate=self
    def arrival(self):
        x,y,_,tri=self.mate.hidden or self.mate.point
        return self.target,x,y,tri,self.mate.facing
    def record(self):
        text=encode("☐ "+self.label,True,False)
        if len(text)>18:raise ValueError("Long passage name "+self.label)
        x,y,z,tri=self.point
        return ACTION.pack(text,0x7fff,self.radius,0x4550,x,y,z,2 if self.target in (WORLD,BACK) else 1,
                           tri,self.target,self.mate.point[3] if self.mate else 0,
                           self.mate.index if self.mate else 0)
    def move(self,anim,*,entering=False):
        if entering:return self.segment(self.hidden,self.point,self.via[0][1],anim)
        body=bytearray()
        start=self.point
        for end,face in self.via:
            body.extend(self.segment(start,end,face,anim))
            start=end
        return bytes(body)
    def segment(self,start,end,face,anim):
        x,y,z,i=end
        if face is not None:
            return (b"\xc2\0\0"+u16(x)+u16(y)+u16(z)+u16(i)
                    +bytes((int(z>start[2]),anim,face,1)))
        steps=max(10,min(22,round(math.dist(start[:3],end[:3])/40)+8))
        # Perspective on the coal train makes the generic long jump
        # leave the camera. Keep the trolley's retail 17-frame arc.
        if self.target==728:steps=17
        direction=round(math.atan2(x-start[0],start[1]-y)*128/math.pi)%256
        return bytes((0xb3,0,direction,0xc0,0,0))+u16(x)+u16(y)+u16(i)+u16(steps)

def arrivals(rows,request):
    """Finish a transfer ladder before giving control back to the player."""
    from .state import LAST_ROOM
    s=Script([])
    for p in rows:
        if not p.hidden:continue
        with s.word(4,LAST_ROOM,0,p.target):
            s.emit(0x33,1,0x4a,1,setb(5,request,255-p.index),CLIMB,setb(5,request,0))
    return s.build()

def movement(field,rows,request,*,guest=False,climbers=()):
    for anim in (1,3):
        script=Script(field.text)
        for p in rows:
            if p.motion:
                with script.when(5,request,0,p.index):script.emit(p.move(anim))
                if p.hidden:
                    if 255-p.index<=len(rows):raise ValueError("Transfer index collision")
                    with script.when(5,request,0,255-p.index):script.emit(p.move(anim,entering=True))
        if not script.buf:return
        body=script.build()
        for model in range(9):
            if (model in climbers)==(anim==3):field.set(model+1,4,body)
        if anim==1 and guest:field.set(field.ev.numModels,4,body)

def entrances(field):
    """Read walkable gateways and scripted destinations before replacing events."""
    raw=field.map.sections[4]
    doors=defaultdict(list)
    for idx,dest,landing in gates(field):
        a,b,c,x,y,z=struct.unpack_from("<6h",raw,56+24*idx)
        doors[dest].append((((a+x)//2,(b+y)//2,(c+z)//2),landing))
    script=field.old
    pos=0
    arrivals=defaultdict(list)
    while pos<len(script):
        try:size=instructionSize(script,pos)
        except (ValueError,IndexError):break
        if size<=0 or pos+size>len(script):break
        if script[pos]==0x60:
            dest,x,y,t,d=struct.unpack_from("<HhhhB",script,pos+1)
            if (x,y,t)!=(0,0,0) and (x,y,t,d) not in arrivals[dest]:
                arrivals[dest].append((x,y,t,d))
        pos+=size
    return doors,arrivals

def candidates(mesh,group):
    available=sorted(group&mesh.view)
    return [(*mesh.centers[i],i) for i in available if mesh.area[i]]

def root(mesh,i):
    return min(mesh.components[i])

def group_for(mesh,q):
    return root(mesh,q[3])

def floor_for(mesh,loc):
    if loc and loc[2] in mesh.components and mesh.view&mesh.components[loc[2]]:
        return root(mesh,loc[2])

def lane_pairs(m,n,fwd,rev):
    """Match reverse arrivals by distance, even if the files list different orders."""
    def distance(r,s):
        center,_=r
        _,landing=s
        if center is None or not landing:return 0
        return math.dist(center[:2],landing[:2])
    def unique(mesh,items):
        found=[]
        for c,l in items:
            if c is not None and any(math.dist(c,q)<mesh.field.ev.scale*.3 for q,_ in found):continue
            found.append((c,l))
        return found
    fwd=unique(m,fwd)
    rev=unique(n,rev)
    if not fwd or not rev:
        yield (fwd or [(None,None)])[0],(rev or [(None,None)])[0]
        return
    pairs=sorted((distance(a,b)+distance(b,a),i,j) for i,a in enumerate(fwd) for j,b in enumerate(rev))
    used=set();taken=set()
    for _,i,j in pairs:
        if i not in used and j not in taken:
            used.add(i)
            taken.add(j)
            yield fwd[i],rev[j]

class Floor:
    def __init__(self,t,n):
        self.n=n
        self.options=t.options
        self.mesh=t.meshes[n]
        self.scale=self.mesh.field.ev.scale
        self.main=root(self.mesh,t.points[n][3])
        self.points={root(self.mesh,i):None for i in sorted(self.mesh.view)}
        for group in self.points:self.points[group]=candidates(self.mesh,self.mesh.components[group])
        self.rows=[]
        self.doors,self.arrivals=entrances(self.mesh.field)
        self.panels={}
        self.anchors=t.points[n]
        self.platforms()

    def exits(self,other):
        target=COPIES.get(other,other)
        if self.doors.get(target):return self.doors[target]
        if self.arrivals.get(target):return [(None,self.arrivals[target][0])]
        return []

    def square(self,tri):
        mesh=self.mesh
        group=root(mesh,tri)
        if group not in self.points:raise ValueError(f"No visible floor {self.n}.{tri}")
        if tri in mesh.view:return (*mesh.centers[tri],tri)
        return min(self.points[group],key=lambda p:math.dist(p[:3],mesh.centers[tri]))

    def marker(self,target,here=None,loc=None,*,tri=None,label=None,motion="",face=None):
        mesh=self.mesh
        scale=self.scale
        if tri is None:tri=LANDINGS.get((self.n,target))
        if tri is not None:
            near=self.square(tri)
            group=group_for(mesh,near)
            source=near[:3]
        else:
            group=floor_for(mesh,loc)
            if group is not None:
                x,y,i,_=loc
                source=(x,y,mesh.centers[i][2])
                if math.dist(mesh.centers[i],source)>scale*2:source=mesh.centers[i]
            elif here:
                source=here
                # Gateway lines may use Z=0 irrespective of the floor.
                def estimate(p):
                    return math.dist(p[:2],here[:2])+abs(p[2]-here[2])*(.35 if here[2] else .04)
                group=min(self.points,key=lambda g:min(map(estimate,self.points[g]))+
                          (0 if g==self.main or len(self.points[g])>3 else scale*.22))
            else:group=self.main;source=None
        options=self.points[group]
        used=[p.point for p in self.rows if group_for(mesh,p.point)==group]
        if len(options)<=len(used)+2:
            options=options.copy()
            for v in options[:]:
                for corner in mesh.polys[v[3]]:
                    a,b,c=(round((x+2*y)/3) for x,y in zip(v,corner))
                    if mesh.visible((a,b,v[3],0)):options.append((a,b,c,v[3]))
        def score(q):
            gap=min((math.dist(q[:3],r[:3]) for r in used),default=scale*2)
            margin=min(.42,math.sqrt(mesh.area[q[3]])/scale)
            cost=min(.56,gap/scale)*1.7+margin*.43
            if source:
                cost-=math.dist(q[:3],source)/scale
                if tri==q[3]:cost+=.25
            else:
                dist=math.dist(q[:2],self.anchors[1:3])/scale
                cost+=min(1.65,dist)*.45+min(1.8,gap/scale)*.6-.12*abs(dist-2.2)
            return cost
        valid=[p for p in options if not any(p[:2]==q[:2] for q in used)]
        if not valid:raise ValueError(f"Insufficient floor space in {self.n}.{group} at {target}")
        point=max(valid,key=score)
        if face is None:
            if loc:face=loc[3]
            else:
                x,y=self.anchors[1:3]
                face=round(math.atan2(x-point[0],point[1]-y)*128/math.pi)%256
        radius=max(65,min(580,round(scale*.39)))
        row=Port(target,point,label or title(target,self.options),radius,motion,face)
        self.rows.append(row)
        return row

    def platforms(self):
        paths=[(a,(b,details[0]) if details else b) for a,b,*details in STEPS.get(self.n,())]
        for a,*chain in [*paths,*CHAINS.get(self.n,())]:
            tri=[a]
            faces=[]
            for node in chain:
                i,face=node if isinstance(node,tuple) else (node,None)
                tri.append(i)
                faces.append(face)
            ladder=any(face is not None for face in faces)
            kind="ladder" if ladder else "jump"
            low=self.marker(self.n,tri=a,motion=kind,label="Jump")
            high=self.marker(self.n,tri=tri[-1],motion=kind,label="Jump")
            low.pair(high)
            points=[low.point,*(self.square(i) for i in tri[1:-1]),high.point]
            if ladder:
                low.label,high.label=(("Climb","Descend") if high.point[2]>low.point[2] else ("Descend","Climb"))
            # Short landings between ladder and walkway are crossed in a
            # single action, so the player can never be trapped on a post.
            low.via=tuple(zip(points[1:],faces))
            high.via=tuple(reversed(tuple(zip(points,faces))))

    def edge(self,dest,here,loc):
        if (self.n,dest) in DOOR_LADDERS:
            top,bottom,face=DOOR_LADDERS[self.n,dest]
            p=self.marker(dest,tri=top,motion="ladder",face=face)
            p.hidden=(*self.mesh.centers[bottom],bottom)
            p.via=((p.hidden,face),)
            return p
        if self.n in LIFTS:
            if not self.rows:self.marker(PANEL,label="Lift controls")
            return self.rows[0]
        return self.marker(dest,here,loc)

    def order(self):
        self.rows.sort(key=lambda p:(group_for(self.mesh,p.point)!=self.main,group_for(self.mesh,p.point)))
        if len(self.rows)>255:raise ValueError(f"Too many crossings in {self.n}")
        def hint(p):
            if not p.motion:return p.label
            if p.motion=="ladder":return p.label
            x,y,_,tri=p.point
            u,v,_,next_tri=p.via[0][0]
            origin=atlas.project(self.mesh.field,(x,y,tri,0),self.mesh.bounds)
            dest=atlas.project(self.mesh.field,(u,v,next_tri,0),self.mesh.bounds)
            dx=(dest[0]-origin[0])*self.mesh.bounds[2]
            dy=(dest[1]-origin[1])*self.mesh.bounds[3]
            side=("left" if dx<0 else "right") if abs(dx)>abs(dy) else ("up" if dy<0 else "down")
            return "Jump "+side
        for p in self.rows:
            group=self.mesh.components[p.point[3]]
            if len(group)<=5:
                # A ledge may be narrower than the leader's collision
                # radius. Allow an adjacent prompt without walking off it.
                span=max(math.dist(p.point[:3],v) for i in group for v in self.mesh.polys[i])
                p.radius=max(p.radius,min(900,round(self.scale*1.2),math.ceil(span)+8))
        for i,p in enumerate(self.rows,1):
            p.index=i
            p.label=hint(p)
            if any(p is not q and group_for(self.mesh,p.point)==group_for(self.mesh,q.point) and
                   math.dist(p.point[:3],q.point[:3])<p.radius+q.radius for q in self.rows):
                # Show the alternative control beside the ordinary Square
                # prompt, without putting any action list over the scenery.
                name=p.label+" R1"
                if len(encode("☐ "+name,True,False))<=18:p.label=name

    def pages(self):
        groups=defaultdict(list)
        for p in self.rows:groups[group_for(self.mesh,p.point)].append(p)
        if self.main not in groups:raise ValueError(f"Missing arrival floor in {self.n}")
        return groups

    def install(self):
        """Attach a compact directory after the game's 740-byte FieldTriggers."""
        field=self.mesh.field
        data=bytearray(field.map.sections[4])
        if len(data)!=740:raise ValueError("Invalid triggers "+field.name)
        data[536:]=bytes(204)
        for j in range(12):struct.pack_into("<18sH4x",data,56+j*24,b"",0x7fff)
        count=len(self.mesh.centers)
        extra=bytearray((HEADER.size+2*count+3)&~3)
        offsets={}
        for g,rows in self.pages().items():
            if len(rows)>12:raise ValueError(f"Too many arrows in {self.n}.{g}")
            offsets[g]=len(extra)
            extra.extend(struct.pack("<BBH",rows[0].index-1,len(rows),0))
            for j,p in enumerate(rows):
                record=p.record()
                extra.extend(record)
                if g==self.main:
                    data[56+24*j:80+24*j]=record[:24]
                    data[548+16*j:564+16*j]=record[24:40]
        HEADER.pack_into(extra,0,MAGIC,count,offsets[self.main])
        for i in range(count):
            struct.pack_into("<H",extra,HEADER.size+2*i,offsets.get(root(self.mesh,i),offsets[self.main]))
        field.map.sections[4]=data+extra
        return [(p.target,p.point,p.radius) for p in self.rows]

def connect(t):
    """Bind endpoints in both directions before overwriting any PS1 scripts."""
    floors={n:Floor(t,n) for n,key in t.locations.items() if key in TRAILS}
    def pair(n,target):
        a,b=floors[n],floors[target]
        for (left,l),(right,r) in lane_pairs(a.mesh,b.mesh,a.exits(target),b.exits(n)):
            x=a.edge(target,left,r)
            y=b.edge(n,right,l)
            if n in LIFTS:a.panels[target]=y;y.mate=x
            elif target in LIFTS:b.panels[n]=x;x.mate=y
            else:x.pair(y)
    for key,route in t.routes.items():
        if key not in TRAILS:continue
        entry=t.entry(key)
        graph=neighbors(key,t.options)
        for n,targets in graph.items():
            a=floors[n]
            if n==entry or n in OUTDOORS:
                world=next((d for i,group in a.doors.items() if i<65 for d,loc in group),None)
                a.marker(WORLD,world)
                if n==entry and route.back not in ("Highwind",key):a.marker(BACK)
            for target in targets:
                if n<target:pair(n,target)
    # Reserve the old local arrows first, including those on short ledges.
    for n,target in borders(t.routes,t.options):pair(n,target)
    for floor in floors.values():floor.order()
    return floors
