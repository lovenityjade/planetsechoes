"""Navigation for the bridge, local routes, NPCs and the native field menu."""
from engine.data import AREAS, GROUPS, HEROES, SUPPORTS, TURKS, KEYS, VEHICLES
from engine.goals import GOALS
from engine.settings import stream
from . import state as st
from .vm import bit,add,setb,setw,number,party,jump,wait,movie,money
from .actions import heading,gate,show_contract,turn_in,line,fight
from .terrain import DECK
from .travel import board

def choose(s,title,rows,back,**kw):
    if len(rows)>11:raise ValueError("Too many choices for "+title)
    s.select(rows+[("Back",back)],title=heading(title),width=294,**kw)

def pages(s,key,title,rows,back,n=8):
    if not rows:s.label(key).message("No entries.").goto(back);return
    for i in range(0,len(rows),n):
        s.label(key if i==0 else f"{key}/{i}")
        extra=[]
        if i+n<len(rows):extra.append(("Next page",f"{key}/{i+n}"))
        if i:extra.append(("Previous page",key if i==n else f"{key}/{i-n}"))
        page=title+(f"  {1+i//n}/{1+(len(rows)-1)//n}" if len(rows)>n else "")
        choose(s,page,rows[i:i+n]+extra,back)

def settings(s,o,back):
    s.label("options")
    with s.test(st.OPTION["encounters"]):s.goto("enc/on")
    s.goto("enc/off")
    for state in ("on","off"):
        s.label("enc/"+state)
        rows=[("Encounters   "+state.upper(),"toggle"),("Game config","gamecfg"),("Web tracker","companion")]
        if not o["frequency"]:rows=rows[1:]
        choose(s,"Options",rows,back)
    s.label("toggle")
    bank,idx,n=st.OPTION["encounters"]
    s.emit(0x84,bank<<4,idx,n)
    with s.test(st.OPTION["encounters"]):s.emit(0x71,0).goto("options")
    s.emit(0x71,1).goto("options")
    s.label("gamecfg").emit(0x4a,0,0x49,0,9,0).goto("resume")
    s.label("companion")
    with s.test(st.COMPANION):s.goto("companion/off")
    choose(s,"Emulator log is OFF",[("Enable local output","companion/on")],"options")
    s.label("companion/on").emit(bit(*st.COMPANION)).goto("resume")
    s.label("companion/off")
    choose(s,"Emulator log is ON",[("Disable local output","companion/stop")],"options")
    s.label("companion/stop").emit(bit(*st.COMPANION,False)).goto("resume")

def flight(s,p,t):
    by_origin={r.origin:r for r in p.routes.values()}
    groups=[(group,"group/"+group) for group in GROUPS if any(AREAS[k].group==group for k in by_origin)]
    s.label("flight")
    choose(s,"Where to?",groups,"menu")
    for group,key in groups:
        rows=[(AREAS[k].name,"port/"+k) for k in AREAS if k in by_origin and AREAS[k].group==group]
        pages(s,key,group,rows,"flight",9)
        for _,slot in rows:
            source=slot.split("/")[1]
            route=by_origin[source]
            s.label(slot)
            gate(s,route.needs,key,route.trick if route.shortcut else "")
            s.emit(jump(*t.points[AREAS[route.target].entry])).goto("resume")
    s.label("world").emit(board()).goto("resume")

def contracts(s,p,back):
    rows=[(GOALS[g].name,"show/"+g) for g in p.o["goals"]]
    pages(s,"goals","Objectives",rows,back)
    for _,name in rows:
        g=name[5:]
        s.label(name)
        show_contract(s,p,g)
        with s.test(st.VALIDATED[g]):s.message("{GREEN}Approved{WHITE}")
        s.goto("goals")
    s.label("mission")
    reward="Black Materia" if p.o["reward"]=="Black Materia" else "Victory"
    if "heart" in p.o["goals"]:reward="Final battle"
    s.emit(number(3,st.REPORTS))
    s.message(heading("Mission "+p.seal)+"\nReport {NUM} / "+str(p.o["required"])+" of "+str(len(rows))+
              "\nReward  "+reward+"\nVisit each contact in person.")
    s.goto("goals")

