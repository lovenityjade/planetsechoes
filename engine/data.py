"""Adventure definitions. All identifiers are stable across generator and trackers."""
from dataclasses import dataclass

VERSION = "0.2.0"
HEROES = ("Cloud", "Barret", "Tifa", "Aerith", "Red XIII", "Yuffie", "Cait Sith", "Vincent", "Cid")
SUPPORTS = ("Jessie", "Wedge", "Biggs")
TURKS = ("Reno", "Rude", "Elena", "Tseng")
KEYS = {
    "Sector 5 Key":29, "Basement Key":28, "Keystone":42, "Lunar Harp":27,
    "Key to Ancients":24, "Leviathan Scales":43, "Snowboard":50, "Gold Ticket":41,
    "Mythril":49, "Glacier Map":44, "Keycard 60":30, "Keycard 62":31, "Keycard 65":32,
    "Keycard 66":33, "Keycard 68":34, "Black Materia":48, "Huge Blue":20,
    "Huge Red":21, "Huge Green":22, "Huge Yellow":23,
}
HUGE = tuple(x for x in KEYS if x.startswith("Huge "))
CARDS = tuple(x for x in KEYS if x.startswith("Keycard "))
VEHICLES = ("Buggy", "Tiny Bronco", "Submarine", "Highwind")
RELICS = ("Earth Harp", "Desert Rose", "Guide Book")
SUMMONS = ("Choco/Mog","Shiva","Ifrit","Ramuh","Titan","Odin","Leviathan","Bahamut",
           "Kjata","Alexander","Phoenix","Neo Bahamut","Hades","Typoon","Bahamut ZERO","Knights of Round")
MATERIA = dict(zip(SUMMONS,range(74,90))) | {
    "HP Plus":1, "MP Plus":0, "Speed Plus":2, "Magic Plus":3, "Luck Plus":4, "EXP Plus":5,
    "Gil Plus":6, "Enemy Away":7, "Enemy Lure":8, "Chocobo Lure":9, "Pre-Emptive":10,
    "Long Range":11, "Mega All":12, "Counter Attack":13, "Slash-All":14, "Double Cut":15,
    "Cover":16, "Underwater":17, "HP<->MP":18, "W-Magic":19, "W-Summon":20, "W-Item":21,
    "All":23, "Counter":24, "Magic Counter":25, "MP Turbo":26, "MP Absorb":27, "HP Absorb":28,
    "Elemental":29, "Added Effect":30, "Sneak Attack":31, "Final Attack":32, "Added Cut":33,
    "Steal as well":34, "Quadra Magic":35, "Steal":36, "Sense":37, "Throw":39, "Morph":40,
    "Deathblow":41, "Manipulate":42, "Mime":43, "Enemy Skill":44, "Master Command":48,
    "Fire":49, "Ice":50, "Earth":51, "Lightning":52, "Restore":53, "Heal":54, "Revive":55,
    "Seal":56, "Mystify":57, "Transform":58, "Exit":59, "Poison":60, "Gravity":61, "Barrier":62,
    "Comet":64, "Time":65, "Destruct":68, "Contain":69, "Full Cure":70, "Shield":71,
    "Ultima":72, "Master Magic":73, "Master Summon":90,
}
ITEMS = {
    "Potion":0,"Hi-Potion":1,"X-Potion":2,"Ether":3,"Turbo Ether":4,"Elixir":5,
    "Megalixir":6,"Phoenix Down":7,"Antidote":8,"Soft":9,"Remedy":15,"Grenade":20,
    "Spider Web":25,"Fire Fang":30,"Swift Bolt":35,"Stardust":40,"Lunar Curtain":45,
    "8inch Cannon":55,"Dragon Fang":60,"Tent":70, "Power Source":71,"Guard Source":72,
    "Magic Source":73,"Mind Source":74,"Speed Source":75,"Luck Source":76,
    "1/35 Soldier":95, "Masamune":255,
}
EQUIPMENT = {
    "Enhance Sword":132,"Rune Blade":136,"Apocalypse":140,"Tiger Fang":148,"Powersoul":156,
    "Heavy Vulcan":164,"W Machine Gun":168,"Adaman Clip":180,"Full Metal Staff":192,
    "Wizard Staff":196,"Mast Ax":204,"Grow Lance":208,"Boomerang":216,"Crystal Cross":220,
    "Silver M-phone":236,"Buntline":248,"Carbon Bangle":260,"Crystal Bangle":264,
    "Wizard Bracelet":268,"Aegis Armlet":272,"Shinra Alpha":276,"Bolt Armlet":280,
    "Mystile":284,"Power Wrist":288,"Choco Feather":292,"Tough Ring":296,"Headband":300,
    "Sprint Shoes":304,"Ice Ring":308,"Fury Ring":312,"Reflect Ring":316,
}
ULTIMATES = {"Ultima Weapon":143,"Missing Score":175,"Premium Heart":159,"Princess Guard":200,
             "Limited Moon":189,"Conformer":228,"HP Shout":241,"Death Penalty":254,"Venus Gospel":214}
