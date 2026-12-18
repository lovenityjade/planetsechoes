"""Optional controller exercise for real EXP, gil and level growth in a seed.

Only the test profile's own state files are inspected, always read-only.
The opponent is picked through the crew quarters. All attacks are regular
commands, including the first available Limit when the gauge fills up.
"""
import struct
import time

from gauntlet import snapshot
from psx.menus import DRILLS
from tracker.bridge import FRAME

def stats(r):
    records=[]
    for i in r[0x9cbdc:0x9cbdf]:
        if i==255:continue
        if i>=9:raise ValueError("Unknown training recruit")
        rec=0x9c738+132*i
        records.append([i,r[rec+1],struct.unpack_from("<H",r,rec+44)[0],struct.unpack_from("<I",r,rec+60)[0]])
    return records,struct.unpack_from("<I",r,0x9d260)[0]

def practice(game,target):
    if not 1<=target<=99:raise ValueError("Specify a training level from 1 to 99")
    opt=game.plan.o
    if opt["pacifist"] or not opt["exp"] or opt["level_cap"]<target or opt["no_inns"]:
        raise ValueError("The test routine needs repeatable healing, XP and an appropriate cap")
    if game.room!=74:
        game.deck()
        index=7+int(not opt["no_saving"])
        game.action("quarters",lambda:game.pick(index),lambda:game.room==74)
    record=game.profile/"run.log"
    photo=game.profile/"duckstation/savestates/savestate_1.sav"
    characters,gil=stats(snapshot(game.pad,game.profile))
    # Face away from the officer who takes mission reports.
    game.pad("Left:.07")
    time.sleep(.2)
    game.log("roster",team=characters,gil=gil)
    attempts=0
    while characters[0][1]<target:
        level=characters[0][1]
        # Conservative ladder for the basic-attack controller.
        if level<8:n=1
        elif level<17:n=2
        elif level<40:n=4
        else:n=6
        ident,name=DRILLS[n]
        attempts+=1
        if attempts>700:raise RuntimeError("Training did not reach target")
        slot=4+int(opt["skill_locations"])
        for retry in range(3):
            game.key("Square")
            game.pick(slot+1)
            game.key()
            time.sleep(.25)
            raw=snapshot(game.pad,game.profile)
            if not raw[0x832a0]:break
            game.pad("@unexpected-menu-"+str(attempts))
            for _ in range(3):game.key("Cross")
            game.retries+=1
        else:raise RuntimeError("Could not close training recovery menu")
        (game.profile/"before-drill.sav").write_bytes(photo.read_bytes())
        game.key("Square")
        game.pick(slot)
        game.pick()
        if attempts<=3:game.pad("@drills"+str(attempts))
        game.pick(n)
        begin=record.stat().st_size
        time.sleep(2.5)
        if attempts==1 or level%10==0:game.pad("@train-"+str(level))
        end=time.monotonic()+80
        while time.monotonic()<end:
            game.pad("Circle:.034")
            if record.stat().st_size>begin:
                with record.open("rb") as f:
                    f.seek(begin)
                    if FRAME.search(f.read()):break
        else:
            game.pad("@training-stopped")
            raise RuntimeError("No return from "+name)
        time.sleep(.2)
        game.sync()
        previous,old_gil=characters,gil
        characters,gil=stats(snapshot(game.pad,game.profile))
        game.log("practice",formation=ident,team=characters,gil=gil,earned=gil-old_gil)
        if attempts<=3:game.pad("@after-"+str(attempts))
        if all(a[3]==b[3] for a,b in zip(previous,characters)):
            game.pad("@training-stopped")
            raise RuntimeError("No level progression")
    game.action("bridge",lambda:game.pick(0),lambda:game.room==72)
