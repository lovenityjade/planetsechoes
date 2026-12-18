"""Player-visible room names and the walkable graph shared with the PS1 fields."""
from collections import deque
from .data import AREAS
from .dungeons import BORDERS, ENTRIES, RENAMED, TRANSIT, TRAILS

# Compact layout only. Each room after the first has the indicated parent.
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
TITLES.update({431:"Priscilla's",72:"Bridge",74:"Crew quarters",66:"Outer deck",
               73:"Operations",76:"Chocobo hold",0:"World map",-1:"Passage"})

TITLES.update(TRANSIT)

def original(options):
    return options["dungeon_layout"]=="Original"

def ship_rooms(options):
    """Bridge, crew corridor and the three cabins off the corridor."""
    return (72,74,66,73,76) if original(options) else (72,74)

def entry(key,options):
    if original(options) and key in ENTRIES:return ENTRIES[key]
    return AREAS[key].entry

def title(room,options):
    return RENAMED.get(room,TITLES[room]) if original(options) else TITLES[room]

def fields(key,options):
    if not original(options) or key not in TRAILS:return AREAS[key].rooms
    # Keep the entry first and list shared junctions only once.
    ids=dict.fromkeys([entry(key,options),*(n for path in TRAILS[key] for n in path)])
    return tuple((n,title(n,options)) for n in ids)

def locations(routes,options):
    return {room:key for key in routes for room,_ in fields(key,options)}

def borders(routes,options):
    """Only connect neighbouring regions at their real, unchanged entrances."""
    if not original(options) or options["entrances"]!="Vanilla":return ()
    active=locations((k for k,r in routes.items() if k==r.origin),options)
    return tuple((n,m) for n,m in BORDERS if n in active and m in active)

def neighbors(key,options):
    if original(options) and key in TRAILS:
        graph={n:[] for n,_ in fields(key,options)}
        for path in TRAILS[key]:
            for u,v in zip(path,path[1:]):
                if v in graph[u]:continue
                graph[u].append(v)
                graph[v].append(u)
        return graph
    return compact(key)

def compact(key):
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

def contact(key,options=None):
    if key=="crater" and options and original(options):return 767
    # Bugenhagen takes reports in the observatory, never at a distance.
    return 541 if key=="cosmo" else AREAS[key].entry

def walk(key,start,destination,options):
    """List the successive exit prompts, excluding the current room."""
    graph=neighbors(key,options)
    if start not in graph or destination not in graph:
        raise ValueError(f"Room outside {key}: {start} to {destination}")
    queue=deque([(start,[])])
    seen={start}
    while queue:
        room,path=queue.popleft()
        if room==destination:return path
        for next_room in graph[room]:
            if next_room not in seen:
                seen.add(next_room)
                queue.append((next_room,path+[next_room]))
    raise ValueError(f"No path through {key}: {start} to {destination}")
