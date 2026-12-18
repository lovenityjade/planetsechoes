"""Compile one-time rewards, counters, recruits, puzzles and objective turn-ins."""
import textwrap
from engine.data import HEROES,SUPPORTS,KEYS,CARDS,HUGE,VEHICLES,RELICS,ALL_ITEMS,MATERIA,AREAS,BOSSES,WEAPONS,JENOVA,PAGODA
from engine.goals import GOALS
from engine.logic import GAMES
from engine.settings import stream
from .vm import Script,add,addw,bit,setb,setw,jump,number,party,wait,battle,movie,game,item,materia,money,u16
from . import state as st

from .equipment import EXTRA,progression
def line(s,width=30):
    return "\n".join(textwrap.wrap(s,width,break_long_words=False))

def heading(s):return "{CYAN}"+s+"{WHITE}"

def start_party(s,plan):
    o=plan.o
    ids=[HEROES.index(n) for n in plan.party]
    mask=1023
    if o["no_equipment"] or o["chair_only"]:mask&=~8
    if o["no_materia"]:mask&=~6
    if o["no_limits"]:mask&=~64
    # The native PHS slot now opens Echoes. Standard saves keep their own
    # entry. One-use suspends must pass through the field checkpoint.
    if o["no_saving"] or o["ironman"]:mask&=~512
    s.emit(st.clear(plan.digest,o["encounters"]=="On" and o["frequency"]>0),st.race_start(plan),party(ids))
    # New Game already has Cloud in the first slot. PRTYE keeps returning
    # members ahead of new ones. Apply the field order as in Echoes → Party.
    if 0 in ids[1:]:s.emit(st.invoke(7))
    s.emit(setw(2,28,mask),setw(2,30,0),bit(1,69,0),setb(3,st.PARTY_COUNT,len(ids)),
           setw(2,0,1570),bit(13,133,3),bit(13,133,6),bit(13,91,7,False))
    s.emit(setb(13,30,1))  # default Select arrows on
    if o["auto_save"]:s.emit(bit(*st.AUTOSAVE))
    for i,n in enumerate(HEROES):
        s.emit(0xcd,int(n in plan.party),i,0xcf,i)
        if n in plan.party:s.emit(bit(*st.HERO[n]),st.plus("roster"))
    for k in sorted(o["inventory"]):
        if k in st.OWN:own(s,k)
    s.emit(0x3f,st.invoke(4))

def refresh(s,o):
    s.emit(st.invoke(2))
    if o["permadeath"] or not o["legends"]:
        with s.when(3,st.GAME_OVER,0,1):s.emit(0xff)
        with s.when(3,st.REFORM,0,1):
            s.emit(0x0a,0x33,0x30,240,241,242,setb(3,st.REFORM,0))

def own(s,k):
    if k not in st.OWN:return
    with s.test(st.OWN[k],False):
        s.emit(bit(*st.OWN[k]))
        if k in KEYS:s.emit(st.plus("keys"))
        if k in HUGE:s.emit(st.plus("huge"))
        if k in VEHICLES:s.emit(st.plus("vehicles"))
        if k in RELICS:s.emit(st.plus("relics"))
        if k in st.SPELL:s.emit(st.plus("summons"))
        if k in HEROES:s.emit(st.plus("roster"))
        if k=="Black Materia":s.emit(st.plus("heart"))

def recruit(s,plan,name):
    hero=HEROES.index(name)
    s.emit(setb(3,st.RECIPIENT,hero),st.invoke(3))
    with s.test(st.HERO[name]):
        s.message(name+"  -  Reinforcement\nSTR and VIT +5  (max 255)")
    with s.test(st.HERO[name],False):
        own(s,name)
        s.emit(0xcd,1,hero,0xcf,hero)
        if not plan.o["skip_naming"] and name!="Aerith":s.emit(0x49,0,6,hero)
        with s.when(3,st.PARTY_COUNT,3,plan.o["party_size"]):
            s.emit(0xc8,hero,add(3,st.PARTY_COUNT))
        s.message("{GREEN}"+name+" joined!{WHITE}")