def party_menu(s,p,back):
    o=p.o
    s.label("party")
    if o["permanent_party"]:
        s.message("Party is locked.").goto(back)
        return
    heroes=[h for h in HEROES if h not in o["excluded_characters"]]
    s.emit(setb(5,211,254),setb(5,212,254),setb(5,213,254))
    for i in range(o["party_size"]):
        key=f"select/{i}"
        s.label(key)
        rows=[(h,key+"/"+h) for h in heroes]
        if i:rows.append(("Finish","accept/"+str(i)))
        if o["sephiroth"]:
            with s.test(st.HERO["Sephiroth"]):
                choose(s,"Choose member "+str(i+1),[("Sephiroth",key+"/guest")]+rows,back)
        choose(s,"Choose member "+str(i+1),rows,back)
        if o["sephiroth"]:
            s.label(key+"/guest")
            with s.test(st.flag(232,10)):s.message("Fallen in battle.").goto(key)
            for q in range(i):
                with s.when(5,211+q,0,10):s.message("Already selected.").goto(key)
            s.emit(setb(5,211+i,10)).goto(f"select/{i+1}" if i+1<o["party_size"] else f"accept/{i+1}")
        for h in heroes:
            s.label(key+"/"+h)
            j=HEROES.index(h)
            with s.test(st.HERO[h],False):s.message("Not recruited.").goto(key)
            if h=="Aerith":
                with s.test(st.OWN["Fate"]):s.message("Aerith lives in our memories.").goto(key)
            if o["permadeath"]:
                with s.test(st.flag(232,j)):s.message("Fallen in battle.").goto(key)
            for q in range(i):
                with s.when(5,211+q,0,j):s.message("Already selected.").goto(key)
            s.emit(setb(5,211+i,j))
            s.goto(f"select/{i+1}" if i+1<o["party_size"] else f"accept/{i+1}")
    for i in range(o["party_size"]):
        s.label(f"accept/{i+1}").emit(0x0a,0x55,0x50,211,212,213,setb(3,st.PARTY_COUNT,i+1))
        s.emit(st.invoke(7))
        s.message("Party updated.").goto("resume")

def tracker_link(s,room):
    # A dedicated native overlay consumes the generated ledger, with a direct
    # per-field return so tracking never changes the player's location.
    s.label("ledger").emit(0x33,1,0x4a,0,setw(4,st.LAST_ROOM,room),
                           0x75,0x44,0x44,0,198,200,202,204,0x49,0,7,0).goto("resume")

def checkpoint(s,*,automatic=False):
    s.emit(0x33,1,0x4a,1,setb(3,227,0xa5),0x49,0,14,0)
    with s.when(3,227,1,1):
        if automatic:
            s.emit(bit(*st.SAVE_ERROR),bit(*st.DIRTY))
            s.message("Auto Save paused.\nCheck memory card 1 and file 15.\nRetry in Echoes.")
        else:s.message("Cannot save to file 15.\nCheck memory card 1 and\nleave a free block.")

def safe_stop(s,o,room):
    """Write at an unlocked safe landing only after progress, never mid-event.
    A full or removed card pauses attempts until the player opts to retry.
    """
    if o["no_saving"] or o["ironman"]:return
    with s.test(st.AUTOSAVE):
        with s.test(st.SAVE_ERROR,False):
            with s.test(st.DIRTY):
                with s.when(3,st.PENDING,0,0):
                    s.emit(setw(4,st.LAST_ROOM,room),bit(*st.DIRTY,False))
                    checkpoint(s,automatic=True)

# Fixed, voluntary encounters with unmodified rewards from the seed's SCENE.
# A zero step frequency or an isolated world must not cut off repeatable EXP.
DRILLS=((300,"MP"),(310,"Grunt"),(417,"Grenade Combatant"),(512,"Cokatolis"),
        (610,"Foulander"),(648,"Ancient Dragon"),(810,"Wolfmeister"),(900,"Iron Man"))
