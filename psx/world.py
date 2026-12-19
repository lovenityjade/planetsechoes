"""Compile a self-contained adventure from the authenticated North American fields."""
from collections import defaultdict
import struct,sys
from engine.data import AREAS, HEROES, BATTLE_LOBBY
from engine.plan import Plan,generate
from engine.rooms import title as room_title,ship_rooms
from engine.settings import stream
from .vm import Script,wait,jump,add,setb,setw,bit,place,u16,number
from . import state as st,travel,menus,events,actions,atlas,ledger,legends,paths
from .terrain import DECK,Terrain,Mesh,connect,marker,gates,TREASURES
from .layout import Layout
from .native import patch_field
from .ladder import CLIMBERS,VILLAGE
from .models import Cast,PARTY_BCX,party_models,CONTACTS,CHEST,ORB,POTION

def theme(field):
    return next((x for x in field.ev.extras if x[:4]==b"AKAO" and len(x)>80),None)

def music(field,key,plan,alternatives):
    song=theme(field)
    if plan.o["random_music"] and alternatives:
        song=stream(plan.o["cosmetic_seed"] or plan.digest,"music/"+key).choice(alternatives)
    if not song:song=alternatives[0]
    field.ev.extras=[song]

def controller(s,location,o,*,allow_gates=False):
    out=Script(s.texts)
    out.emit(0x43,s.string(location),0x71,1,0xd2,int(not allow_gates),0x33,0,0x4a,0,0xf0,0)
    if o["sephiroth"]:out.emit(st.invoke(5))
    if o["frequency"]:
        with out.test(st.OPTION["encounters"]):out.emit(0x71,0)
    return out.build()

def player(field,plan):
    for i in range(9):
        init=bytes([0xa1,i,0xa0,PARTY_BCX.index(i)])
        field.actor(i+1,init)