def give(s,plan,r):
    k=r.name
    if k in HEROES:
        recruit(s,plan,k)
        return
    if k=="Vehicle":
        # Reverse iteration prevents one pickup unlocking several tiers.
        for i in reversed(range(4)):
            with s.word(4,st.COUNTS["vehicles"],0,i):
                own(s,VEHICLES[i])
                s.message("Obtained "+VEHICLES[i]+"!")
        return
    if k=="Planet Shard":
        s.emit(st.plus("shards"),st.show("shards"))
        s.message("{YELLOW}Planet Shard{WHITE}  x{NUM}")
        return
    if k=="Progressive Gear":
        steps=progression(plan.o)
        for i,(gear,ids) in enumerate(steps):
            with s.when(3,st.GEAR,0,i):
                for n in ids:s.emit(item(n))
                desc="\nNew weapons for the crew." if gear.startswith("Weapon kit") else ""
                s.message("Obtained "+gear+"!"+desc)
        s.emit(add(3,st.GEAR))
        with s.when(3,st.GEAR,4,len(steps)):s.emit(setb(3,st.GEAR,len(steps)-4))
        return
    if k=="Figurine":
        s.emit(item(95),add(3,st.FIGURES))
    elif r.kind=="materia":
        ap=0xffffff if plan.o["materia_level"]=="Instant" and MATERIA[k]!=44 else 0
        s.emit(materia(MATERIA[k],ap),st.plus("materia"))
    elif r.kind=="item":s.emit(item((ALL_ITEMS|EXTRA)[k],r.qty))
    elif r.kind=="gil":s.emit(money(r.qty))
    elif r.kind=="empty":
        s.message("The chest is empty.")
        return
    own(s,k)
    if k in SUPPORTS:
        s.message("{GREEN}"+k+" joined AVALANCHE!{WHITE}\nSupport available in battle.")
    else:s.message("Received {YELLOW}"+r.label()+"{WHITE}")

def tally(s,plan,c,index):
    s.emit(bit(*st.done(index)),st.plus("checks"),bit(*st.DIRTY))
    link={"chest":"chests","ground":"ground","npc":"reports","arena":"battle","game":"games","boss":"bosses"}
    if c.kind in link:s.emit(st.plus(link[c.kind]))
    if c.kind=="boss":
        actual=plan.bosses[c.id]
        with s.test(st.BOSSES_WON[actual],False):
            s.emit(bit(*st.BOSSES_WON[actual]))
            if actual in WEAPONS:s.emit(st.plus("weapons"))
            if actual in JENOVA:s.emit(st.plus("jenova"))
        if c.guardian in PAGODA:s.emit(st.plus("pagoda"))
        if c.guardian in (324,364):s.emit(st.plus("reactors"))
        if c.area=="raid":s.emit(st.plus("midgar"))

def fight(s,plan,formation,leave,*,escape=False,reference=0):
    flags=0 if escape else 8
    if plan.o["skip_fanfare"]:flags|=0x110
    if formation in BOSSES or formation==924:
        level,hp=plan.references.get(reference or formation,(0,0))
        s.emit(setb(3,218,1),setb(3,219,level),setw(4,220,hp),setw(4,222,hp>>16))
    s.emit(0x22,flags.to_bytes(4,"little"),battle(formation),0x23,6,228)
    s.emit(setb(3,218,0),0x80,0x33,219,225)
    if plan.o["permadeath"]:refresh(s,plan.o)
    # The US main loop tests bit 3 for escape and bit 0 for defeat.
    # A real L1+R1 escape leaves 0008 in the result at 800707be.
    with s.word(6,228,6,9):
        if not escape:s.message("Battle not won. Try again.")
        s.goto(leave)

def gate(s,keys,failure,trick="",simulated=False):
    for k in keys:
        with s.test((st.SIMULATED if simulated else st.OWN)[k],False):
            if trick:
                s.message("Shortcut available\n{YELLOW}"+trick+"{WHITE}")
            else:s.message("Requires {YELLOW}"+k+"{WHITE}").goto(failure)

def puzzle_steps(plan,key):
    choices=plan.puzzles[key]
    rng=stream(plan.digest,"clue/"+key)
    values={"safe":[str(i) for i in range(5,100)],"piano":["Do","Re","Mi","Fa","Sol","La","Si"],
            "password":["Mako","Reactor","Core","Midgar","Hojo","President"],
            "rocket_code":["Circle","Square","Cross","Triangle"],"dig":["North","South","East","West"]}[key]
    for n in choices:
        options=rng.sample([x for x in values if x!=n],3)+[n]
        rng.shuffle(options)
        yield options,options.index(n)

def puzzle(s,plan,key,leave):
    choices=plan.puzzles[key]
    for i,(options,answer) in enumerate(puzzle_steps(plan,key)):
        s.ask(options+["Cancel"],title=heading(f"Step {i+1} of {len(choices)}"))
        with s.when(5,240,1,answer+1):
            s.message("Try the local notice board.").goto(leave)