def practice(s,p):
    s.label("drills")
    if p.o["permadeath"]:
        warning="Death is permanent here too."
    elif p.o["no_escape"]:
        warning="You cannot escape."
    else:
        warning="These are real battles."
    s.ask(["Choose opponent","Back"],title=heading(warning))
    with s.when(5,240,1,1):s.goto("menu")
    choose(s,"Battle practice",[(label,"spar/"+str(n)) for n,label in DRILLS],"menu")
    for n,_ in DRILLS:
        s.label("spar/"+str(n)).emit(setb(3,219,0),setb(3,225,0))
        fight(s,p,n,"resume",escape=True)
        s.goto("resume")
    if not p.o["no_inns"]:
        s.label("recover").emit(0x3f).message("Ready for another round!").goto("resume")

def save_menu(s,o):
    s.label("save")
    if o["ironman"]:
        s.select([("Save and quit","suspend"),("Cancel","resume")],title=heading("Ironman  -  One resume"),
                 default=1,remember=False)
        s.label("suspend")
        checkpoint(s)
        with s.when(3,227,0,1):
            s.message("Suspended in file 15.\nSelect Continue to resume once.")
            s.emit(0xff)
    elif not o["no_saving"]:s.emit(0x49,0,14,0)
    s.goto("resume")

def bridge(s,p,t):
    o=p.o
    s.label("menu").emit(0x33,1,0x4a,1,st.show("checks"))
    rows=[("Fly to a destination","flight"),("World map","world"),("Tracker","ledger"),
          ("Mission briefing","mission"),("Party","party"),("Options","options")]
    if not o["no_inns"]:rows.append(("Restore HP and MP","rest"))
    if not o["no_saving"]:rows.append(("Suspend" if o["ironman"] else "Save","save"))
    rows.extend([("Crew quarters","quarters"),("Return to deck","resume")])
    s.select(rows,title=heading("Highwind  {NUM}/"+str(len(p.checks))),width=294)
    flight(s,p,t)
    contracts(s,p,"menu")
    party_menu(s,p,"menu")
    settings(s,o,"menu")
    tracker_link(s,72)
    save_menu(s,o)
    s.label("rest").emit(0x3f).message("Ready for takeoff!").goto("resume")
    s.label("quarters").emit(jump(*t.points[74])).goto("resume")

