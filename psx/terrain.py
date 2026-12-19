"""Derive walkable landing pads and field interactions from the player's actual maps."""
import struct,math,sys
from collections import defaultdict
from engine.data import AREAS,TREASURE_IDS
from engine.rooms import locations,entry,original
from engine.dungeons import COPIES
from .vm import u16,place
from . import atlas

DECK=(72,-369,-3911,14,32)

# Triangle centroids seen through the PSX foreground. Original gateways
# frequently bring the party in behind scenery, before a cutscene moves it.
LANDINGS={
    82:36,137:30,160:17,206:28,301:97,311:34,328:17,344:15,345:57,350:74,355:95,
    434:24,449:250,450:347,458:46,481:321,511:32,546:9,557:37,561:92,564:17,
    587:27,600:6,625:17,645:79,646:70,648:17,652:25,654:95,709:2,712:61,
    716:5,752:26,778:72,
}

# Walkable floor sometimes lies underneath an opaque foreground layer
# (bar furniture, the wall around an exit or an overhanging rock).
OCCLUDED={330:{2},336:{16},402:{9,10,11,45,87,88}}
# In these views the automatic point either lies behind a foreground
# sprite or below the camera. Each override is a walkable triangle.
TREASURES={205:10,322:14,344:8,546:44,557:22,589:116,604:89,660:0,752:28,761:277}

def centroid(points):
    return tuple(round(sum(p[k] for p in points)/3) for k in range(3))

def triangle_area(points):
    a,b,c=points
    return abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))

def dist(p,q):
    return math.hypot(p[0]-q[0],p[1]-q[1])

class _WalkmeshRows:
    """Index the original field section without retaining every Python object.

    The PS3 builds hundreds of rooms at once. A triangle needs just 24
    bytes in the source, but expanding all its coordinates and neighbours
    into live lists, tuples and sets leaves little room for compression.
    """
    __slots__ = ("source", "count", "adjacency")

    def __init__(self, source, count, *, adjacency=False):
        self.source = source
        self.count = count
        self.adjacency = adjacency

    def __len__(self):
        return self.count

    def __getitem__(self, index):
        if index < 0:
            index += self.count
        if not 0 <= index < self.count:
            raise IndexError(index)
        if self.adjacency:
            offset = 4 + 24*self.count + 6*index
            return {i for i in struct.unpack_from("<hhh", self.source, offset)
                    if 0 <= i < self.count}
        p = struct.unpack_from("<hhhxxhhhxxhhh", self.source, 4 + 24*index)
        return [p[:3], p[3:6], p[6:]]