# Keep explicit inventory and plando choices separate from the random stock.
# Adding a supported manual choice must not reroll every existing chest.
SUPPLIES = {
    "Organics":133,"Crystal Sword":134,"Heaven's Cloud":141,"Ragnarok":142,
    "Crystal Glove":151,"God's Hand":158,"Microlaser":166,"Max Ray":174,
    "Silver Barrette":178,"Spring Gun Clip":188,"Striking Staff":193,
    "Prism Staff":194,"Aurora Rod":195,"Slash Lance":202,"Spirit Lance":213,
    "Pinwheel":217,"Oritsuru":227,"Blue M-phone":231,"Crystal M-phone":233,
    "Starlight Phone":240,"Winchester":246,"Supershot ST":252,
    "Protect Vest":289,"Earring":290,"Talisman":291,"Amulet":293,"Champion Belt":294,
    "Poison Ring":295,"Circlet":297,"Star Pendant":298,"Silver Glasses":299,
    "Fairy Ring":301,"Jem Ring":302,"White Cape":303,"Peace Ring":305,"Ribbon":306,
    "Fire Ring":307,"Bolt Ring":309,"Tetra Elemental":310,"Safety Bit":311,"Curse Ring":313,
    "Protect Ring":314,"Cat's Bell":315,"Water Ring":317,"Sneak Glove":318,"HypnoCrown":319,
}
ALL_ITEMS = ITEMS | EQUIPMENT | ULTIMATES | SUPPLIES
BOSSES = {
    324:"Guard Scorpion", 364:"Air Buster", 386:"Aps", 412:"Reno", 456:"Sample H0512",
    460:"Hundred Gunner", 464:"Rufus", 468:"Motor Ball", 288:"CMD. Grand Horn",
    480:"Bottomswell",488:"Jenova BIRTH",527:"Dyne",539:"Reno and Rude",555:"Gi Nattak",
    576:"Lost Number",595:"Materia Keeper",600:"Palmer",619:"Rapps",623:"Gorkii",624:"Shake",
    625:"Chekhov",626:"Staniv",628:"Godo",644:"Demons Gate",652:"Red Dragon",671:"Jenova LIFE",
    740:"Schizo",743:"Jenova DEATH",780:"Carry Armor",807:"Turks at Gelnika",811:"Eagle Gun",
    840:"The Turks",844:"Proud Clod",856:"Hojo",908:"Jenova SYNTHESIS",
    287:"Ultimate Weapon",980:"Diamond Weapon",982:"Ruby Weapon",984:"Emerald Weapon",
}
WEAPONS = (287,980,982,984)
JENOVA = (488,671,743,908)
PAGODA = (623,624,625,626,628)
BATTLE_LOBBY = (300,305,310,313,325,327,331,367,374,384,417,424,427,512,525,551,604,610,617,645,648,679,810,900)
# For formations which introduce more than one actor, these are the lead's values.
BOSS_POWER = dict(zip(BOSSES,(
    800,1200,1800,1000,1000,1600,500,2600,2000,2500,4000,1200,2000,5500,7000,8400,6000,
    6000,3000,4000,5000,6000,10000,10000,6800,10000,18000,25000,24000,15000,17000,30000,
    60000,11000,60000,100000,30000,800000,1000000,
),strict=True))

@dataclass(frozen=True)
class Area:
    id:str
    name:str
    group:str
    level:int
    rooms:tuple
    needs:tuple=()
    bosses:tuple=()
    npc:str=""
    recruit:str=""
    shop:int|None=None
    game:str=""
    glitch:str=""

    @property
    def entry(self):
        return self.rooms[0][0]

