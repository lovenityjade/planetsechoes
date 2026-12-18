"""Special encounters, story beats, short credits and the single-disc finale."""
from engine.data import HEROES,TURKS,AREAS
from engine.settings import stream
from .vm import Script,bit,number,party,jump,wait,movie,item,add,setb,addw,setw,u16,game
from . import state as st
from .actions import heading,gate,fight,line,refresh
from .terrain import DECK

def optional_movie(s,n,label,tag):
    s.ask(["Play","Skip"],title=heading(label))
    with s.when(5,240,0,1):s.emit(movie(n))

def extras(s,p,t,room,key):
    o=p.o
    if room==226 and o["bike"]:
        s.label("motorcycle")
        optional_movie(s,30,"Motorcycle escape","bike")
        s.goto("resume")
    if room==648 and not o["legends"]:
        s.label("fate")
        with s.test(st.OWN["Fate"]):s.message("The water is still.").goto("resume")
        gate(s,["Aerith"],"resume")
        if o["permadeath"]:
            with s.test(st.flag(232,3)):s.message("Aerith lives in our memories.").goto("resume")
        with s.when(3,st.PARTY_COUNT,5,1):
            s.message("Bring another companion.").goto("resume")
        optional_movie(s,50,"A prayer for the Planet","fate")
        s.emit(bit(*st.OWN["Fate"]),0xc9,3,0xcd,0,3)
        refresh(s,o)
        optional_movie(s,51,"Farewell","funeral")
        s.goto("resume")
    if room==489 and o["date"]:
        gondola(s,p)
    if room==345:stables(s,o)
    if room==511 and o["minigames"]!="None":
        s.label("practice-race").emit(st.invoke(10))
        s.select([("Start","begin-race"),("Back","resume")],title=heading("Practice  -  Short course"))
        s.label("begin-race").emit(game(1,t.points[511])).goto("resume")
    if room==311 and o["zack_prayer"]:
        s.label("Zack").emit(bit(*st.OWN["Zack"])).message("Zack\nI shall pray for you when\nthe time comes.").goto("resume")
    if room==181 and o["zack_prayer"] and not o["legends"]:
        s.label("Ghost")
        gate(s,["Fate"],"resume")
        s.emit(bit(*st.OWN["Ghost"])).message("A familiar face in the flowers...").goto("resume")
    if room!=AREAS[key].entry:return
    if key=="prison" and o["test_zero"]:
        s.label("test")
        fight(s,p,0,"resume",escape=True)
        s.goto("resume")
    for name,destination in p.secrets.items():
        if key!=destination or name in ("Zack","Ghost"):continue
        s.label("hidden/"+name)
        if name=="Sephiroth":
            with s.test(st.HERO[name]):
                s.message("The Planet is calling.").goto("resume")
            with s.when(3,st.FIGURES,3,5):s.message("Five figures stand together.\nSomething is missing.").goto("resume")
            s.emit(st.invoke(6),0xcd,1,10,0xcf,10)
            with s.when(3,st.PARTY_COUNT,3,o["party_size"]):
                s.emit(0xc8,10,add(3,st.PARTY_COUNT),st.invoke(5))
            s.message("Sephiroth joined you!").goto("resume")
        elif name in TURKS:
            s.emit(bit(*st.HERO[name]))
            for hero in TURKS:
                with s.test(st.HERO[hero],False):
                    s.message(name+"\nSearch for the other Turks.").goto("resume")
            s.message(name+"\nShinra hired our clones!\nThe real Turks are yours.")
            s.emit(bit(*st.OPTION["reveal"])).goto("resume")
        elif name=="Silver Chocobo":
            gate(s,["Silver Feather"],"resume")
            with s.test(st.OWN[name],False):s.emit(item(6,5),bit(*st.OWN[name]))
            s.message("A silver flash! Kweh!").goto("resume")

