"""Play a private qualification seed or its witness path with DuckStation.

Inputs go through the pad. Synchronisation uses the same optional log as the
web tracker. No debugger, game-memory writes or injected player inventory.
The F1/F2 slot belongs to this isolated automated test profile exclusively.
"""
import argparse,json,re,time
from pathlib import Path
from duck import ROOT,launch
from engine.plan import generate
from engine.settings import parse_envelope,canonical
from engine.data import AREAS,GROUPS
from engine.goals import GOALS
from engine.logic import can_collect,grant
from psx import state as st
from psx.menus import contact
from psx.actions import puzzle_steps
from tracker.bridge import state,decode

def qualification():
    return dict(goals=[g for g in GOALS if g!="heart"],required=24,reward="Black Materia",
        all_checks=True,opening=False,ending=False,bike=True,start_count=3,starting_level=95,
        fast_results=True,fast_battle=True,no_intro=True,short_supernova=True,skip_fanfare=True,
        instant_text=True,monster_box=0,boss_box=0,boss_hp=5,enemy_hp=5,show_hp=True,no_limits=True,
        character_gating=True,progressive_vehicles=True,keycards="Separate",key_shops=True,
        character_shops=True,shopsanity="Extorsion",starting_gil=0,gil=0,healing_shop=True,
        random_shops=True,battle_square=True,fort_rewards=True,safe=True,piano=True,dig=True,
        password=True,rocket_code=True,showdown=True,legends=True,
        targets=dict(games=6,battle=8,bosses=39,rumors=41,visits=41,roster=9,ground=94,reports=41,
                     chests=81,jenova=4),spoilers="Full",spheres=True,playthrough=True)

