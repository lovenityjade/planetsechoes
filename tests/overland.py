"""Black-box traversal with the retail BIOS, pad commands and read-only RAM.

No field-test menu, state restore, RAM write or patched-in input. Load the
unmodified walkmesh from a local US disc, steer with the eight digital D-pad
directions and verify the rendered door/field state after each transition.
"""
import argparse,heapq,json,math,struct
from contextlib import nullcontext
from pathlib import Path
from collections import deque
from typing import NamedTuple
from engine.data import AREAS
from engine.rooms import borders,locations,entry,original,walk,neighbors
from engine.dungeons import COPIES
from engine.plan import generate
from engine.settings import parse_envelope
from psx import paths, state as st
from psx.approach import coordinates
from psx.disc import Disc
from psx.passages import BACK,HEADER,MAGIC,ACTION,PANEL,LIFTS,root
from psx.layout import Layout
from psx.terrain import Mesh,dist
from retro import Probe,ROOT

EV=0x9d388
DIR=("Up","Up+Left","Left","Down+Left","Down","Down+Right","Right","Up+Right")

def route(mesh,start,dest,avoid=()):
    """Try another aisle when the shortest path is too narrow to walk."""
    parent={start:None}
    cost={start:0}
    queue=[(0,start)]
    while queue:
        weight,tri=heapq.heappop(queue)
        if tri==dest:break
        if weight!=cost[tri]:continue
        for n in mesh.adj[tri]:
            w=weight+math.dist(mesh.centers[tri],mesh.centers[n])
            if (tri,n) in avoid:w+=mesh.field.ev.scale*12
            if w>=cost.get(n,math.inf):continue
            cost[n]=w
            parent[n]=tri
            heapq.heappush(queue,(w,n))
    path=[]
    while dest!=start:
        path.append(dest)
        dest=parent[dest]
    return path[::-1]

class Opening(NamedTuple):
    index:int
    xyz:tuple
    triangle:int
    target:int
    landing:int
    reverse:int
    radius:int=0