def ending(s,p,t):
    o=p.o
    s.emit(0x33,1,0x4a,1)
    with s.test(st.OPTION["victory"]):s.goto("credits")
    with s.test(st.OPTION["completed"],False):s.emit(jump(*DECK))
    gate(s,["Black Materia"],"return")
    if o["showdown"]:gate(s,["Cloud"],"return")
    s.ask(["Fight Sephiroth","Return to Highwind"],title=heading("Heart of the Crater"))
    with s.when(5,240,1,1):s.goto("return")
    if o["showdown"]:
        s.emit(st.invoke(12))
        with s.when(3,251,0,1):
            s.message("Revive Cloud before the duel.").goto("return")
        s.emit(party([0]),setb(3,st.PARTY_COUNT,1))
    fight(s,p,924,"restore" if o["showdown"] else "return")
    s.emit(bit(*st.OPTION["victory"]))
    if o["showdown"]:
        s.label("restore").emit(0x0a,0x33,0x30,248,249,250,st.invoke(13))
        with s.test(st.OPTION["victory"],False):s.goto("return")
    total=len(p.checks)
    s.label("credits")
    with s.test(st.OPTION["credits"],False):
        s.emit(setw(4,196,total),0x5f,bit(*st.OPTION["credits"]),bit(*st.DIRTY))
    s.message("{CYAN}Planet's Echoes{WHITE}\nSeed "+p.seal+"\nCreated by TheLovenityJade")
    s.message(heading("With thanks")+"\nFFVII PS1 decomp team\nQhimm and FF7 Technical Wiki\nff7tools and Makou Reactor")
    s.message(heading("Inspired by")+"\nFree Enterprise\nWorlds Collide\nA Link to the Past Randomizer")
    for name in HEROES:
        if name in o["excluded_characters"]:continue
        with s.test(st.HERO[name],False):s.message(name+" never joined the crew.")
    for key in o["goals"]:
        with s.test(st.VALIDATED[key],False):
            from engine.goals import GOALS
            s.message(GOALS[key].name+"\nReport missed.")
    s.emit(st.show("roster",0),st.show("bosses",1),st.show("visits",2),number(3,st.REPORTS,3))
    s.message(heading("Expedition record")+"\nHeroes  {NUM}\nBosses  {NUM}\nRegions  {NUM}\nReports  {NUM}")
    s.emit(st.show("checks",0),number(4,192,1),number(3,194,2),number(3,195,3),
           number(4,188,4),number(3,190,5),number(3,191,6))
    s.message(heading("Final results")+"\nChecks  {NUM} / "+str(total)+"   {NUM}.{NUM}{NUM}%\nTime  {NUM}h {NUM}m {NUM}s")
    if o["ending"]:
        s.ask(["Watch the ending","Skip"],title=heading("The Planet answers"))
        with s.when(5,240,0,1):s.emit(0x49,0,5,0)
    s.message(heading("The End")+"\nThank you for playing!")
    s.label("return").emit(jump(*DECK))


BIRDS=("Kweh","Coco","Mint","Tide","Dusk","Sunny")
COATS=("Yellow","Yellow","Green","Blue","Black","Gold")

def racing_coat(field):
    """Run the original Highwind stall's colour effect on the chosen bird."""
    # The two yellows share one clip. Follow with green, blue, black
    # and gold. Only the KAWAI commands and their wait are retained.
    clips=[]
    for i in range(len(field.old)):
        if not field.old.startswith(b"\x28\x18\x06",i):continue
        if field.old.startswith(b"\x28\x04\x06\x01\x29",i+27):
            clips.append(field.old[i:i+32])
    if field.name!="FSHIP_5" or len(clips)!=5:
        raise ValueError("Unexpected Highwind chocobo colours")
    s=Script(field.text)
    for rider,clip in enumerate(clips[1:],3):
        with s.when(3,87,0,rider):s.emit(clip).goto("ready")
    s.emit(clips[0]).label("ready")
    return s.build()