class Mesh:
    def __init__(self,field,*,packed=sys.platform=="ps3"):
        source=field.map.sections[1]
        n=struct.unpack_from("<I",source)[0]
        if n==0 or len(source)<4+n*30:raise ValueError("Missing walkmesh in "+field.name)
        self.polys=_WalkmeshRows(source,n)
        self.adj=_WalkmeshRows(source,n,adjacency=True)
        if not packed:
            self.polys=list(self.polys)
            self.adj=list(self.adj)
        self.centers=[]
        self.area=[]
        for poly in self.polys:
            self.centers.append(centroid(poly))
            self.area.append(triangle_area(poly))
        self.components={}
        for i in range(n):
            if i not in self.components:
                group=set([i])
                q=[i]
                while q:
                    current=q.pop()
                    for j in self.adj[current]:
                        if j not in group and j not in self.components:
                            group.add(j)
                            q.append(j)
                for j in group:self.components[j]=group
        self.biggest=max(self.components.values(),key=len)
        self.field=field
        self.bounds=atlas.bounds(field)
        self.view={i for i,c in enumerate(self.centers) if self.area[i] and self.visible((*c[:2],i,64))}
        if field.name=="LAS0_1":
            # The Highwind hull obscures the upper part of the crater rim.
            self.view={i for i in self.view if atlas.project(field,(*self.centers[i][:2],i,64),self.bounds)[1]>.79}

    def visible(self,point):
        x,y=atlas.project(self.field,point,self.bounds)
        return .05<x<.95 and .12<y<.92

    def landing(self,options):
        valid=[(x,y,i,d) for x,y,i,d in options if i in self.components and self.area[i] and
               len(self.components[i])>=max(1,len(self.biggest)//3) and dist((x,y),self.centers[i])<1400 and i in self.view]
        if valid:
            x,y,i,d=valid[0]
            # The game uses gateway lines at the edge of the landing triangle. Step inside.
            a,b,_=self.centers[i]
            inside=(round((a+x)/2),round((b+y)/2),i,d)
            if self.visible(inside):return inside
            return a,b,i,d
        i=max(sorted(self.view or self.biggest),key=lambda k:(len(self.components[k]),min(3,len(self.adj[k])),self.area[k],-k))
        return (*self.centers[i][:2],i,64)

    def target(self,landing,occupied,scale,near=False,*,preferred=None):
        x,y,i,d=landing
        allowed=self.components[i]&self.view or self.components[i]
        ideal=max(50,round(scale*(.30 if near else .93)))
        # Camera space matters here. An adjacent triangle can be outside
        # the current 320x240 viewport or projected behind the player.
        _,_,width,height=self.bounds
        def project(t):
            a,b=atlas.project(self.field,t,self.bounds)
            return (a*width,b*height)
        others=[project(t) for t in occupied if len(t)==4]
        cx,cy=project(landing)
        def score(k):
            p=self.centers[k]
            sep=min([dist(p,t) for t in occupied],default=ideal*2)
            distance=dist(p,(x,y))
            u,v=project((*p[:2],k,64))
            delta=min((math.hypot(u-a,(v-b)*.68) for a,b in others),default=60)
            # The party's feet are below the vertical centre on scrolling maps.
            outside=max(0,abs(u-cx)-105)+max(0,v-cy-35,cy-v-78)
            separation=min(delta/34,1)+min(abs(u-cx)/22,1)*.55
            return (min(ideal*.7,sep)*2-abs(distance-ideal)+min(math.sqrt(self.area[k]),ideal)*.36
                    +scale*(separation*.52-outside*.048))
        available={k for k in allowed if self.centers[k][:2] not in {p[:2] for p in occupied}}
        if available:allowed=available
        best=preferred if preferred in allowed else max(sorted(allowed),key=score)
        a,b,_=self.centers[best]
        facing=round(math.atan2(x-a,b-y)*128/math.pi)%256
        return a,b,best,facing

def gates(field):
    data=field.map.sections[4]
    if len(data)!=740:raise ValueError(f"Invalid gateway section {field.name}")
    for i in range(12):
        x,y,t,number,face=struct.unpack_from("<hhhHB",data,56+24*i+12)
        if 0<number<787:yield i,number,(x,y,t,face)

def connect(field,allowed,links):
    data=bytearray(field.map.sections[4])
    for k,target,loc in gates(field):
        if target in allowed:continue
        if target in links:
            dst,x,y,t,face=links[target]
            struct.pack_into("<hhhH4B",data,56+24*k+12,x,y,t,dst,face,face,face,face)
        else:
            # An unused gateway is represented by field ID 0x7fff on the PSX.
            struct.pack_into("<H",data,56+24*k+18,0x7fff)
            data[536+k]=0
    field.map.sections[4]=data

def marker(field,point,idx=0):
    x,y,t,face=point
    z=struct.unpack_from("<h",field.map.sections[1],4+24*t+4)[0]
    data=bytearray(field.map.sections[4])
    struct.pack_into("<4i",data,548+16*idx,x,y,z,2)
    field.map.sections[4]=data

def origin_fields(*,expanded=False):
    original={room:a.id for a in AREAS.values() for room,_ in a.rooms}
    original.update({previous:original[current] for current,previous in TREASURE_IDS.items()})
    original.update({70:None,71:None,72:None,451:"corel",551:"rocket",574:"wutai",572:"wutai",
                     573:"wutai",441:"costa",347:"weapons",654:"snow",626:"capital",629:"capital",
                     744:"crater",439:"junon",85:"islands",84:"islands",682:"glacier",348:"farm"})
    # Coral Valley leads back to Bone Village on foot. The compact
    # layout has no 626 and historically used the Capital for this slot.
    if expanded:
        original[626]="bone"
        original[348]="mine"
    return original

class Terrain:
    def __init__(self,layout,routes,options):
        self.layout=layout
        self.options=options
        layout.expanded=original(options)
        if layout.expanded:layout.copies=COPIES
        self.routes=routes
        self.locations=locations(routes,options)
        self.points={}
        self.meshes={}
        self.world=[]
        self.foot={}
        self.outside={}
        self.doors={}
        self.actors={}
        self.markers={}
        incoming=defaultdict(list)
        binary=layout.d.read("WORLD/FIELD.TBL")
        originals=origin_fields(expanded=layout.expanded)
        for i in range(128):
            x,y,t,dest,face=struct.unpack_from("<hhhHB",binary,12*i)
            self.world.append(dest)
            if dest and originals.get(dest):
                self.foot.setdefault(originals[dest],i//2+1)
                self.outside.setdefault(dest,i//2+1)
            if dest:incoming[dest].append((x,y,t,face))
        for room in self.locations:
            field=layout[room]
            self.meshes[room]=Mesh(field)
            self.meshes[room].view.difference_update(OCCLUDED.get(room,()))
            for _,dest,loc in gates(field):incoming[dest].append(loc)
        for room,mesh in self.meshes.items():
            if room in LANDINGS:
                i=LANDINGS[room]
                if i not in mesh.view:raise ValueError(f"Invalid landing in field {room}")
                self.points[room]=(room,*mesh.centers[i][:2],i,64)
            else:
                self.points[room]=(room,*mesh.landing(incoming[room]))
        self.points[72]=DECK
        self.floors={}
        if layout.expanded and getattr(layout,"walking",False):
            from .passages import connect
            self.floors=connect(self)

    def entry(self,key):
        return entry(key,self.options)

    def gates(self,room,routes):
        area=self.locations[room]
        inside={j for j,_ in AREAS[area].rooms}
        by_source={r.origin:r.target for r in routes.values()}
        exit_links={}
        for _,target,_ in gates(self.layout[room]):
            if target<65:
                # Every physical exit can return to a safe, known landing.
                back=routes[area].back
                exit_links[target]=DECK if back=="Highwind" else self.points[self.entry(back)]
            elif target in self.locations:
                candidate=self.locations[target]
                dest=by_source[candidate]
                exit_links[target]=self.points[self.entry(dest)]
        connect(self.layout[room],inside,exit_links)

    def foot_exit(self,room,key):
        origin=self.routes[key].origin
        if original(self.options) and self.options["entrances"]=="Vanilla" and origin==key:
            return self.outside.get(room,self.foot.get(origin))
        return self.foot.get(origin)

    def world_table(self,routes):
        from .footholds import OUTDOORS
        source_to_target={r.origin:r.target for r in routes.values()}
        full=original(self.options)
        origins=origin_fields(expanded=full)
        out=bytearray()
        for k,dest in enumerate(self.world):
            if not dest:dest=self.world[k^1]
            origin=origins.get(dest)
            target=source_to_target.get(origin)
            number,x,y,t,face=DECK if target is None else self.points[self.entry(target)]
            if (full and self.options["entrances"]=="Vanilla" and target and origin==target
                    and dest in OUTDOORS and self.locations.get(dest)==target):
                # Enter from the side the player actually approached.
                # Never land on a secondary screen in a shuffled region.
                number,x,y,t,face=self.points[dest]
                if dest in self.floors:
                    portal=next(p for p in self.floors[dest].rows if p.target==0)
                    x,y,_,t=portal.point
                    face=portal.facing
            out.extend(struct.pack("<hhhH4B",x,y,t,number,face,face,face,face))
        return bytes(out)

