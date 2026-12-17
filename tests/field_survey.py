"""Measure actor visibility in DuckStation on an instrumented, temporary disc.

The diagnostic build toggles one field actor at a time with the native VISI
opcode, without replacing the room, camera or foreground. This is a check of
field composition, not an ordinary playthrough. Keep captures private.
"""
import argparse
import json
from pathlib import Path
import re
import tempfile
import time
from unittest.mock import patch

import numpy as np

from duck import launch,ROOT
from engine.data import KEYS,VEHICLES,AREAS
from engine.plan import generate
from psx import state as st,world
from psx.base import make_cue
from psx.build import edit
from psx.disc import Disc
from psx.merge import identify_inputs,merge
from psx.vm import jump,wait,bit,setw,setb
from tracker.bridge import state,decode


def install(track,rooms):
    plan=generate("Scene inspection",dict(opening=False,start_area="kalm",date=True,
                  inventory={k:1 for k in (*KEYS,*VEHICLES) if k!="Black Materia"}))
    original_open,original_loop,original_npc=world.opening,world.loop,world.npc
    fields={}
    positions={}
    terrain=None

    def actor(field,i,pt,*args,**kwargs):
        positions[i]=pt
        return original_npc(field,i,pt,*args,**kwargs)

    def first(layout,t,p):
        nonlocal terrain
        terrain=t
        with patch.dict(t.points,{335:t.points[rooms[0]]}):
            original_open(layout,t,p)

    def visit(s,commands,room,p):
        if room in rooms:
            i=rooms.index(room)
            dest=terrain.points[rooms[i+1] if i+1<len(rooms) else 72]
            field=terrain.meshes[room].field
            s.emit(bit(*st.COMPANION),setw(4,st.LAST_ROOM,room),wait(64))
            fields[room]=[("hero",terrain.points[room][1:])]
            fields[room].extend((action,positions[idx+9]) for idx,action in enumerate(commands))
            for n,ident in enumerate([1,*range(10,10+len(commands))]):
                for j in range(2):
                    field.set(ident,24+j,bytes([0xa4,j]))
                    s.emit(0x03,ident,0x40|24+j,wait(22),setb(3,187,2*n+j),st.invoke(1),wait(34))
            s.emit(jump(*dest))
        original_loop(s,commands,room,p)

    with patch.multiple(world,opening=first,npc=actor,loop=visit):
        with Disc(track,scratch=True) as disc:edit(disc,plan)
    assert set(fields)==set(rooms)
    return fields


def capture(profile,pad,room,n,j):
    end=time.monotonic()+12
    while time.monotonic()<end:
        log=state(profile/"run.log")
        if log["status"]=="ok":
            b=decode(log["frame"].encode())
            current=int.from_bytes(b[99:101],"little")
            if current==room and b[102]==2*n+j:
                name=("@scene" if j else "@empty")+str(room)+("-"+str(n) if n else "")
                return np.asarray(pad(name),dtype=np.int16)
        time.sleep(.01)
    pad("@error"+str(room))
    raise RuntimeError((room,n,j))


def survey(profile,rooms,source,speed):
    with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as base:
        track=Path(base)/"survey.bin"
        merge(identify_inputs(source),track)
        fields=install(track,rooms)
        with launch(make_cue(track),slug=profile.name,speed=speed) as pad:
            for step in "6 Start:.04 2.2 Up:.023 .3 Circle:.024".split():pad(step)
            for room in rooms:
                for n,(label,point) in enumerate(fields[room]):
                    before,after=(capture(profile,pad,room,n,j) for j in range(2))
                    delta=np.abs(before-after).max(axis=2)
                    y,x=np.where(delta>12)
                    bounds=[int(v) for v in (x.min(),y.min(),x.max(),y.max())] if len(x) else []
                    yield dict(room=room,n=n,label=label,point=point,pixels=len(x),bounds=bounds)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("disc",type=Path,nargs=3)
    cli.add_argument("--profile",required=True)
    cli.add_argument("--rooms",type=int,nargs="+")
    cli.add_argument("--speed",type=int,default=7)
    args=cli.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",args.profile):cli.error("Use a local profile name")
    profile=ROOT/".tmp"/"duck"/args.profile
    if profile.exists():cli.error("Choose a new profile")
    all_rooms=[r for a in AREAS.values() for r,_ in a.rooms]
    rooms=args.rooms or all_rooms
    if len(set(rooms))!=len(rooms) or set(rooms)-set(all_rooms):cli.error("Use unique active room numbers")
    hidden=[]
    for row in survey(profile,rooms,args.disc,args.speed):
        print(json.dumps(row),flush=True)
        if not row["pixels"]:hidden.append((row["room"],row["label"]))
    if hidden:raise SystemExit(f"Check visibility of {hidden}")

if __name__=="__main__":main()