def meet_racer(s):
    # Observing the hold must never start breeding or change the race entry.
    s.label("chocobo")
    for i,(name,coat) in enumerate(zip(BIRDS,COATS)):
        with s.when(3,87,0,i+1):
            s.emit(number(14,68+2*i))
            s.message(heading(name+"   "+coat)+"\nStamina  {NUM}\nWark!").goto("resume")
    s.message("Wark!").goto("resume")

def stables(s,o):
    names,colors=BIRDS,COATS
    lineage=("Kweh and Coco","Kweh and Coco","Mint and Tide","Dusk and Coco")
    s.label("breed").emit(st.invoke(8),number(3,89))
    s.select([("Breed","pair"),("Choose a racer","choose-bird"),("Back","resume")],
             title=heading("Stables   {NUM} / 6"))
    s.label("pair")
    with s.when(3,89,0,6):
        s.message("All six stalls are full.").goto("breed")
    with s.when(3,86,1,0):
        s.emit(number(3,86)).message("Time to rest! Battles left  {NUM}").goto("breed")
    for i,pair in enumerate(lineage,2):
        with s.when(3,89,0,i):
            s.ask(["Breed","Back"],title=heading(pair))
            with s.when(5,240,1,1):s.goto("breed")
            s.emit(st.invoke(9),bit(*st.DIRTY))
            s.message("Kweh! A new "+colors[i].lower()+" chocobo!\n"+names[i]+" is ready to race.").goto("breed")
    s.goto("resume")
    s.label("choose-bird")
    for i in range(2,7):
        with s.when(3,89,0,i):
            s.select([(names[k]+"   "+colors[k],f"bird/{k}") for k in range(i)]+[("Back","breed")],
                     title=heading("Choose a chocobo"))
    s.goto("resume")
    for k in range(6):
        s.label(f"bird/{k}").emit(setb(3,87,k+1),bit(*st.DIRTY),number(14,68+2*k))
        s.message(names[k]+"   "+colors[k]+"\nStamina  {NUM}"+
                  ("\nVisit Chocobo Square to race." if o["minigames"]!="None" else "")).goto("breed")


def gondola(s,p):
    from .models import PARTY_BCX
    lines=(
        "You know, I almost forgot\nwhat it was like to sit still.",
        "Marlene would love this.\nCan we go around again?",
        "No promises tonight.\nLet's just watch the lights.",
        "Pick one light. Now try to\nkeep an eye on it all the way\naround. Hard, isn't it?",
        "From here, even the Saucer\nlooks like a constellation.",
        "If I look down, I'm gonna...\nHey, is that a materia shop?",
        "Your fortune? A quiet night.\nFor once, I hope I'm right.",
        "It was dark when I closed\nmy eyes. Look at it now.",
        "Wonder who built this thing.\nThat's a fine bit of work.")
    props=[j+10 for j,c in enumerate(c for c in p.checks if c.room==489 and c.kind in ("ground","chest"))]
    s.label("date")
    for j in range(9):
        name=HEROES[j]
        if name in p.o["excluded_characters"]:continue
        with s.when(3,93,0,j+1):
            with s.when(3,9,1,j):
                with s.test(st.flag(232,j),False):
                    if j==3:
                        with s.test(st.OWN["Fate"],False):s.goto("ride/"+name)
                    else:s.goto("ride/"+name)
    s.message("Come back with a friend.").goto("resume")
    for j,name in enumerate(HEROES):
        if name in p.o["excluded_characters"]:continue
        actor=PARTY_BCX[j]+1
        s.label("ride/"+name)
        for prop in props:s.emit(0x03,prop,0x42)
        s.emit(0x03,actor,0x42,wait(6))
        s.message(heading(name)+"\n"+lines[j],top=154)
        s.emit(0x03,actor,0x43).goto("lights")
    s.label("lights")
    optional_movie(s,6,"The lights of Gold Saucer","saucer")
    for prop in props:s.emit(0x03,prop,0x43)
    s.emit(bit(*st.OPTION["date"])).goto("resume")