def local_menu(s,p,t,room,area,ix):
    o=p.o
    a=AREAS[area]
    here=[(i,p.checks[i]) for i in ix if p.checks[i].room==room]
    rows=[("Inspect this room","inspect"),("Explore "+a.name,"routes")]
    if room==contact(area):rows.append(("Talk to "+a.npc,"contact"))
    if room==a.entry and a.shop is not None and not o["no_shops"]:rows.append(("Shop","shop"))
    rows.append(("Tracker","ledger"))
    if o["phs_anywhere"] and not o["permanent_party"]:rows.append(("Party","party"))
    rows.append(("Options","options"))
    if o["save_anywhere"] and not o["no_saving"]:rows.append(("Suspend" if o["ironman"] else "Save","save"))
    rows.append(("Return to Highwind","home"))
    s.label("menu").emit(0x33,1,0x4a,1)
    if o["chest_counter"]:
        s.emit(setb(5,209,0))
        for i in ix:
            if p.checks[i].kind=="chest":
                with s.test(st.done(i),False):s.emit(add(5,209))
        s.emit(number(5,209))
        title="Chests left  {NUM}"
    else:title=a.name
    choose(s,title,rows,"resume")
    actions=[]
    for i,c in here:
        prefix={"ground":"Pick up", "chest":"Open chest","recruit":"Meet a traveler","boss":c.label,
                "npc":"Local mission","shop":"Special stock"}.get(c.kind,c.label)
        actions.append((prefix,c.id))
    if room==contact(area):actions.append((a.npc,"contact"))
    if room==226 and o["bike"]:actions.append(("Motorcycle escape","motorcycle"))
    if room==648 and not o["legends"]:actions.append(("The forgotten prayer","fate"))
    if room==489 and o["date"]:actions.append(("Gondola","date"))
    if room==345:actions.append(("Chocobo stables","breed"))
    if room==511 and o["minigames"]!="None":actions.append(("Practice race","practice-race"))
    if room==311 and o["zack_prayer"]:actions.append(("A familiar voice","Zack"))
    if room==181 and o["zack_prayer"] and not o["legends"]:actions.append(("Flower bed","Ghost"))
    for name,key in p.secrets.items():
        if area==key and room==a.entry and name not in ("Zack","Ghost"):actions.append(("Look around","hidden/"+name))
    if room==a.entry and o["test_zero"] and area=="prison":actions.append(("Test 0","test"))
    pages(s,"inspect",a.name,actions,"menu")
    s.label("routes")
    places=[(text,f"room/{n}") for n,text in a.rooms if n!=room]
    choose(s,a.name,places,"menu")
    for _,label in places:
        s.label(label)
        dest=int(label.split("/")[1])
        s.emit(jump(*t.points[dest])).goto("resume")
    s.label("home").emit(jump(*DECK)).goto("resume")
    if o["phs_anywhere"] and not o["permanent_party"]:party_menu(s,p,"menu")
    save_menu(s,o)
    if room==a.entry and a.shop is not None and not o["no_shops"]:
        s.label("shop").emit(0x49,0,8,a.shop).goto("resume")
    settings(s,o,"menu")
    tracker_link(s,room)

def contact(key):
    # Bugenhagen takes the Planet Shards in the observatory, never at a distance.
    return 541 if key=="cosmo" else AREAS[key].entry


def contact_menu(s,p,t,key):
    a=AREAS[key]
    opts=p.o
    s.label("contact").emit(0x33,1,0x4a,1)
    rows=[(GOALS[g].name,"turn/"+g) for g in opts["goals"] if GOALS[g].area==key]
    if key=="crater" and opts["reward"]=="Black Materia":rows.append(("Heart of the Crater","final"))
    if opts["rumors"] or opts["hints"]:rows.append(("Rumors","rumor"))
    if key in ("bone","tower","nibel","rocket") and p.puzzles:rows.append(("Notice board","clues"))
    if not opts["no_inns"] and a.shop is not None:rows.append(("Rest here","sleep"))
    if key=="highway" and opts["bike"]:rows.append(("Motorcycle escape","motorcycle"))
    if key!="cosmo" and any(c.id==key+".npc.0" for c in p.checks):rows.append(("Local mission",key+".npc.0"))
    choose(s,a.npc,rows,"resume")
    for goal in opts["goals"]:
        if GOALS[goal].area==key:
            s.label("turn/"+goal)
            turn_in(s,p,goal,"resume",t.points[768])
    if key=="crater" and opts["reward"]=="Black Materia":
        s.label("final")
        gate(s,["Black Materia"],"resume")
        with s.test(st.OPTION["completed"],False):s.message("File the last report first.").goto("resume")
        s.emit(jump(*t.points[768])).goto("resume")
    if opts["rumors"] or opts["hints"]:
        s.label("rumor")
        with s.test(st.HEARD[key],False):s.emit(bit(*st.HEARD[key]),st.plus("rumors"))
        s.message(heading("Rumor")+"\n"+p.rumors[key]).goto("resume")
    s.label("sleep").emit(0x3f).message("Rest well.").goto("resume")
    s.label("clues")
    for k,answer in p.puzzles.items():
        if {"safe":"nibel","piano":"nibel","dig":"bone","rocket_code":"rocket","password":"tower"}[k]==key:
            s.message(heading(k.replace("_"," ").title())+"\n"+"  ".join(answer))
    s.goto("resume")

