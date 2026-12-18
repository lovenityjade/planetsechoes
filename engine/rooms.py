"""Player-visible room names and the walkable graph shared with the PS1 fields."""
from collections import deque
from .data import AREAS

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

def contact(key):
    # Bugenhagen takes reports in the observatory, never at a distance.
    return 541 if key=="cosmo" else AREAS[key].entry

def walk(key,start,destination):
    """List the successive exit prompts, excluding the current room."""
    graph=neighbors(key)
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