class Walk:
    def __init__(self,core,plan,source,verbose=False):
        self.g=core
        self.plan=plan
        self.layout=Layout(source)
        if original(plan.o):self.layout.copies=COPIES
        self.ports=coordinates(source)
        self.verbose=verbose
        self.meshes={}
        self.rooms=locations(plan.routes,plan.o)
        self.trace=[]
        self.crossed=set()
    def read(self,addr,fmt="B"):
        result=struct.unpack("<"+fmt,self.g.memory(addr,struct.calcsize("<"+fmt)))
        return result[0] if len(result)==1 else result
    def room(self):return self.read(EV+st.LAST_ROOM,"H")
    def window(self):return self.read(0x832a0,"H")
    def checked(self):return self.read(EV+st.COUNTS["checks"],"H")
    def press(self,key="Circle",delay=64):self.g.press(key,delay)
    def event(self,name,**fields):
        log=dict(action=name,room=self.room(),checks=self.checked(),reports=self.read(EV+178),
                 frame=self.g.frame,**fields)
        self.trace.append(log)
        print(json.dumps(log),flush=True)
    def steps(self,s):self.g.steps(s.split())
    def wait_prompt(self,*,welcome=False):
        # The PE seal is already present while the field is still loading.
        # Never send an extra confirmation before the intended window opens.
        for _ in range(60):
            if self.window()==6 and (not welcome or self.read(EV+st.WELCOME)):return
            self.g.run(48)
        raise RuntimeError(f"Field prompt did not open in room {self.room()}")
    def pilot(self):
        self.press()
        self.wait_prompt()
        self.g.shot("helm")
        self.press(delay=880)
        self.event("flight")
    def start(self):
        self.steps("1200 Start 500 Start 720 Start 620 @title Up Circle 1080")
        if self.plan.o["opening"]:self.steps("d1 920")
        assert self.g.memory(EV+208,6)==b"PE"+bytes.fromhex(self.plan.seal)
        if self.plan.start=="Highwind":
            self.wait_prompt(welcome=True)
            self.steps("@intro Circle 80")
            if self.room()!=72 or self.window() or self.read(0x9ac26):self.wait_for(72)
            self.g.shot("deck")
        self.event("start",seal=self.plan.seal)
    def fly(self,k):
        x,z=self.ports[self.plan.routes[k].origin]
        move=int(self.plan.o["highwind_speed"][0])*120
        for attempt in range(96):
            pc=self.read(0x10ad40,"I")&0x1fffff
            assert self.read(pc+80)==3
            a,_,b=self.read(pc+12,"3i")
            bearing=self.read(pc+0x40,"h")
            dx=x-a;dz=z-b
            distance=math.hypot(dx,dz)
            delta=(round(math.atan2(dx,dz)*2048/math.pi)-bearing+2048)%4096-2048
            if distance<900:break
            if abs(delta)>27:
                self.g.run(max(2,round(abs(delta)/16)),"Left" if delta>0 else "Right")
                self.g.run(3)
            else:self.g.run(max(2,min(330,round(distance/move*.91))),"Circle")
        else:raise RuntimeError(f"Missed approach {k}, {(a,b,bearing,x,z)}")
        self.g.run(36)
        self.g.shot("arrival-"+k)
        self.event("approach",area=k,distance=round(distance),x=a,z=b)
        self.press("Square",860)
        self.wait_for(entry(k,self.plan.o))
    def wait_for(self,room):
        for _ in range(90):
            if self.room()==room and not self.window() and not self.read(0x9ac26):
                self.g.run(44)
                self.event("enter")
                return
            if self.window()==6:self.press()
            else:self.g.run(32)
        raise RuntimeError(f"Missed room {room}, in {self.room()}")
    def entity(self,i):
        b=0x74ea4+i*132
        return tuple(v>>12 for v in self.read(b+12,"3i"))+(self.read(b+0x72,"H"),)
    def player(self):return self.read(0x965e0,"H")
    def triggers(self):return self.read(0x716c4,"I")&0x1fffff
    def mesh(self):
        n=self.room()
        if n not in self.meshes:self.meshes[n]=Mesh(self.layout[n])
        return self.meshes[n]
    def move(self,point,stop,*,face=False):
        m=self.mesh()
        scale=m.field.ev.scale
        ref=self.triggers()
        me=self.player()
        direction=self.read(ref+9)
        xyz=point[:3]
        recent=[]
        history=[]
        avoid=set()
        for j in range(560):
            here=self.entity(me)
            gap=math.dist(here[:3],xyz)
            if stop():
                # The renderer reads the previous field VM position.
                # Release the pad and verify the prompt after the last
                # movement frame before committing to Square or Circle.
                self.g.run(8)
                if stop():return
                continue
            path=route(m,here[3],point[3],avoid)
            if j and j%24==0 and path and max(dist(here,v) for v in history[-24:])<scale*.32:
                avoid.add((here[3],path[0]))
                other=route(m,here[3],point[3],avoid)
                if path!=other:
                    if self.verbose:print("reroute",self.room(),here[3],path[0],other[0],flush=True)
                    path=other
                    recent.clear()
            goal=xyz
            if len(path)>1:
                goal=m.centers[path[0]]
                if dist(here,goal)<max(11,scale*.035):goal=m.centers[path[1]]
            # At a narrow triangle two centroid headings may alternate.
            # Aim past its shared edge, then resume following the corridor.
            history.append(here)
            if len(path)>2 and len(history)>=9 and max(dist(here,v) for v in history[-9:])<scale*.16:
                goal=m.centers[path[min(len(path)-1,2+j//8%3)]]
            if len(history)>=15 and max(dist(here,v) for v in history[-15:])<scale*.16 and len(path)>1:
                tri=path[0]
                # Aim perpendicular to the edge when a narrow passage
                # repeatedly corrects the heading against its side walls.
                joining=set(m.polys[here[3]])&set(m.polys[tri])
                if joining:
                    e,f=(sum(p[i] for p in joining)/len(joining) for i in (0,1))
                    goal=((e*3+m.centers[tri][0])/4,(f*3+m.centers[tri][1])/4,here[2])
            if gap<scale*.32 and abs(here[2]-point[2])<100:goal=xyz
            dx,dy=goal[0]-here[0],goal[1]-here[1]
            angle=math.atan2(dx,-dy)*128/math.pi
            index=round((angle-direction)/32)%8
            repeats=recent.count((here,index))
            if repeats:
                index=(index+(1,-1,2,-2,3,-3,4)[(repeats-1)%7])%8
            recent.append((here,round((angle-direction)/32)%8))
            recent=recent[-18:]
            # Walk precisely when approaching an edge, run on long stretches.
            rem=math.hypot(dx,dy)
            fast=rem>scale*.42
            ticks=max(2,min(28,round(rem/scale*(58 if fast else 196))))
            key=DIR[index]+("+Cross" if fast!=self.plan.o["always_run"] else "")
            if self.verbose and (j<4 or j%30==0):
                print("move",j,here,"toward",point,"via",goal,"pad",key,ticks,"left",len(path),flush=True)
            self.g.run(ticks,key)
        raise RuntimeError(f"Unable to approach {point} from {here} in {self.room()}")
    def openings(self):
        if not original(self.plan.o):return []
        a=self.triggers()+740
        magic,count,current=HEADER.unpack(self.g.memory(a,HEADER.size))
        if magic!=MAGIC:return []
        assert count==len(self.mesh().centers)
        offsets=set(self.read(a+HEADER.size,str(count)+"H") if count>1 else [self.read(a+HEADER.size,"H")])
        assert current in offsets
        rows=[]
        for at in sorted(offsets):
            first,size=self.read(a+at,"2B")
            assert 0<size<=12 and first==len(rows)
            buf=self.g.memory(a+at+4,size*ACTION.size)
            for j,r in enumerate(ACTION.iter_unpack(buf),1):
                assert r[1]==0x7fff and r[3]==0x4550
                rows.append(Opening(first+j,r[4:7],*r[8:],r[2]))
        return rows

    def approach(self,opening):
        goal=(*opening.xyz,opening.triangle)
        def ready():
            near=self.read(0x75f12)
            if near==opening.index:return True
            if not near:return False
            actor=self.entity(self.player())
            if math.dist(actor[:3],opening.xyz)>=opening.radius-3:return False
            seen=set()
            while near and near not in seen:
                seen.add(near)
                self.press("R1",12)
                near=self.read(0x75f12)
                if near==opening.index:
                    self.event("select",index=near)
                    return True
            return False
        self.move(goal,ready)
        assert self.read(0x75f12)==opening.index
        self.crossed.add((self.room(),opening.index))
        if self.room()==728:
            leader=self.entity(self.player())
            cart=self.entity(9)
            if leader[0]<-700:
                assert abs(leader[1]-cart[1])<=12 and leader[2]-cart[2]==150,(leader,cart)
                self.event("trolley",leader=leader,cart=cart)

    def cross(self,opening):
        n=self.room()
        expected=root(self.mesh(),opening.landing)
        self.approach(opening)
        label=f"step-{n}-{opening.index}"
        self.g.shot(label)
        self.g.run(4,"Square")
        self.g.run(22)
        if self.verbose:self.g.shot(label+"-moving")
        for _ in range(100):
            if not self.read(0x9ac26) and self.entity(self.player())[3]==opening.landing:break
            self.g.run(27)
        else:
            raise RuntimeError(f"Field movement {n}.{opening.index}, expected {opening.landing}, "
                               f"got {self.entity(self.player())}, lock {self.read(0x9ac26)}")
        self.g.run(24)
        assert self.room()==n and root(self.mesh(),self.entity(self.player())[3])==expected
        self.event("cross",index=opening.index,triangle=opening.landing)

    def passage(self,choices,rows):
        m=self.mesh()
        start=root(m,self.entity(self.player())[3])
        visited={start}
        queue=deque([(start,[])])
        while queue:
            group,seq=queue.popleft()
            here=[p for p in choices if root(m,p.triangle)==group]
            if here:
                for p in seq:self.cross(p)
                return min(here,key=lambda p:math.dist(p.xyz,self.entity(self.player())[:3]))
            for p in rows:
                if p.target!=self.room() or root(m,p.triangle)!=group:continue
                new=root(m,p.landing)
                if new not in visited:
                    visited.add(new)
                    queue.append((new,seq+[p]))
        raise RuntimeError(f"Missing crossing in {self.room()} from {start} to {choices}")

    def floor(self,triangle):
        m=self.mesh()
        if root(m,self.entity(self.player())[3])!=root(m,triangle):
            self.passage([Opening(0,m.centers[triangle],triangle,0,0,0)],self.openings())

    def prepare_door(self,target,index=None):
        n=self.room()
        m=self.mesh()
        rows=self.openings()
        if rows:
            choices=[p for p in rows if p.target in (target,PANEL) and (index is None or index==p.index)]
            opening=self.passage(choices,rows)
            self.approach(opening)
            return opening
        i=paths.links(self.plan,n,self.rooms.get(n)).index(target)
        xyz=self.read(self.triggers()+548+16*i,"3i")
        t=min(m.components[self.entity(self.player())[3]],key=lambda t:math.dist(xyz,m.centers[t]))
        self.move((*xyz,t),lambda:self.read(0x75f12)==i+1)
        self.crossed.add((n,i+1))

    def locked_door(self,target):
        n=self.room()
        self.prepare_door(target)
        before=self.entity(self.player())
        self.press("Square",80)
        self.g.shot("locked-"+str(n)+"-"+str(target))
        assert self.window()==6 and self.room()==n,(n,target,self.room(),self.window())
        self.press(delay=95)
        assert not self.window() and not self.read(0x9ac26)
        assert self.room()==n and self.entity(self.player())==before
        self.event("refused",target=target)

    def door(self,target,*,index=None):
        n=self.room()
        opening=self.prepare_door(target,index)
        self.g.shot("door-"+str(n)+"-"+str(target))
        self.g.run(3,"Square")
        if n in LIFTS and opening:
            self.g.run(70)
            assert self.window()==6
            self.g.shot("panel-"+str(n))
            idx=paths.links(self.plan,n,self.rooms[n]).index(target)
            while idx>=8:
                for _ in range(8):self.press("Down",14)
                self.press(delay=80)
                idx-=8
            for _ in range(idx):self.press("Down",14)
            self.press(delay=32)
        self.g.run(510)
        if target==BACK:
            route=self.plan.routes[self.rooms[n]]
            self.wait_for(entry(route.back,self.plan.o))
            self.event("passage",source=n,destination=route.back)
        elif target>0:
            self.wait_for(target)
            if opening and n not in LIFTS:
                expected=opening.landing
                arrived=self.entity(self.player())[3]
                assert root(self.mesh(),arrived)==root(self.mesh(),expected),(n,target,expected)
                from psx.footholds import DOOR_LADDERS
                if (target,n) in DOOR_LADDERS:
                    assert arrived==expected,(n,target,expected,arrived)
                    self.event("climbed",source=n,triangle=arrived)
        else:
            self.g.run(380)
            assert self.read(0xa0000,"I")==0x2057454e
            self.event("depart",area=self.rooms[n])
    def actor(self,i,*,approach_only=False):
        me=self.player()
        npc=self.entity(i)
        self.floor(npc[3])
        base=0x74ea4+132*i
        radius=self.read(base+0x6e,"H")+self.read(0x74ea4+132*me+0x6c,"H")
        assert not self.read(base+0x5b)
        others=[]
        for n in range(9,self.read(0x9ac1c,"H")-int(self.plan.o["sephiroth"])):
            other=0x74ea4+132*n
            if n==i or self.read(other+0x5b):continue
            limit=self.read(other+0x6e,"H")+self.read(0x74ea4+132*me+0x6c,"H")
            others.append((self.entity(n),limit))
        def close():
            p=self.entity(me)
            if not 0<dist(p,npc)<radius-6 or abs(p[2]-npc[2])>=240:return False
            direction=self.read(0x74ea4+132*me+0x38)
            def error(q):
                angle=math.atan2(q[0]-p[0],p[1]-q[1])*128/math.pi
                return abs((angle-direction+128)%256-128)
            diff=error(npc)
            # Retail FieldEntityCheckTalk chooses the smallest angle among
            # the actors in range. Leave a margin for the PSX lookup table.
            return diff<36 and all(error(q)>diff+3 for q,r in others
                       if dist(p,q)<r+4 and abs(p[2]-q[2])<256)
        self.move(npc,close,face=True)
        if not approach_only:self.press()
        self.event("nearby" if approach_only else "interact",actor=i)
    def rescue(self):
        self.steps("Triangle 160 Up Up Circle 210 @echoes Up Circle 44 @rescue Circle 1040")
        self.wait_for(72)

def ship(g,menus=None):
    """Tour the active Highwind rooms and return via the original doors."""
    from engine.rooms import ship_rooms
    assert g.plan.start=="Highwind"
    g.start()
    rooms=ship_rooms(g.plan.o)
    if menus:menus.verify()
    g.door(74)
    if menus:menus.verify()
    for room in rooms[2:]:
        g.door(room)
        g.g.shot("aboard-"+str(room))
        if menus:menus.verify()
        if room in (73,76):
            g.actor(9)
            g.g.run(100)
            assert g.window(),(room,"No dialogue")
            g.g.shot("talk-"+str(room))
            g.press(delay=100)
            if room==73:
                assert g.window()==6,"Missing objectives"
                g.g.shot("objectives")
                g.press("Cross",100)
            assert not g.window(),(room,"Conversation still open")
        g.door(74)
    g.door(72)
    assert g.room()==72 and g.checked()==0
    if menus:assert menus.rooms==set(rooms)
    g.event("complete",cabins=len(rooms),seal=g.plan.seal)

def refused(g,areas):
    """Test missing keys without leaving the field, then walk back out."""
    g.start()
    g.pilot()
    connected=borders(g.plan.routes,g.plan.o)
    denied=[]
    def has(key):
        bank,index,b=st.OWN[key]
        return g.read(0x9c6e4+st.offset(bank,index))&(1<<b)
    for k in areas:
        src=entry(k,g.plan.o)
        g.fly(k)
        room=src
        count=0
        for n,dest in [*connected,*[(m,n) for n,m in connected]]:
            if g.rooms[n]!=k:continue
            access=g.plan.routes[g.rooms[dest]]
            if access.open({v for v in access.needs if has(v)}):continue
            for step in walk(k,room,n,g.plan.o):g.door(step)
            room=n
            g.locked_door(dest)
            denied.append((n,dest))
            count+=1
        assert count,k
        for step in walk(k,room,src,g.plan.o):g.door(step)
        g.door(0)
    g.event("complete",denied=denied,areas=len(areas))

def returns(g):
    """Try all initially reachable Decoupled passages, then leave on foot."""
    p=g.plan
    assert p.o["entrances"]=="Decoupled" and p.start=="Highwind"
    g.start()
    g.pilot()
    open_keys=set(p.party)|set(p.o["inventory"])
    taken=blocked=0
    for key,r in p.routes.items():
        if not r.open(open_keys) or r.back in ("Highwind",key):continue
        g.fly(key)
        if p.routes[r.back].open(open_keys):
            g.door(BACK)
            taken+=1
        else:
            visits=g.read(EV+st.COUNTS["visits"],"H")
            g.locked_door(BACK)
            assert g.read(EV+st.COUNTS["visits"],"H")==visits
            blocked+=1
        assert not g.checked()
        g.door(0)
    assert taken and blocked
    g.event("complete",taken=taken,blocked=blocked,seal=p.seal)

def survey(g,areas,actors,*,all_paths=False,menus=None):
    g.start()
    g.pilot()
    missed=[]
    seen=set()
    expected=set()
    def visit(k,room):
        seen.add(room)
        g.g.shot("area-"+str(room))
        if menus:menus.verify()
        if actors:
            count=g.read(0x9abf4+0x28,"H")
            if g.plan.o["sephiroth"]:count-=1
            if room==728:
                count-=1
                assert g.read(0x74ea4+132*count+0x5b),"Trolley accepts dialogue"
            assert 9<=count<=16,(room,count)
            for i in range(9,count):
                try:g.actor(i,approach_only=True)
                except RuntimeError as e:
                    missed.append((room,i))
                    g.event("miss",actor=i,error=str(e))
                    g.g.shot(f"miss-{room}-{i}")
        if all_paths:
            openings=g.openings()
            if openings:expected.update((room,p.index) for p in openings if p.target!=-1)
            else:expected.update((room,i) for i,n in enumerate(paths.links(g.plan,room,k),1) if n!=-1)
            # Visit every local crossing and its reverse, including dead
            # ends that contain no progression item and optional ladders.
            for p in g.openings():
                if p.target==room and (room,p.index) not in g.crossed:
                    g.floor(p.triangle)
                    g.cross(p)
        for n in neighbors(k,g.plan.o)[room]:
            if n in seen:continue
            g.door(n)
            visit(k,n)
            g.door(room)
        if all_paths:
            for p in g.openings():
                if p.target<=0 or p.target==room or (room,p.index) in g.crossed:continue
                g.door(p.target,index=p.index)
                g.door(room,index=p.reverse)
            if room in LIFTS:
                for dest in paths.links(g.plan,room,k):
                    g.door(dest)
                    g.door(room)
            if room in paths.OUTDOORS and room!=entry(k,g.plan.o) and original(g.plan.o):
                # Prove that every secondary exit returns to the Highwind
                # too, then fly back and walk to the same room.
                g.door(0)
                g.fly(k)
                for dest in walk(k,entry(k,g.plan.o),room,g.plan.o):g.door(dest)
    for k in areas:
        g.fly(k)
        visit(k,entry(k,g.plan.o))
        assert set(neighbors(k,g.plan.o))<=seen
        g.door(0)
    if menus:assert menus.rooms==seen
    assert not (expected-g.crossed),sorted(expected-g.crossed)
    g.event("complete",missed=missed,areas=len(areas),paths=sum(n in seen for n,i in g.crossed),
            steps=sum(v["action"]=="cross" for v in g.trace),fields=len(seen),
            interactions=sum(v["action"]=="nearby" for v in g.trace))
    assert not missed

def shards(g,*,rescue=True):
    g.start()
    g.pilot()
    g.fly("kalm")
    g.actor(10)
    g.g.shot("pickup")
    assert g.checked()==1 and g.read(EV+st.SHARDS,"H")==1
    g.press()
    if rescue:
        g.rescue()
        g.pilot()
    else:g.door(0)
    g.fly("cosmo")
    for dest in walk("cosmo",g.room(),541,g.plan.o):g.door(dest)
    g.actor(9)
    g.g.shot("contact")
    g.press()
    g.g.shot("report")
    g.press()
    g.g.shot("approval")
    g.press(delay=800)
    for j in range(40):
        if not g.read(EV+176)&64:g.g.run(60)
        elif g.window()==6:break
    assert g.read(EV+176)&64 and g.read(EV+178)==1
    for j in range(24):
        if not g.window():break
        g.g.shot("credits"+str(j))
        # Down selects Skip on the optional ending. Ordinary text ignores it.
        g.press("Down",10)
        g.press(delay=90)
    g.g.run(620)
    g.wait_for(72)
    assert g.checked()==1
    g.event("complete",seal=g.plan.seal)

def main():
    a=argparse.ArgumentParser()
    a.add_argument("folder",type=Path)
    a.add_argument("profile")
    a.add_argument("--verbose",action="store_true")
    a.add_argument("--survey",help="all or comma-separated area keys")
    a.add_argument("--ship",action="store_true")
    a.add_argument("--returns",action="store_true",help="Try open and locked Decoupled passages")
    a.add_argument("--refused",help="comma-separated open regions with adjacent locked doors")
    a.add_argument("--approach",action="store_true")
    a.add_argument("--all-paths",action="store_true")
    a.add_argument("--menus",action="store_true",help="Check the atlas and VRAM after every menu exit")
    a.add_argument("--walk-out",action="store_true")
    args=a.parse_args()
    base=args.folder.resolve()
    plan=generate(*parse_envelope(json.loads((base/"seed.json").read_text())))
    if json.loads((base/"disc.json").read_text()).get("debug_navigation"):
        raise ValueError("Use a player build")
    if args.menus and (args.refused or args.returns or not (args.ship or args.survey)):
        a.error("--menus needs --survey or --ship")
    player=Disc(next(base.glob("*.bin"))) if args.menus else nullcontext()
    with player as disc_image, Disc(ROOT/".tmp/pristine/ff7-3.bin") as disc:
        core=Probe(base,args.profile)
        try:
            w=Walk(core,plan,disc,args.verbose)
            menus=None
            if args.menus:
                from atlas_display import AtlasDisplay
                menus=AtlasDisplay(w,disc_image)
            if args.ship:ship(w,menus)
            elif args.refused:refused(w,args.refused.split(","))
            elif args.returns:returns(w)
            elif args.survey:survey(w,list(plan.routes) if args.survey=="all" else args.survey.split(","),args.approach,all_paths=args.all_paths,menus=menus)
            else:shards(w,rescue=not args.walk_out)
        except Exception:
            core.shot("stopped")
            raise
        finally:core.close()
if __name__=="__main__":main()