def area(code,name,group,level,rooms,needs=(),bosses=(),npc="",recruit="",shop=None,game="",glitch=""):
    parsed=tuple((int(s.split(" ",1)[0]),s.split(" ",1)[1]) for s in rooms.split("|"))
    return Area(code,name,group,level,parsed,needs,bosses,npc,recruit,shop,game,glitch)

# Keep treasure IDs stable in tournament files when a check moves from a
# cutscene background to a playable room in the same region.
TREASURE_IDS={354:353,437:440,473:470,506:498,529:540,625:619,
              703:700,709:702,708:704,434:347,745:744,322:318,761:765}

# Flight routes and landing points. A room is always an actual US field.
AREAS = {a.id:a for a in (
    area("kalm","Kalm","East",1,"335 Fountain|330 Pub|328 Inn|340 Watchtower",npc="Kalm Traveler",shop=8),
    area("farm","Chocobo Farm","East",1,"343 Paddock|345 Stables|344 Ranch",npc="Choco Billy",shop=9),
    area("mine","Mythril Mine","East",1,"350 West tunnel|351 Crystal vein|352 Cavern|349 East tunnel",npc="Miner",recruit="Yuffie"),
    area("fort","Fort Condor","East",1,"354 Cliff entrance|355 Shelter|356 Command room|358 Nest",bosses=(288,),npc="Commander",shop=10,game="Fort Condor"),
    area("junon","Junon","East",1,"428 Lower Junon|429 Beach|431 Priscilla's house|382 Docks|437 Cargo ship",bosses=(480,488),npc="Priscilla",shop=11),
    area("underwater","Underwater Reactor","East",3,"405 Submarine dock|420 Reactor|423 Security post|425 Cargo bay",("Submarine",),(780,),npc="Submarine captain",game="Submarine"),
    area("gelnika","Sunken Gelnika","East",4,"88 Wreck|89 Hall|90 Research room|91 Cargo",("Submarine",),(807,),npc="Researcher"),
    area("islands","Caves of Gaia","East",3,"78 Round Island|79 Lucrecia cave|80 Sleeping man|81 Eastern cave|82 Western cave|83 Desert cave",("Highwind",),npc="Sleeping man"),
    area("slums","Sector 7","Midgar",1,"151 Slums|154 Seventh Heaven|152 Item shop|160 Pillar",bosses=(412,),npc="Marlene",recruit="Tifa",shop=1),
    area("reactor","Mako Reactors","Midgar",1,"117 Station|120 Mako gate|125 Reactor 1|127 Reactor 5",bosses=(324,364),npc="Biggs",recruit="Barret"),
    area("church","Sector 5","Midgar",1,"170 Slums gate|181 Church|182 Flower bed|187 Garden|188 House",("Sector 5 Key",),npc="Elmyra",recruit="Aerith",shop=2,glitch="Sector gate skip"),
    area("market","Wall Market","Midgar",1,"205 South market|195 North market|216 Honey Bee Inn|206 Mansion|212 Sewer",bosses=(386,),npc="Don Corneo",shop=3),
    area("tower","Shinra HQ","Midgar",2,"227 Lobby|234 Floor 60|238 Floor 62|250 Floor 66|263 Lab|268 Rooftop",("Keycard 60",),(456,460,464),npc="Mayor Domino",recruit="Red XIII",shop=4,glitch="Stairwell skip"),
    area("highway","Midgar Highway","Midgar",2,"226 Escape ramp|137 Railway|134 Plaza",("Sector 5 Key",),(468,),npc="Jessie",recruit="Cloud",game="Bike"),
    area("raid","Sister Ray","Midgar",4,"778 Tunnel|738 Main street|740 Cannon|741 Platform",("Keycard 68",),(840,844,856),npc="Reeve"),
    area("costa","Costa del Sol","West",1,"443 Boardwalk|444 Hotel|445 Pub|449 Beach",npc="Johnny",shop=16),
    area("corel","North Corel","West",1,"450 Village|456 Inn|458 Trail|460 Tracks|466 Bridge",npc="Corel elder",shop=17),
    area("prison","Corel Prison","West",2,"473 Courtyard|480 Scrapyard|482 Desert|729 Coal train",("Buggy",),(527,811),npc="Ester"),
    area("saucer","Gold Saucer","West",2,"497 Gate|506 Wonder Square|500 Battle Square|507 Arcade|511 Chocobo Square|489 Gondola",("Gold Ticket",),npc="Dio",recruit="Cait Sith",game="Gold Saucer",glitch="Ropeway skip"),
    area("gongaga","Gongaga","West",1,"515 Jungle|514 Trail|520 Village|518 Reactor",bosses=(539,),npc="Gongaga elder",shop=19),
    area("cosmo","Cosmo Canyon","West",1,"525 Canyon gate|527 Fire circle|529 Canyon inn|541 Observatory",npc="Bugenhagen",shop=20),
    area("gi","Cave of the Gi","West",2,"546 Stone maze|547 Oil pool|548 Webs|549 Altar|550 Seto",("Mythril",),(555,),npc="Gi spirit"),
    area("nibel","Nibelheim","West",1,"284 Town square|276 Cloud's house|287 Tifa's room|297 Mansion|299 Safe",bosses=(576,),npc="Zangan",shop=22),
    area("basement","Shinra Basement","West",2,"302 Vault|303 Library|301 Study",("Basement Key",),npc="Scholar",recruit="Vincent",glitch="Mansion clip"),
    area("mount","Mt. Nibel","West",2,"311 Mountain trail|313 Rope bridge|317 Pipes|322 Reactor path",("Buggy",),(595,),npc="Mountaineer"),
    area("rocket","Rocket Town","West",1,"557 Town|558 Backyard|561 Launch pad|564 Cockpit",bosses=(600,),npc="Shera",recruit="Cid",shop=24),
    area("wutai","Wutai","South",2,"579 Canal|580 Turtle pub|582 Yuffie's house|587 Temple",("Tiny Bronco",),npc="Wutai elder",shop=26),
    area("pagoda","Pagoda","South",3,"586 Five floors|588 Courtyard|589 Shrine",("Tiny Bronco",),PAGODA,npc="Godo"),
    area("dachao","Da-chao","South",3,"592 Statues|594 Cliffs|597 Summit|598 Fire cave",("Leviathan Scales",),(619,),npc="Sculptor"),
    area("temple","Temple of the Ancients","South",3,"600 Pyramid|604 Labyrinth|609 Clock|612 Mural|616 Exit",("Keystone",),(652,644),npc="Ancient"),
    area("mideel","Mideel","South",2,"712 Market|715 Town square|716 Hill|720 Clinic",("Tiny Bronco",),npc="Doctor",shop=30),
    area("forest","Ancient Forest","South",3,"620 Clearing|621 Pitcher plants|622 Canopy|623 Cave",("Highwind",),npc="Botanist"),
    area("bone","Bone Village","North",1,"617 Dig site|618 Sleeping Forest|625 Coral Valley",npc="Foreman",shop=29),
    area("capital","Forgotten Capital","North",2,"630 Crossroads|631 West hut|633 East hut|636 Inn|637 Lake",("Lunar Harp",),npc="Caretaker",glitch="Forest skip"),
    area("altar","Altar of the Ancients","North",3,"644 Water curtain|645 Shell|646 Staircase|648 Altar",("Key to Ancients","Lunar Harp"),(671,),npc="Keeper"),
    area("snow","Icicle Inn","North",1,"654 Village|650 Cabin|652 Snowbound house|653 Lodge",npc="Gast's assistant",shop=28),
    area("glacier","Great Glacier","North",2,"658 Snowfield|660 Crossroads|670 Ice lake|684 Spring",("Snowboard","Glacier Map"),npc="Snow guide",game="Snowboard",glitch="Glacier descent"),
    area("cliff","Gaea's Cliff","North",3,"686 Base camp|689 First cliff|693 Cavern|698 Summit",("Glacier Map",),(740,),npc="Holzoff"),
    area("maze","Whirlwind Maze","North",4,"703 Rim|709 Barrier|708 Passage|705 Reunion",("Highwind","Glacier Map"),(743,),npc="Pilgrim"),
    area("weapons","Weapon Hunt","North",4,"434 Junon coast|481 Dunes|406 Deep water|714 Mideel sky",("Highwind",),WEAPONS,npc="Pilot"),
    area("crater","Northern Cave","North",4,"745 Entrance|748 Descent|752 Fork|760 Lifestream|761 Core|767 Depths",("Highwind",),(908,),npc="Expedition chief"),
)}
# Flight groups use the same ordering on the bridge and the companion.
GROUPS = tuple(dict.fromkeys(a.group for a in AREAS.values()))