def charge(s,plan,c,leave):
    amount=plan.costs[c.id]
    if not amount:return
    s.ask([f"Buy for {amount} gil","Cancel"],title=heading("Special stock"))
    with s.when(5,240,1,1):s.goto(leave)
    s.emit(0x3b,0x66,222,224)
    with s.word(6,224,0,0):
        with s.word(6,222,3,amount):
            # Each unclaimed special has its own non-transferable advance,
            # including optional stock under a 100% check requirement.
            s.message("The crew covered the shortfall.\nThis grant is good here only.")
            s.emit(money(amount))
    s.emit(money(-amount))

def encounter_reference(c):
    """Use a local benchmark for a boss that came from a trapped chest."""
    if c.guardian:return c.guardian
    if c.kind!="chest":return 0
    a=AREAS[c.area]
    # Don't give a pickup the million HP of Emerald's optional arena.
    ordinary=[n for n in a.bosses if n not in WEAPONS]
    return ordinary[0] if ordinary else (324,480,619,743)[a.level-1]

def check(s,plan,index,landing,leave):
    c=plan.checks[index]
    label=c.id
    s.label(label)
    with s.test(st.done(index)):s.message("Already completed.").goto(leave)
    gate(s,c.needs,leave)
    if c.kind=="puzzle":puzzle(s,plan,c.id.rsplit(".",1)[1],leave)
    if c.kind=="shop":charge(s,plan,c,leave)
    formation=plan.traps.get(label) or plan.bosses.get(label)
    if c.kind=="arena":
        arena_index=int(label.rsplit(".",1)[1])-1
        formation=plan.arena[arena_index]
    if formation is not None:
        if c.kind in ("boss","arena"):
            s.ask(["Fight","Later"],title=heading(BOSSES.get(formation,c.label)))
            with s.when(5,240,1,1):s.goto(leave)
        else:s.message("An ambush!")
        fight(s,plan,formation,leave,reference=encounter_reference(c))
    if c.kind=="game":
        mode=GAMES[c.label]
        if plan.o["minigames"]=="Optional":
            s.ask(["Play","Skip","Cancel"],title=heading(c.label))
            with s.when(5,240,0,3):s.goto(leave)
            with s.when(5,240,0,2):s.goto("finish/"+label)
        if mode==1:s.emit(st.invoke(10))
        # The Gold Saucer snowboard has an immediate Exit command. The
        # original descent from Icicle has no quit menu and ends at the lake.
        launch=2 if mode==6 and plan.o["minigames"]=="Required" else mode
        s.emit(setb(3,st.PENDING,mode+1),game(launch,landing,128 if mode==3 else 0))
        s.goto(leave)
        s.label("finish/"+label).emit(setb(3,st.PENDING,0))
    if c.kind=="npc":s.message(line("Thank you for helping us keep this place safe."))
    tally(s,plan,c,index)
    give(s,plan,plan.rewards[label])
    s.goto(leave)


def show_contract(s,plan,goal,*,npc=True):
    g=GOALS[goal]
    lines=[heading(g.name)]
    for i,(k,n) in enumerate(plan.targets(goal).items()):
        s.emit(st.show(k,i))
        lines.append((GOALS[k].name+"  " if goal=="hybrid" else "Progress  ")+"{NUM} / "+str(n))
    if npc:lines.extend([g.npc,AREAS[g.area].name])
    s.message("\n".join(lines))

def turn_in(s,plan,goal,leave,ending):
    g=GOALS[goal]
    with s.test(st.VALIDATED[goal]):
        if goal=="heart":
            s.emit(jump(*ending))
        s.message(g.name+"\n{GREEN}Already approved.{WHITE}").goto(leave)
    with s.test(st.OPTION["completed"]):
        s.message("All required reports are in.").goto(leave)
    for k,n in plan.targets(goal).items():
        with s.word(4,st.COUNTS[k],3,n):
            show_contract(s,plan,goal,npc=False)
            s.goto(leave)
    s.ask(["Report completion","Later"],title=heading(g.name))
    with s.when(5,240,1,1):s.goto(leave)
    s.emit(bit(*st.VALIDATED[goal]),bit(*st.DIRTY),add(3,st.REPORTS),number(3,st.REPORTS))
    s.message("{GREEN}Report approved!{WHITE}\nObjectives  {NUM} / "+str(plan.o["required"]))
    with s.when(3,st.REPORTS,4,plan.o["required"]):
        s.emit(bit(*st.OPTION["completed"]))
        if goal=="heart":
            s.message("The way to the crater is open.").emit(jump(*ending))
        elif plan.o["reward"]=="Black Materia":
            own(s,"Black Materia")
            s.message("{YELLOW}Black Materia{WHITE} obtained!\nTalk to the expedition chief\nin the Northern Cave.")
        else:
            s.emit(bit(*st.OPTION["victory"]),jump(*ending))
    s.goto(leave)