class Expedition:
    def __init__(self,plan,profile,pad):
        self.plan=plan
        self.profile=profile
        self.pad=pad
        self.rooms={room:k for k,a in AREAS.items() for room,_ in a.rooms}
        self.rows={room:[i for i,c in enumerate(plan.checks) if c.room==room] for room in self.rooms}
        self.last=0
        self.speed=1
        self.retries=0

    def sync(self):
        v=state(self.profile/"run.log")
        if v["status"]!="ok":return False
        b=decode(v["frame"].encode())
        if b[125:129].hex().upper()!=self.plan.seal:raise ValueError("Mismatched seed in companion log")
        self.last=v["time"]
        self.party=b[:3]
        self.event=bytes(96)+b[11:129]
        self.room=self.word(st.LAST_ROOM)
        self.visited=self.word(st.COUNTS["visits"])
        self.found=self.word(st.COUNTS["checks"])
        self.done=int.from_bytes(b[129:193],"little")&((1<<len(self.plan.checks))-1)
        self.reports=self.event[st.REPORTS]
        assert self.found==self.done.bit_count(),(self.found,self.done.bit_count())
        return True

    def word(self,offset):return int.from_bytes(self.event[offset:offset+2],"little")
    def flag(self,triple):
        bank,idx,bit=triple
        assert bank==3
        return (self.event[idx]>>bit)&1

    def log(self,action,**extra):
        print(canonical(dict(action=action,room=self.room,visited=self.visited,checks=self.found,
                             reports=self.reports,retries=self.retries,**extra)),flush=True)

    def complete(self,initial=None):
        p=self.plan
        assert self.flag(st.OPTION["credits"]) and self.flag(st.OPTION["victory"])
        assert self.reports==p.o["required"] and self.flag(st.OPTION["completed"])
        if p.o["showdown"]:
            assert self.party==initial,(self.party,initial)
            assert self.event[st.PARTY_COUNT]==sum(k!=255 for k in self.party)
        n=len(p.checks)
        hundredths=100*self.word(st.PROGRESS)+10*self.event[194]+self.event[195]
        assert hundredths==(self.found*10000+n//2)//n
        self.log("complete",time=[self.word(st.TIMER),*self.event[190:192]],percent=hundredths/100,
                 total=n,team=list(self.party),seal=p.seal)

    @property
    def event_data(self):return self.event
    def key(self,k="Circle"):
        self.pad(k+(":.055" if k=="Square" else ":.034"))
        if k!="Down":time.sleep(.13*self.speed)
    def pick(self,index=0):
        for _ in range(index):self.pad("Down:.022")
        self.key()
    def paged(self,index,size):
        while index>=size:
            self.pick(size)
            index-=size
        self.pick(index)
    def wait(self,check,timeout=4,confirm=False):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if self.sync() and check():return True
            if confirm:self.pad("Circle:.031")
            else:time.sleep(.045)
        return False
    def boot(self,resume=False):
        if resume:
            # A missed D-pad press can leave a field list open in the
            # checkpoint. Back out with the normal controller command.
            time.sleep(2.4)
            for _ in range(3):self.key("Cross")
        else:
            for step in "6 Start:.04 2.2 @title Up:.023 .3 Circle:.024 3.5 @welcome".split():self.pad(step)
            if self.plan.o["opening"]:
                self.pick(1)
                time.sleep(3.2)
                self.pad("@bridge")
            self.key()
            self.key("Square")
            self.pick(5)
            self.pick(2 if self.plan.o["frequency"] else 1)
            self.key()
        if not self.wait(lambda:True,timeout=8):
            self.pad("@connection")
            raise RuntimeError("Companion link did not start")
        self.log("boot",seal=self.plan.seal)

    def action(self,label,keys,condition,*,confirm=False,timeout=4):
        # Rewind only on a failed controller sequence. Replays and failures
        # are recorded so that retry time is never mistaken for runner time.
        self.pad("F1:.04")
        for attempt in range(3):
            if attempt:
                self.retries+=1
                self.pad("F2:.04")
                time.sleep(.8)
                self.speed=1+attempt
                self.sync()
            self.key("Square")
            keys()
            if self.wait(condition,timeout,confirm):
                self.speed=1
                self.log(label)
                return
            self.pad("@retry-"+label+"-"+str(attempt))
            self.log("retry",target=label)
        raise RuntimeError("Stopped at "+label)

    def deck(self):
        if self.room==72:return
        if self.room==74:
            self.action("bridge",lambda:self.pick(0),lambda:self.room==72)
            return
        a=self.rooms[self.room]
        opt=self.plan.o
        home=4+int(contact(a)==self.room)+int(not opt["no_shops"] and AREAS[a].entry==self.room and AREAS[a].shop is not None)
        home+=int(opt["phs_anywhere"] and not opt["permanent_party"])
        home+=int(opt["save_anywhere"] and not opt["no_saving"])
        self.action("deck",lambda:self.pick(home),lambda:self.room==72)
    def travel(self,room):
        area=self.rooms[room]
        if self.room==room:return
        if self.rooms.get(self.room)!=area:
            self.deck()
            # Restore HP and MP at the bridge before each new area.
            if not self.plan.o["no_inns"]:
                self.key("Square")
                self.pick(6)
                self.key()
                time.sleep(.24)
            def fly():
                self.pick(0)
                origin=self.plan.routes[area].origin
                group=AREAS[origin].group
                groups=[g for g in GROUPS if any(AREAS[k].group==g for k in self.plan.routes)]
                self.pick(groups.index(group))
                ports=[k for k,a in AREAS.items() if k in self.plan.routes and a.group==group]
                self.paged(ports.index(origin),9)
            entry=AREAS[area].entry
            self.action("fly-"+area,fly,lambda:self.room==entry,timeout=6,
                        confirm=self.plan.o["entrances"]!="Vanilla" or self.plan.routes[area].shortcut)
            self.pad("@map-"+str(entry))
        if self.room!=room:
            slots=[r for r,_ in AREAS[area].rooms if r!=self.room]
            def explore():
                self.pick(1)
                self.pick(slots.index(room))
            self.action("field-"+str(room),explore,lambda:self.room==room,timeout=5)
            self.pad("@map-"+str(room))

    def collect(self,i):
        c=self.plan.checks[i]
        # WEAPON slots can give a relocated boss a much larger HP pool.
        # Fly back to the free infirmary even inside the same region.
        if c.kind=="boss" and c.area=="weapons":self.deck()
        self.travel(c.room)
        def take():
            self.pick(0)
            self.paged(self.rows[c.room].index(i),8)
            if c.kind=="game":
                if self.plan.o["minigames"]!="Optional":raise RuntimeError("Play required mini-games separately")
                self.pick(1)
            if c.kind=="puzzle":
                for _,index in puzzle_steps(self.plan,c.id.rsplit(".",1)[1]):self.pick(index)
            if c.kind in ("boss","arena"):
                self.pad("@fight-"+c.id)
                self.key()
                time.sleep(1.7)
            if c.kind=="shop" and self.plan.costs[c.id]:
                self.pad("@buy-"+c.id)
                self.key()
        battle=c.kind in ("boss","arena") or c.id in self.plan.traps
        self.action(c.id,take,lambda:self.done>>i&1,confirm=True,timeout=90 if battle else 5)
        if c.kind=="boss" and not self.flag(st.BOSSES_WON[self.plan.bosses[c.id]]):
            raise RuntimeError("Boss flag not recorded "+c.id)

    def report(self,key,terminal=False):
        area=GOALS[key].area
        self.travel(contact(area))
        goals=[g for g in self.plan.o["goals"] if GOALS[g].area==area]
        def submit():
            self.pick(2)
            self.pick(goals.index(key))
            self.pad("@report-"+key)
            self.pick()
            if terminal:
                for page in range(30):
                    if self.sync() and self.room==72 and self.flag(st.OPTION["credits"]):break
                    self.pad("@finish-"+str(page))
                    self.pick(1) # Down chooses Skip at the optional ending prompt.
        self.action("approved-"+key,submit,lambda:self.flag(st.VALIDATED[key]),confirm=True)

    def rumor(self,area):
        self.travel(contact(area))
        n=sum(GOALS[g].area==area for g in self.plan.o["goals"])+int(area=="crater" and self.plan.o["reward"]=="Black Materia")
        def listen():
            self.pick(2)
            self.pick(n)
            self.pad("@witness-"+area)
        self.action("heard-"+area,listen,lambda:self.flag(st.HEARD[area]),confirm=True)

    def witness(self,train=0,gear=False):
        from engine.walkthrough import walkthrough
        from drills import practice
        from loadout import equip,provision
        p=self.plan
        record=walkthrough(p)
        ids={c.id:i for i,c in enumerate(p.checks)}
        self.log("route",goals=record["goals"],steps=len(record["actions"]))
        def ready():
            nonlocal gear,train
            if gear:
                provision(self)
                equip(self)
                gear=False
            if train:
                practice(self,train)
                train=0
        for a in record["actions"]:
            kind=a["action"]
            area=a["area"]
            if kind=="collect":
                i=ids[a["check"]["id"]]
                if not self.done>>i&1 and (p.checks[i].kind in ("arena","boss") or p.checks[i].id in p.traps):
                    ready()
                if not self.done>>i&1:self.collect(i)
            elif kind=="visit":
                if not self.flag(st.VISITED[area]):self.travel(a["room"])
            elif kind=="rumor":
                if not self.flag(st.HEARD[area]):self.rumor(area)
            elif kind=="report":
                if a["goal"]=="heart":
                    ready()
                    return self.finish(heart=True)
                if not self.flag(st.VALIDATED[a["goal"]]):
                    self.report(a["goal"],terminal=a["reward"]=="Victory")
            elif kind=="final":
                ready()
                return self.finish()
            else:raise RuntimeError(kind)
        self.complete()

    def survey(self):
        p=self.plan
        while self.found<len(p.checks):
            known=set(p.party)|set(p.o["inventory"])
            for i,c in enumerate(p.checks):
                if self.done>>i&1:grant(known,p.rewards[c.id].name)
            choices=[(i,c) for i,c in enumerate(p.checks)
                     if not self.done>>i&1 and can_collect(p.o,c,known,p.routes)]
            if not choices:raise RuntimeError("No accessible check with live inventory")
            area=self.rooms.get(self.room)
            i,_=min(choices,key=lambda pair:(pair[1].room!=self.room,pair[1].area!=area,pair[0]))
            self.collect(i)
            area=self.rooms[self.room]
            if self.room==contact(area) and not self.flag(st.HEARD[area]):self.rumor(area)
        for a in p.routes:
            if not self.flag(st.HEARD[a]):self.rumor(a)
        expected={k:v for k,v in p.ceilings.items() if k not in ("heart","materia")}
        actual={k:self.word(st.COUNTS[k]) for k in expected}
        self.log("counters",observed=actual,expected=expected)
        if actual!=expected:raise RuntimeError("Objective counters diverged")
        for k in p.o["goals"]:
            if not self.flag(st.VALIDATED[k]):self.report(k)
        if self.reports!=24 or not self.flag(st.OPTION["completed"]):raise RuntimeError("Missing reports")
        if self.word(st.COUNTS["heart"])!=1:raise RuntimeError("Missing reward")

    def finish(self,heart=False):
        from gauntlet import snapshot
        self.travel(contact("crater"))
        initial=self.party
        snapshot(self.pad,self.profile)
        checkpoint=self.profile/"duckstation/savestates/savestate_1.sav"
        (self.profile/"before-final.sav").write_bytes(checkpoint.read_bytes())
        self.key("Square")
        self.pick(2)
        self.pick(0)
        if heart and not self.flag(st.VALIDATED["heart"]):
            self.pad("@report-heart")
            self.pick()
            self.key()
            self.key()
        time.sleep(2)
        self.pad("@final")
        self.key()
        time.sleep(3.5)
        self.pad("@safer")
        for _ in range(640):
            self.pad("Circle:.03")
            if not _%6:
                r=snapshot(self.pad,self.profile)
                if r[0x9d388+176] & 64:
                    break
        else:raise RuntimeError("No final credits")
        self.pad("@credits")
        # The ending returns to the bridge after the last message.
        for n in range(28):
            if self.sync() and self.room==72:break
            self.pick(1)
            self.pad("@credits"+str(n))
        if not self.wait(lambda:self.room==72,timeout=6,confirm=True):raise RuntimeError("Ending did not return")
        self.complete(initial)

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("--profile",required=True)
    cli.add_argument("--resume",action="store_true")
    cli.add_argument("--witness",action="store_true",help="Follow the computed route instead of a complete tour")
    cli.add_argument("--train",type=int,default=0,help="Before the first fight, earn this level in the crew quarters")
    cli.add_argument("--gear",action="store_true",help="Gather extra gear and use the original Equip menu")
    cli.add_argument("--equip",action="store_true",help="Use only gear already in the initial inventory")
    cli.add_argument("--interpreter",action="store_true")
    cli.add_argument("--speed",type=int,default=6)
    args=cli.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",args.profile):cli.error("Choose a local profile name")
    if args.equip and (args.gear or not args.witness):cli.error("Use --equip with --witness and without --gear")
    seed,settings=parse_envelope(json.loads((args.folder/"seed.json").read_text()))
    if not (args.witness or args.train) and settings!=generate(seed,qualification()).o:cli.error("Use the qualification settings")
    plan=generate(seed,settings)
    if plan.start!="Highwind" or plan.o["remember_cursor"]:
        cli.error("This controller expects a bridge start and default cursor")
    profile=ROOT/".tmp"/"duck"/args.profile
    source=profile/"duckstation/savestates/savestate_1.sav" if args.resume else None
    if profile.exists() and not args.resume:raise FileExistsError("Use a new test profile")
    cue=next(args.folder.glob("*.cue"))
    with launch(cue,slug=args.profile,speed=args.speed,state=source,interpreter=args.interpreter) as pad:
        game=Expedition(plan,profile,pad)
        game.boot(args.resume)
        if args.train and not args.witness:
            from drills import practice
            if args.gear:
                from loadout import equip
                equip(game)
            practice(game,args.train)
        elif args.witness:
            if args.equip:
                from loadout import equip
                equip(game)
            game.witness(args.train,args.gear)
        else:
            game.survey()
            game.finish()
if __name__=="__main__":main()
