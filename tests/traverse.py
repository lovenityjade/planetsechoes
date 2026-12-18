"""Play through a private player disc. Adapt to inventory the game actually awarded.

Test cases use optional mini-games, no random encounters, no remembered
cursors, a combat-ready party and no manual renaming. There is no access
to the debug flight deck, save states, or writes to emulated memory.
"""
import argparse,json
from collections import defaultdict,deque
from pathlib import Path
from engine.data import AREAS
from engine.goals import GOALS
from engine.plan import generate
from engine.settings import parse_envelope
from psx import state as st,paths
from psx.actions import puzzle_steps
from psx.disc import Disc
from psx.menus import contact
from retro import Probe,ROOT
from overland import Walk,EV

class Journey(Walk):
    def __init__(self,*args):
        super().__init__(*args)
        self.rows=defaultdict(list)
        for i,c in enumerate(self.plan.checks):self.rows[c.room].append(i)

    def flag(self,f):
        b,off,n=f
        return bool(self.read(0x9c6e4+st.offset(b,off))&(1<<n))
    def can(self,keys):return all(self.flag(st.OWN[k]) for k in keys)
    def available(self,k):return self.plan.routes[k].shortcut or self.can(self.plan.routes[k].needs)
    def finished(self,i):return self.flag(st.done(i))
    def pick(self,n=0,delay=78):
        assert self.window()==6,(self.room(),self.window(),n)
        for _ in range(n):self.press("Down",9)
        self.press(delay=delay)
    def wait(self,condition,limit=30):
        before=self.checked()
        for _ in range(limit):
            if condition():return
            if self.checked()<before or self.g.memory(EV+208,2)!=b"PE":
                raise RuntimeError("Lost active seed or progress during the test")
            self.press(delay=34)
        raise RuntimeError(f"Action refused in {self.room()}, checks={self.checked()}")
    def idle(self):
        self.wait(lambda:not self.window() and not self.read(0x9ac26))
        self.g.run(43)
    def travel(self,room):
        k=self.rooms[room]
        if self.room()==72:
            self.pilot()
            self.fly(k)
        elif self.rooms[self.room()]!=k:
            self.walk_to(AREAS[self.rooms[self.room()]].entry)
            self.door(0)
            self.fly(k)
        self.walk_to(room)
    def walk_to(self,room):
        if self.room()==room:return
        graph=paths.neighbors(self.rooms[room])
        queue=deque([(self.room(),[])])
        seen=set()
        while queue:
            node,path=queue.popleft()
            if node==room:
                for target in path:self.door(target)
                return
            if node in seen:continue
            seen.add(node)
            queue.extend((n,path+[n]) for n in graph[node])
        raise RuntimeError(f"No exit to room {room}")

    def options(self,k):
        o=self.plan.o
        entries=[g for g in o["goals"] if GOALS[g].area==k]
        if k=="crater" and o["reward"]=="Black Materia":entries.append("final")
        if o["rumors"] or o["hints"]:entries.append("rumor")
        if k in ("bone","tower","nibel","rocket") and self.plan.puzzles:entries.append("clues")
        if not o["no_inns"] and AREAS[k].shop is not None:entries.append("sleep")
        if k=="highway" and o["bike"]:entries.append("bike")
        entries.append(k+".npc.0")
        return entries
    def host(self,i):
        c=self.plan.checks[i]
        k=c.area
        room=c.room
        if c.kind=="npc" and k!="cosmo":return 9,self.options(k).index(c.id)
        actor=9+int(room==contact(k))
        group=defaultdict(list)
        for j in self.rows[room]:
            token=self.plan.checks[j].kind
            if token in ("chest","ground","recruit"):
                if j==i:return actor,None
                actor+=1
            else:group[token].append(j)
        for token in ("shop","npc","boss","arena","game","puzzle"):
            shift=int(token=="shop" and room==AREAS[k].entry and AREAS[k].shop is not None
                      and not self.plan.o["no_shops"])
            pile=group[token] if token!="npc" or k=="cosmo" else []
            if i in pile:return actor,shift+pile.index(i) if len(pile)+shift>1 else None
            if pile or shift:actor+=1
        raise ValueError(c)

    def speak(self,k,option):
        self.travel(contact(k))
        self.actor(9)
        self.pick(self.options(k).index(option))

    def equip(self):
        from loadout import use_equipment
        def choice(index):
            for _ in range(index):self.press("Down",9)
            self.press(delay=48)
        use_equipment(lambda:self.g.memory(0,0x9ce60),
                      lambda k="Circle":self.press(k,45),choice,self.g.shot,self.event,
                      lambda secs:self.g.run(round(300*secs)))

    def heal(self):
        if self.plan.o["no_inns"]:return
        inn=next((k for k in self.plan.routes if AREAS[k].shop is not None and self.available(k)),None)
        if inn:
            self.speak(inn,"sleep")
            self.idle()
            self.event("rest",area=inn)

    def cast(self):
        if getattr(self,"paired",None):
            from tactics import paired_cast
            paired_cast(self,self.paired)
        elif getattr(self,"casters",None):
            from tactics import summon_knights
            summon_knights(self,self.casters)

    def collect(self,i):
        c=self.plan.checks[i]
        fight=c.kind in ("arena","boss") or c.id in self.plan.traps
        if fight and (c.area=="weapons" or any(self.read(0x9c738+132*h+44,"H")*4 <
                self.read(0x9c738+132*h+56,"H")*3 for h in self.party if h<9)):
            self.heal()
        self.travel(c.room)
        actor,choice=self.host(i)
        self.event("attempt",location=c.id,actor=actor,choice=choice)
        before=self.checked()
        self.actor(actor)
        if choice is not None:self.pick(choice)
        if c.kind=="puzzle":
            for _,index in puzzle_steps(self.plan,c.id.rsplit(".",1)[1]):self.pick(index)
        if c.kind=="game":
            if self.plan.o["minigames"]!="Optional":raise ValueError("Expected optional mini-games")
            self.pick(1)
        if c.kind=="shop" and self.plan.costs[c.id]:self.pick()
        if fight:
            self.pick(delay=820)
            self.g.shot(f"fight-{i}")
            if c.area=="weapons":self.cast()
        self.wait(lambda:self.finished(i),1200 if fight else 24)
        # A field VM slice can end between the check and guardian flags.
        self.g.run(36)
        assert self.checked()==before+1
        if c.kind=="boss":assert self.flag(st.BOSSES_WON[self.plan.bosses[c.id]])
        self.event("received",location=c.id)
        self.idle()
    def rumor(self,k):
        self.speak(k,"rumor")
        self.wait(lambda:self.flag(st.HEARD[k]))
        self.event("heard",area=k)
        self.idle()
    def report(self,goal,*,terminal=False):
        self.speak(GOALS[goal].area,goal)
        self.g.shot("report-"+goal)
        self.pick()
        self.wait(lambda:self.flag(st.VALIDATED[goal]))
        self.event("approval",goal=goal)
        if not terminal:self.idle()
    def ending(self):
        p=self.plan
        if p.o["reward"]=="Black Materia" or "heart" in p.o["goals"]:
            if "heart" not in p.o["goals"]:
                self.heal()
                self.speak("crater","final")
            else:
                self.press()
                self.press()
            self.g.run(800)
            self.g.shot("final")
            self.pick(delay=900)
            self.g.shot("battle")
            self.cast()
            self.wait(lambda:self.flag(st.OPTION["credits"]),1200)
        else:
            self.press(delay=900)
            self.wait(lambda:self.flag(st.OPTION["credits"]),24)
        self.g.run(54)
        for j in range(64):
            if not self.window():break
            self.g.shot("credits"+str(j))
            self.press("Down",11)
            self.press(delay=84)
        self.g.run(880)
        self.wait_for(72)
        assert self.flag(st.OPTION["credits"]) and self.flag(st.OPTION["victory"])
    def deck(self):
        if self.room()==72:return
        if self.room()!=74:
            self.walk_to(AREAS[self.rooms[self.room()]].entry)
            self.door(0)
            self.press("Triangle",900)
            self.wait_for(72)
        else:self.door(72)
    @property
    def done(self):
        return sum(1<<i for i in range(len(self.plan.checks)) if self.finished(i))
    @property
    def party(self):return list(self.g.memory(0x9cbdc,3))
    @property
    def event_data(self):return self.g.memory(EV,256)
    def rest(self):
        self.actor(11)
        self.idle()
    def practice(self,target):
        from psx.menus import DRILLS
        from drills import stats
        self.deck()
        self.door(74)
        def status():return stats(self.g.memory(0,0x9d264))[0]
        start=self.checked()
        for i in range(700):
            self.rest()
            team=status()
            level=team[0][1]
            if level>=target:break
            foe=1 if level<8 else 2 if level<17 else 4 if level<40 else 6
            self.actor(9)
            self.pick(int(self.plan.o["skill_locations"]))
            self.pick()
            overlay=self.g.memory(0xa0000,16)
            self.pick(foe,delay=840)
            if not i:self.g.shot("practice")
            self.wait(lambda:self.g.memory(0xa0000,16)==overlay and status()!=team,560)
            self.g.run(280)
            self.idle()
            assert self.room()==74 and self.checked()==start
            self.event("training",foe=DRILLS[foe][0],team=status())
        else:raise RuntimeError("Practice did not reach requested level")
        self.deck()
    def resume(self):
        """Cold boot from the isolated profile's unmodified card, via Continue."""
        self.steps("1200 Start 500 Start 720 Start 620 @title Circle 720 @slot Circle 1020 @file Circle 1230 @resume")
        assert self.g.memory(EV+st.SEAL,6)==b"PE"+bytes.fromhex(self.plan.seal)
        self.wait_for(self.room())
        assert self.checked()==self.done.bit_count()
        self.event("resume",seal=self.plan.seal,team=self.party)
    def witness(self,train=0,*,summon=False,resume=False,paired=None):
        """Follow the exported playthrough with the actual controller."""
        from engine.walkthrough import walkthrough
        p=self.plan
        route=walkthrough(p)
        indices={c.id:i for i,c in enumerate(p.checks)}
        if resume:self.resume()
        else:self.start()
        if train and not self.flag(st.OPTION["credits"]):
            from loadout import provision
            provision(self)
            self.equip()
            self.practice(train)
        self.casters=[]
        if paired and not self.flag(st.OPTION["credits"]):
            from tactics import prepare_pair
            self.paired=paired
            self.casters=prepare_pair(self,paired)
        elif summon and not self.flag(st.OPTION["credits"]):
            from tactics import prepare
            self.casters=prepare(self)
        for step in route["actions"]:
            if self.flag(st.OPTION["credits"]):break
            k=step["area"]
            assert self.available(k),step
            kind=step["action"]
            if kind=="collect":
                i=indices[step["check"]["id"]]
                assert self.can(p.checks[i].needs),step
                if not self.finished(i):self.collect(i)
            elif kind=="report":
                if self.flag(st.VALIDATED[step["goal"]]):continue
                self.report(step["goal"],terminal=step["reward"] in ("Final battle","Victory"))
            elif kind=="rumor":
                self.rumor(k)
            elif kind=="visit":
                self.travel(step["room"])
                assert self.flag(st.VISITED[k])
            elif kind!="final":raise ValueError(kind)
        if not self.flag(st.OPTION["credits"]):self.ending()
        assert self.flag(st.OPTION["completed"])
        self.summary()
    def summary(self):
        p=self.plan
        assert self.flag(st.OPTION["victory"]) and self.flag(st.OPTION["credits"])
        assert self.read(EV+st.REPORTS)==p.o["required"]
        assert self.checked()==self.done.bit_count()
        val=self.read(EV+st.PROGRESS,"H")*100+10*self.read(EV+194)+self.read(EV+195)
        assert val==(self.checked()*10000+len(p.checks)//2)//len(p.checks)
        self.event("complete",seal=p.seal,total=len(p.checks),percent=val/100,
                   team=self.party,time=list(self.read(EV+st.TIMER,"HBB")),
                   counters={k:self.read(EV+st.COUNTS[k],"H") for k in p.ceilings})
    def run(self,limit=0):
        self.start()
        p=self.plan
        armed=False
        while self.checked()<len(p.checks):
            choices=[i for i,c in enumerate(p.checks) if not self.finished(i) and self.available(c.area)
                     and self.can(c.needs) and not (p.o["pacifist"] and c.kind in ("boss","arena"))]
            if not choices:
                if p.o["pacifist"]:break
                raise RuntimeError("No reachable check remains")
            here=self.room()
            k=self.rooms.get(here)
            i=min(choices,key=lambda i:(p.checks[i].room!=here,p.checks[i].area!=k,i))
            if not armed and p.checks[i].area=="weapons" and not p.o["no_equipment"]:
                self.equip()
                armed=True
            self.collect(i)
            if limit and self.checked()>=limit:return
            k=p.checks[i].area
            if p.o["rumors"] and self.room()==contact(k) and not self.flag(st.HEARD[k]):self.rumor(k)
        if p.o["rumors"]:
            for k in p.routes:
                if not self.flag(st.HEARD[k]):self.rumor(k)
        counters={k:self.read(EV+st.COUNTS[k],"H") for k in p.ceilings}
        self.event("counts",observed=counters,expected=p.ceilings)
        for k,n in p.ceilings.items():
            if k not in ("heart","materia"):assert counters[k]==n,(k,n,counters[k])
        for g in p.o["goals"][:p.o["required"]]:
            last=self.read(EV+st.REPORTS)+1==p.o["required"]
            self.report(g,terminal=last and (g=="heart" or p.o["reward"]!="Black Materia"))
        self.ending()
        assert self.flag(st.OPTION["completed"])
        self.summary()

def main():
    a=argparse.ArgumentParser()
    a.add_argument("folder",type=Path)
    a.add_argument("profile")
    a.add_argument("--verbose",action="store_true")
    a.add_argument("--witness",action="store_true")
    a.add_argument("--train",type=int,default=0)
    a.add_argument("--summon",action="store_true")
    a.add_argument("--paired",choices=("knights","ultima"),help="Use two casts and Mime from a prepared party")
    a.add_argument("--limit",type=int,default=0)
    a.add_argument("--card",type=Path,help="Resume a whole PS1 memory card in a new profile")
    args=a.parse_args()
    if args.card and not args.witness:a.error("--card needs --witness")
    if args.paired and (not args.witness or args.summon):a.error("Use --paired with --witness and without --summon")
    base=args.folder.resolve()
    p=generate(*parse_envelope(json.loads((base/"seed.json").read_text())))
    report=json.loads((base/"disc.json").read_text())
    if report.get("debug_navigation") or report["hash"]!=p.seal:
        raise ValueError("Expected the player disc for this seed")
    with Disc(ROOT/".tmp/pristine/ff7-3.bin") as disc:
        g=Probe(base,args.profile,args.card)
        try:
            journey=Journey(g,p,disc,args.verbose)
            if args.witness:journey.witness(args.train,summon=args.summon,resume=bool(args.card),paired=args.paired)
            else:journey.run(args.limit)
        except Exception:
            g.shot("stopped")
            raise
        finally:g.close()
if __name__=="__main__":main()