def npc(field,i,point,command,*,opened=None,chest=False,on_load=b''):
    talk_range=max(48,min(720,field.ev.scale//2))
    # Stationary actors never take a walking step to update their Z.
    # Mesh.target returns the centroid of the chosen triangle.
    data=field.map.sections[1]
    z=round(sum(struct.unpack_from("<h",data,8+24*point[2]+8*n)[0] for n in range(3))/3)
    init=bytes([0xa1,i])+place(*point,z=z)+bytes([0xd6,0])+u16(talk_range)+bytes([0xc7,1,0x7e,0,0xa4,1])
    s=Script(field.text)
    s.emit(on_load).label("loop")
    if opened:
        if chest:s.emit(0xbc,0,0,0,1)
        with s.test(opened):s.goto("done")
        s.label("monitor").emit(wait(2))
        with s.test(opened,False):s.goto("monitor")
        if chest:s.emit(0xbc,0,0,29,1)
        s.label("done").emit(0x7e,1)
        if chest:s.emit(0xbc,0,29,29,1)
        else:s.emit(0xa4,0)
    s.label("hold").emit(wait(12)).goto("hold")
    field.actor(i+1,init,s.build(),setb(5,239,command))

def loop(s,commands,room,p,*,targets=None):
    options=p.o
    hunt=options["sapphire"] or options["red_army"]
    s.label("resume").emit(setb(5,239,0),0x33,0,0x4a,0,setw(4,st.LAST_ROOM,room),setb(3,st.LINK_TICKS,29))
    actions.refresh(s,options)
    # Field transitions can inherit the world engine's temporary PHS lock.
    # Keep Echoes open everywhere and leave Save subject to the seed.
    can_save=room in ship_rooms(options) or options["save_anywhere"]
    s.emit(setb(1,31,0 if can_save else 2))
    position=bytes([0x75,0x44,0x44,0,198,200,202,204])
    s.emit(position)
    s.label("release").emit(wait(1))
    # Do not forward a result-screen or dialogue confirmation to the
    # stationary actor by the landing point.
    for key in (128,8,32):
        with s.key(key,held=True):s.goto("release")
    s.emit(setb(5,239,0),setb(5,paths.REQUEST,0),setb(5,236,0))
    s.label("idle").emit(wait(1))
    with s.when(3,st.MENU_RETURN,1,0):
        with s.test((3,st.MENU_RETURN,4)):
            s.emit(setb(3,st.MENU_RETURN,0),setb(3,st.PENDING,0),0x33,1,0x4a,1,jump(*DECK))
        if options["frequency"]:
            s.emit(0x71,1)
            with s.test(st.OPTION["encounters"]):s.emit(0x71,0)
        with s.test((3,st.MENU_RETURN,1)):
            s.emit(0x0a,0x33,0x30,248,249,250,st.invoke(7))
        with s.test((3,st.MENU_RETURN,3)):
            s.emit(setb(3,st.MENU_RETURN,0),0x33,1,0x4a,1,jump(room,0,0,0x7fff,64))
        if options["ironman"] and not options["no_saving"] and can_save:
            with s.test((3,st.MENU_RETURN,2)):
                s.emit(setb(3,st.MENU_RETURN,0),0x33,1,0x4a,1).goto("save")
        s.emit(setb(3,st.MENU_RETURN,0)).goto("resume")
    s.emit(position)
    def tick():
        s.emit(add(3,st.LINK_TICKS))
        with s.when(3,st.LINK_TICKS,0,30):
            s.emit(setb(3,st.LINK_TICKS,0),st.invoke(1))
    if options["lava"] or hunt:tick()
    else:
        with s.test(st.COMPANION):tick()
    if hunt:
        with s.when(3,226,1,0):s.goto("special")
    if targets is None:
        with s.key(128,held=True):s.goto("menu")
        with s.key(8,held=True):s.goto("ledger")
    else:paths.listen(s,targets)
    for i,target in enumerate(commands,1):
        with s.when(5,239,0,i):
            s.emit(setb(5,239,0),0x33,1,0x4a,1).goto(target)
    s.goto("idle")
    if hunt:
        s.label("special")
        legends.check(s,p)

def opening(layout,t,plan):
    field=layout[116]
    field.ev.extras=[]
    s=Script(field.text)
    n=s.string("Midgar")
    start=bytes([0x43,n,0x71,1,0x33,1,0x4a,1,0xd2,1])
    s.emit(wait(5))
    actions.start_party(s,plan)
    if plan.o["opening"]:events.optional_movie(s,53,"Opening","open")
    dest=DECK if plan.start=="Highwind" else t.points[t.entry(plan.start)]
    s.emit(jump(*dest))
    field.actor(0,start,s.build())
    field.actor(1,bytes.fromhex("a100a000a50000470e286b36011900b30080"))
    layout.install(116)

# Field model and conversation for each member of the airship crew.
# Keep practice and rest at their familiar positions in the main corridor.
CREW={
    72:(((72,8),"pilot"),((72,9),"mission"),((72,10),"navigator")),
    74:(((72,8),"training"),((72,9),"mission"),((72,10),"rest")),
    66:(),
    73:(((73,8),"mission"),),
    76:(((76,3),"chocobo"),),
}

def bridge(s,p,t,room,mesh,start,actors):
    targets=paths.links(p,room,None)
    t.doors[room]=paths.install(mesh,start,actors,targets)
    t.meshes[room]=mesh
    if room==72:
        with s.when(3,st.WELCOME,0,0):
            s.emit(setb(3,st.WELCOME,1))
            extra="\nR1  Cycle nearby paths" if t.floors else ""
            s.message(actions.heading("Pilot")+"\nReady when you are!\n〇  Talk      ☐  Take an exit"+extra+"\n△  Menu  /  Echoes")
        menus.safe_stop(s,p.o,room)
    commands=[command for _,command in CREW[room]]
    t.actors[room]=dict(zip(commands,actors,strict=True))
    loop(s,commands,room,p,targets=targets)
    paths.follow(s,t,p,room,None,targets)
    if "mission" in commands:menus.contracts(s,p,"resume")
    if p.o["ironman"] and not p.o["no_saving"]:menus.save_menu(s,p.o)
    if room==76:events.meet_racer(s)
    if room not in (72,74):return
    if room==72:
        s.label("pilot").select([("Take the helm","depart"),("Stay aboard","resume")],
                                 title=actions.heading("Pilot"))
        s.label("depart").emit(travel.board()).goto("resume")
        s.label("navigator").message(actions.heading("Highwind")+"\n〇  Fly     X  Land on grass\n☐  Enter a nearby location\n△  Return to the bridge")
        s.message("Select changes the map.\nOn foot, choose Echoes for\nthe tracker and Rescue.").goto("resume")
        return
    s.label("rest")
    if p.o["no_inns"]:s.message("The beds are all taken.")
    else:s.emit(0x3f,bit(*st.DIRTY)).message("Rested and ready!")
    s.goto("resume")
    s.label("training").label("menu")
    rows=[]
    if p.o["skill_locations"]:rows.append(("Enemy Skill practice","practice"))
    if not p.o["pacifist"]:rows.append(("Battle practice","drills"))
    if rows:menus.choose(s,"Instructor",rows,"resume")
    else:s.message("A quiet day aboard the ship.").goto("resume")
    if not p.o["pacifist"]:menus.practice(s,p)
    if p.o["skill_locations"]:lessons(s,p)

def lessons(s,p):
    sessions=[n for n in BATTLE_LOBBY if n not in (313,374)]
    rows=[("Exercise "+str(j+1),"lesson/"+str(n)) for j,n in enumerate(sessions)]
    s.label("practice").message("Equip Enemy Skill. Take a hit\nfrom each species to learn.\nThese fights are real!").goto("lessons")
    menus.pages(s,"lessons","Crew practice",rows,"menu")
    for n in sessions:
        s.label("lesson/"+str(n)).emit(setb(3,219,12),setb(3,225,12))
        actions.fight(s,p,n,"resume",escape=True)
        s.goto("menu")

def bridge_sky(field):
    """Play the six original sky frames on a background-only actor."""
    script=Script(field.text).label("clouds")
    for i in range(1,7):
        script.emit(wait(2),0xe1,0,1,i,0xe0,0,1,i%6+1)
    script.goto("clouds")
    field.ev.actorNames.append("Sky")
    field.actor(len(field.ev.actorNames)-1,b"",script.build())

def crew(layout,t,p,cast,songs):
    meshes={n:Mesh(layout[n]) for n in (*ship_rooms(p.o),768)}
    for n,mesh in meshes.items():
        if n!=72:t.points[n]=(n,*mesh.landing([]))
    for room,mesh in meshes.items():
        field=layout[room]
        if layout.expanded:field.layers=field.initial_layers()
        title="Heart of the Crater" if room==768 else "Highwind" if room==72 else room_title(room,p.o)
        music(field,title,p,songs)
        s=Script(field.text)
        init=field.background()+controller(s,title,p.o)
        if room==768:
            cast.assign(room,party_models())
            player(field,p)
            s.emit(wait(16))
            events.ending(s,p,t)
        else:
            cast.assign(room,party_models()+[ref for ref,_ in CREW[room]])
            player(field,p)
            if room==72:bridge_sky(field)
            start=t.points[room][1:]
            used=[start]
            for i in range(len(CREW[room])):
                # Continue restores direction zero. Keep the pilot directly ahead
                # of both new arrivals and players reloading a bridge checkpoint.
                preferred=(6,22,24)[i] if room==72 and layout.walking else {73:19,76:5}.get(room)
                pos=mesh.target(start,used,field.ev.scale,near=i==0 and room==72,preferred=preferred)
                used.append(pos)
                coat=events.racing_coat(field) if room==76 else b""
                npc(field,9+i,pos,1+i,on_load=coat)
            s.emit(wait(18))
            if layout.walking or room not in (72,74):
                bridge(s,p,t,room,mesh,start,used[1:])
                field.actor(0,init,s.build())
                layout.install(room)
                continue
            if room==72 and p.o["auto_save"]:
                with s.word(4,st.LAST_ROOM,1,0):
                    with s.word(4,st.LAST_ROOM,1,72):
                        s.emit(setw(4,st.LAST_ROOM,72))
                        menus.checkpoint(s)
            with s.when(3,st.WELCOME,0,0):
                s.emit(setb(3,st.WELCOME,1)).message(actions.heading("Planet's Echoes - DEBUG")+"\n☐  Flight deck    R1  Tracker\n〇  Talk or collect")
            loop(s,["mission","flight","menu"],room,p)
            if room==72:menus.bridge(s,p,t)
            else:
                s.label("menu")
                options=[("Back to bridge","bridge"),("Flight routes","flight"),("Mission briefing","mission"),
                         ("Crew tracker","ledger")]
                if p.o["skill_locations"]:options.append(("Enemy Skill practice","practice"))
                if not p.o["pacifist"]:
                    options.append(("Battle practice","drills"))
                    if not p.o["no_inns"]:options.append(("Restore HP and MP","recover"))
                s.select(options+[("Back","resume")],title=actions.heading(title))
                s.label("bridge").emit(jump(*DECK))
                if not p.o["pacifist"]:
                    menus.practice(s,p)
                if p.o["skill_locations"]:lessons(s,p)
                menus.flight(s,p,t)
                menus.contracts(s,p,"menu")
                menus.tracker_link(s,room)
                if p.o["ironman"] and not p.o["no_saving"]:menus.save_menu(s,p.o)
        field.actor(0,init,s.build())
        layout.install(room)

def encounters(field,p,room,area):
    options=p.o
    rate=options["frequency"]
    data=bytearray(field.map.sections[5])
    for k in (0,24):
        if rate==0:data[k]=0
        if data[k]==0:continue
        data[k+1]=min(255,max(1,round(data[k+1]*100/max(rate,1))))
        rng=stream(p.digest,"encounters/"+str(room)+"/"+str(k))
        if options["enemizer"] or options["tonberries"]:
            for i in range(10):
                loc=k+2+2*i
                original=struct.unpack_from("<H",data,loc)[0]
                if original>>10:
                    choice=738 if options["tonberries"] else rng.choice(BATTLE_LOBBY)
                    struct.pack_into("<H",data,loc,(original&0xfc00)|choice)
    field.map.sections[5]=data

def coal_cart(field,index):
    """Keep the original trolley under the leader on the far track."""
    init=(bytes((0xa1,index))+place(-795,-53,6,0,z=-188)
          +bytes((0xc7,1,0x7e,1,0xa4,1)))
    s=Script(field.text)
    # Party X and Y are maintained by loop(). Only the far rail has
    # X between -1024 and -769. On the engine, leave the cart at its stop.
    s.label("follow")
    with s.when(4,199,0,0xfc):
        s.emit(0xa7,0x04,0,u16(-795),u16(200),u16(-188)).goto("follow")
    s.emit(0xa7,0,0,u16(-795),u16(-53),u16(-188)).goto("follow")
    field.actor(index+1,init,s.build())

def destination(layout,t,p,room,key,all_checks,cast,songs):
    a=AREAS[key]
    landing=t.points[room]
    field=layout[room]
    scale=field.ev.scale
    mesh=t.meshes[room]
    if not layout.walking:t.gates(room,p.routes)
    encounters(field,p,room,key)
    music(field,str(room),p,songs)
    slots=[i for i in all_checks if p.checks[i].room==room]
    refs=party_models()
    objects=[]
    commands=[]
    hosts={}
    floor=t.floors.get(room)
    reserved=[]
    climb=()
    if floor:
        reserved=[(x,y,i,0) for row in floor.rows for x,y,z,i in [row.point]]
        if any(p.motion=="ladder" for p in floor.rows):
            climb=CLIMBERS
            for i,model in VILLAGE.items():refs[i]=model
    def add_actor(model,action,opened=None,chest=False,near=False):
        point=mesh.target(landing[1:],[landing[1:],*reserved,*(z[0] for z in objects)],scale,near=near,
                          preferred=TREASURES.get(room) if model in (CHEST,ORB,POTION) else None)
        refs.append(model)
        objects.append((point,opened,chest))
        commands.append(action)
    if room==menus.contact(key,p.o):
        add_actor(CONTACTS.get(key,(72,8)),"contact",near=True)
    for i in slots:
        c=p.checks[i]
        if c.kind in ("ground","chest"):
            r=p.rewards[c.id]
            model=CHEST if c.kind=="chest" else (ORB if r.kind=="materia" else POTION)
            if model==CHEST and len(refs)>9:
                if any(len(cast.source(n).models[j].texture)>20 for n,j in refs[9:]):model=POTION
            add_actor(model,c.id,st.done(i),model==CHEST)
        if c.kind=="recruit":
            # Visually anonymous rendezvous until the player talks to the traveler.
            add_actor((335,10),c.id,st.done(i))
        action=c.id if c.id in commands else "contact" if c.kind in ("shop","npc") else ""
        t.markers[c.id]=objects[commands.index(action)][0] if action in commands else landing[1:]
    if layout.walking:
        by_kind=defaultdict(list)
        for i in slots:by_kind[p.checks[i].kind].append(p.checks[i])
        def station(model,role,title,checks,services=()):
            rows=[*services,*[(c.label,c.id) for c in checks]]
            if not rows:return
            command=rows[0][1] if len(rows)==1 else role
            if len(rows)>1:hosts[command]=(title,rows)
            add_actor(model,command)
            for c in checks:t.markers[c.id]=objects[-1][0]
        if room==a.entry and a.shop is not None and not p.o["no_shops"]:
            station((335,8),"vendor","Merchant",by_kind["shop"],[("Buy and sell","shop")])
        if room==a.entry and room!=menus.contact(key,p.o):
            station((335,7),"canyon","Local mission",by_kind["npc"])
        station((335,9),"guardians","Guardians",by_kind["boss"])
        station((497,9),"arena","Battle Square",by_kind["arena"])
        station((511,8),"games","Play",by_kind["game"])
        station((335,12),"lock","Investigate",by_kind["puzzle"])
        if room==511 and p.o["minigames"]!="None":add_actor((511,8),"practice-race")
        if room==648 and not p.o["legends"]:add_actor((335,10),"fate")
        if room==a.entry and key=="prison" and p.o["test_zero"]:add_actor((72,10),"test")
    if room==311 and p.o["zack_prayer"]:add_actor((786,2),"Zack")
    if room==345:add_actor((345,5),"breed",near=True)
    if room==181 and p.o["zack_prayer"] and not p.o["legends"]:add_actor((438,1),"Ghost")
    if room==a.entry:
        for name,dest in p.secrets.items():
            if dest==key and name not in ("Zack","Ghost"):
                model={"Sephiroth":(282,3),"Reno":(515,9),"Rude":(515,10),"Elena":(515,11),
                       "Tseng":(72,10),"Silver Chocobo":(343,3)}[name]
                if len(cast.source(model[0]).models[model[1]].texture)>20 and any(
                  len(cast.source(n).models[j].texture)>20 for n,j in refs[9:]):model=(335,9)
                add_actor(model,"hidden/"+name)
    if layout.walking:
        if floor:
            t.doors[room]=floor.install()
            targets=[row[0] for row in t.doors[room]]
        else:
            targets=paths.links(p,room,key)
            t.doors[room]=paths.install(mesh,landing[1:],[row[0] for row in objects],targets,p.o)
        t.actors[room]=dict(zip(commands,(row[0] for row in objects),strict=True))
    if room==728:refs.append((728,7))
    cast.assign(room,refs,ladders=bool(climb))
    player(field,p)
    if room==728:coal_cart(field,len(refs)-1)
    if floor:
        from .passages import movement
        movement(field,floor.rows,paths.REQUEST,guest=p.o["sephiroth"],climbers=climb)
    if room==489 and p.o["date"]:
        for j in range(9):
            field.set(j+1,2,place(-5150,-6903,5,0,z=815)+bytes([0xc7,1,0x7e,1,0xa4,1]))
            field.set(j+1,3,bytes([0xa4,0]))
    for j,(point,opened,is_chest) in enumerate(objects):
        npc(field,9+j,point,j+1,opened=opened,chest=is_chest)
        if room==489 and p.o["date"]:
            field.set(j+10,2,bytes([0xa4,0]))
            field.set(j+10,3,bytes([0xa4,1]))
    s=Script(field.text)
    title=room_title(room,p.o)
    level=(8,10,22,36,52,65)[a.level]
    if layout.expanded:field.layers=field.initial_layers()
    init=(field.background()+controller(s,a.name if room==t.entry(key) else title,p.o,allow_gates=not layout.walking)
          +setb(3,219,level)+setb(3,225,level))
    if room==489 and p.o["date"]:init+=st.invoke(11)
    s.emit(wait(5))
    if floor:
        from .passages import arrivals
        s.emit(arrivals(floor.rows,paths.REQUEST))
    route=p.routes[key]
    if not route.shortcut:actions.gate(s,route.needs,"home")
    with s.test(st.VISITED[key],False):
        s.emit(bit(*st.VISITED[key]),st.plus("visits"),bit(*st.DIRTY))
        if p.race_routes:s.emit(setb(*st.arrival(key),list(AREAS).index(route.origin)+1))
        if a.group=="North":s.emit(st.plus("northern"))
        if p.o["entrances"]!="Vanilla" or p.race_routes:s.message(actions.heading(a.name)+"\nRoute from "+AREAS[route.origin].name)
    for i in slots:
        c=p.checks[i]
        if c.kind=="game":
            with s.when(3,st.PENDING,0,1+actions.GAMES[c.label]):s.goto("finish/"+c.id)
    if layout.walking:
        if room==t.entry(key):menus.safe_stop(s,p.o,room)
        if room==489 and p.o["date"]:
            with s.test(st.OPTION["date"],False):s.goto("date")
        loop(s,commands,room,p,targets=targets)
        paths.follow(s,t,p,room,key,targets)
        for label,(heading,rows) in hosts.items():
            s.label(label)
            menus.choose(s,heading,rows,"resume")
        if room==a.entry and a.shop is not None and not p.o["no_shops"]:
            s.label("shop").emit(0x49,0,8,a.shop,bit(*st.DIRTY)).goto("resume")
        if p.o["save_anywhere"] and p.o["ironman"] and not p.o["no_saving"]:menus.save_menu(s,p.o)
    else:
        loop(s,commands,room,p)
        menus.local_menu(s,p,t,room,key,all_checks)
    if room==menus.contact(key,p.o):menus.contact_menu(s,p,t,key)
    events.extras(s,p,t,room,key)
    for i in slots:actions.check(s,p,i,landing,"resume")
    field.actor(0,init,s.build())
    layout.install(room)

def apply(disc,plan,seed=None,progress=lambda value:None,*,include_world=True,save_maps=None,debug_navigation=False):
    if not isinstance(plan,Plan):plan=generate(seed,plan)
    layout=Layout(disc)
    layout.walking=not debug_navigation
    if plan.o["outfits"]:
        from . import outfits
        outfits.field(layout)
    t=Terrain(layout,plan.routes,plan.o)
    if 489 in t.points and plan.o["date"]:
        t.points[489]=(489,-5175,-7000,4,128)
    # Pack and overlay both already reserve the bridge and crew corridor.
    rooms=(*t.locations,*ship_rooms(plan.o)[2:])
    for n in (*rooms,72,74,116,768):layout[n].text.remember=plan.o["remember_cursor"]
    cast=Cast(layout)
    if plan.o["sephiroth"]:
        from . import outfits
        outfits.flashback(cast)
    songs=[song for n in (335,72,541,125,353,428,311,617,450,284,525,557) if (song:=theme(layout[n]))]
    index=defaultdict(list)
    for i,c in enumerate(plan.checks):index[c.area].append(i)
    opening(layout,t,plan)
    crew(layout,t,plan,cast,songs)
    progress(.08)
    packing=sys.platform=="ps3" and layout.expanded
    for j,(room,key) in enumerate(t.locations.items()):
        try:destination(layout,t,plan,room,key,index[key],cast,songs)
        except Exception as exc:raise ValueError(f"Field {room} {key}: {exc}") from exc
        progress(.08+(.22 if packing else .34)*(j+1)/len(t.locations))
    if layout.walking:
        from .safety import audit
        quality=audit(t,plan)
    if sys.platform=="ps3":
        # Navigation is audited. The world table only needs the exits, and
        # atlas projection reads triangles directly from the field sections.
        import gc
        t.meshes.clear()
        for floor in t.floors.values():
            del floor.mesh, floor.points
        del cast
        # All event data has been serialized. Keep the map, walkmesh,
        # camera and trigger sections consumed by the atlas.
        for field in layout.fields.values():
            for name in ("text","old","ev","original","scripts"):
                if hasattr(field,name):delattr(field,name)
            for i in (0,5,6):
                field.map.sections[i]=b""
        gc.collect()
    if packing:layout.pack(rooms,lambda n:progress(.30+.12*n))
    else:layout.pack(rooms)
    charts,pack=atlas.maps(layout,t,plan,lambda n:progress(.42+.28*n),export=bool(save_maps))
    if save_maps and pack["maps"]:save_maps(pack)
    if sys.platform=="ps3":
        # The atlas was the last consumer of the individual room sections.
        # Keep only the route coordinates and the packed FIELD.BIN overlay.
        layout.fields.clear()
        del field
        gc.collect()
    ledger.apply(disc,plan,charts)
    del charts,pack
    if include_world:travel.apply(layout,t,plan,lambda n:progress(.70+.28*n))
    if sys.platform=="ps3":
        # Reclaim the route graph before allocating the final compressor.
        del t
        gc.collect()
    patch_field(layout,rooms,plan)
    stats=layout.finish()
    if layout.walking:stats["quality"]=quality
    progress(1)
    return stats

