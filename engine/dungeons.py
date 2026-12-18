"""Physical field routes for Original mode on the US PlayStation edition.

A trail is a sequence of adjoining fields, not an order of objectives. Multiple
trails share junctions. Keep the rooms with rewards in data.AREAS so adding a
landing, a ladder or a side room cannot silently add a check to a tournament.
The generator gets door positions and walkmeshes from the supplied disc.
"""

# A few pieces of scenery are shared by parts of the game which are separate
# destinations here. Give them distinct script IDs to keep their exits local.
# Field 116 must remain the new-game bootstrap. 121 is the common reactor lift.
COPIES={101:116,102:121,103:587,104:481,105:406,106:408,107:133,108:134,109:135,110:136,111:137}

# Land on the approach, including when entering on foot or via a shuffled gate.
# The shop, mission and recruitment checks remain at their own physical rooms.
ENTRIES={"fort":353,"reactor":101,"market":194,"raid":732,"basement":301,"underwater":417,
         "forest":622,"maze":700,"crater":744,"pagoda":103}

# Intermediate rooms, mapped to short unique names for the PS1 exit prompts.
TRANSIT={
    101:"Train platform",102:"Lift 5",103:"Pagoda grounds",104:"Sand wastes",
    105:"Red sub",106:"Red sub hatch",
    107:"Alley",108:"Plaza",109:"Main avenue",110:"Fountain steps",111:"Railway",
    118:"Security gate",119:"North reactor",121:"Lift 1",122:"Upper catwalk",
    123:"Pipe gallery",124:"Service ladder",126:"South reactor",128:"Control room",
    129:"Intake floor",130:"Lower catwalk",131:"Service shaft",132:"Reactor core",
    133:"Alley",135:"Main avenue",136:"Fountain steps",138:"Freight car",
    139:"First car",140:"Second car",141:"Last car",142:"Third car",
    144:"Train yard",145:"Graveyard",146:"Sector station",
    148:"Ground shop",149:"Training room",150:"Store roof",153:"House",
    155:"Hideout",156:"Pillar plaza",157:"Under the plate",158:"Pillar base",159:"Upper stairs",
    161:"Rail tunnel",162:"Access hatch",163:"Rail end",164:"Air duct",
    165:"Pipe access",166:"Drain tunnel",167:"Ventilation",168:"Lower ducts",169:"Intake chute",
    171:"Roof path",172:"Slum road",173:"Church road",174:"House",175:"Upstairs",
    176:"Scrap yard",177:"Shops",178:"Arms dealer",179:"Item store",180:"Materia store",
    184:"Rafters",185:"Church roof",186:"Roof crossing",190:"Bedroom",
    191:"Collapsed road",192:"Playground",194:"Market gate",
    196:"Weapon shop",197:"Gym",198:"Medicine shop",199:"Market inn",200:"Materia shop",
    201:"Shop lane",202:"Diner",203:"Boutique",204:"Tavern",207:"Mansion hall",
    208:"Guards' room",209:"Basement",210:"Don's suite",211:"Inner room",213:"Drainage",
    214:"Inn lane",218:"Inn lobby",219:"Guest room",220:"Baths",
    222:"Wall",223:"Lower climb",224:"Upper climb",228:"Stair entrance",229:"Low stairwell",
    230:"Mid stairwell",231:"High stairwell",232:"Main elevator",233:"Express lift",
    235:"Floor 2",236:"HQ shop",237:"Floor 3",239:"Floor 60",240:"Guard post",
    241:"Floor 61",242:"Floor 62",243:"Mayor's office",244:"Archives",245:"Floor 63",
    246:"Vent shaft",247:"Floor 64",248:"Floor 65",249:"Midgar model",
    251:"Conference",252:"Restroom",253:"Duct",254:"Ceiling",256:"Floor 67",
    258:"Sample lift",259:"Cells",261:"Cell block",262:"Floor 68",264:"Floor 69",
    266:"President",267:"Office exit",
    270:"General store",271:"Village house",272:"Attic",273:"Village inn",274:"Guest floor",
    286:"Tifa's house",298:"Mansion hall",300:"East wing",304:"Old lab",
    307:"Secret library",309:"Lab annex",312:"Mountain pass",314:"Reactor slope",
    315:"Reactor ridge",316:"Reactor door",318:"Cave mouth",319:"Mountain cave",
    320:"Rock ledge",321:"Spring",323:"Reactor hall",325:"Test chamber",326:"Pod room",
    329:"Item shop",331:"Inn",332:"Inn rooms",333:"West house",334:"West attic",
    336:"Stone house",337:"Upstairs",338:"Tower house",339:"Loft",341:"East house",342:"Bedroom",
    348:"Marsh trail",353:"Condor trail",360:"Upper Junon",361:"East passage",362:"East stairs",
    363:"East ramp",364:"Dock armory",365:"Item shop",366:"Materia store",
    367:"Barracks",368:"Bunks",369:"Upper bunks",373:"East armory",374:"Lobby shop",
    375:"Inn store",376:"Inn",377:"Sailor bar",378:"Officer bar",379:"Club",
    380:"Town house",381:"Bedroom",
    370:"Port district",371:"West passage",372:"West stairs",384:"Airport",385:"Runway",
    386:"Junon hall",387:"Locker room",388:"Base elevator",389:"Base hallway",
    390:"Concourse",391:"Junon lift",392:"Base crossing",393:"Base stairs",
    396:"Cannon hall",397:"Press lobby",398:"Press room",399:"Observation",
    400:"Infirmary",401:"Detention",402:"Gas chamber",404:"Sub bay",409:"Sub bridge",
    414:"Outer wall",415:"Cannon deck",413:"Sister Ray",416:"Cannon tip",
    394:"Base corridor",395:"Reactor lift",407:"Sub hatch",417:"Reactor gate",
    418:"Pipe tunnel",419:"Glass tunnel",421:"Depths",422:"Control post",
    424:"Loading dock",426:"Sub pens",427:"Boarding ramp",430:"Dolphin jump",
    432:"Junon store",433:"Junon house",436:"Ship deck",439:"Ship hold",440:"Engine room",
    441:"Harbor",446:"Villa",447:"Villa basement",448:"Town house",
    453:"Tent",454:"Hut",455:"Shelter",457:"Ropeway",
    459:"Mountain path",461:"Rail junction",462:"Broken tracks",463:"Bird nest",
    464:"Switchyard",465:"Tool shed",467:"Rope bridge",468:"Reactor site",
    471:"Prison gate",472:"Prison well",474:"Prison bar",475:"Prison hut",
    476:"Wrecked truck",477:"Boss's cabin",478:"Scrap heap",479:"Dirt road",
    484:"Event Square",485:"Stage",486:"Speed Square",487:"Ride",
    488:"Round Square",491:"Ghost Square",492:"Hotel lobby",493:"Hotel annex",
    494:"Hotel room",495:"Hotel stairs",496:"Station",498:"Information",
    499:"Battle Square",502:"Arena hall",503:"Locker room",504:"Arena lift",
    505:"Wonder Square",509:"Chocobo Square",512:"Race paddock",
    516:"Jungle path",517:"Ruined reactor",519:"Weapons",521:"Item shop",522:"Inn",
    523:"Village home",524:"East house",
    530:"Inn bedroom",531:"Canyon steps",532:"Upper shops",533:"Shop stairs",
    534:"Sealed door",535:"East room",536:"West room",537:"Upper chamber",538:"Canyon store",
    539:"Ground shop",540:"Lookout",544:"Star lift",
    553:"Weapon shop",554:"Item shop",555:"Inn",556:"Inn bedroom",559:"West house",560:"East house",
    562:"Gantry",563:"Engine room",565:"Escape hatch",566:"Engine bay",
    567:"Main shaft",568:"Capsule path",569:"Escape pod",570:"Rocket ladder",
    575:"Weapon shop",576:"Item shop",578:"House",577:"Town house",581:"House entrance",583:"Hidden room",584:"Hidden alcove",585:"Secret loft",
    590:"Temple hall",591:"Rear exit",593:"High trail",595:"Outcrop",596:"Cliff trail",
    599:"Stone face",601:"Temple pit",602:"Inner temple",603:"Stone lift",
    605:"Treasure room",606:"Boulder hall",607:"Clock chamber",608:"Hidden room",
    610:"Door maze",611:"Passage",613:"Tablet",614:"Clock vault",615:"Lower chamber",
    619:"Forest path",624:"Forest depths",626:"Valley exit",627:"Upper valley",
    628:"Coral cave",629:"Northern pass",632:"West house",634:"West path",
    635:"East path",638:"Lake shore",640:"Center path",641:"Shell path",642:"Waterfall",
    639:"Lake depths",651:"Inn lobby",655:"West house",656:"East house",657:"Lodge",
    647:"Glass stairs",649:"Sanctuary",
    659:"Snow forest",661:"Ice cave",662:"Cave exit",663:"Frozen pond",
    664:"Lake shore",665:"Ice floes",666:"Lake cave",667:"Island",
    668:"Snow pass",671:"Icy path",672:"Forest path",673:"Rocky path",674:"Uphill",
    675:"Downhill",676:"Lonely tree",677:"Ice grotto",678:"Grotto depths",
    679:"North ridge",680:"Snow bridge",681:"Snow trail",682:"Blizzard",683:"Spring trail",
    687:"Cabin",688:"Cabin bunks",690:"First cave",691:"Boulder room",692:"Second cliff",
    694:"Upper cliff",695:"Final ascent",696:"Icicle hall",697:"Ice bridge",699:"Healing pool",
    700:"Crater edge",701:"Crater trail",704:"Ravine",
    706:"Vortex",707:"Vortex ridge",710:"Second barrier",711:"Third barrier",
    717:"Weapon shop",718:"Item shop",719:"Materia shop",721:"House",722:"Inn",
    728:"Coal engine",730:"Train cab",732:"Sector 8",733:"Upper works",734:"Lower works",
    735:"Access ladder",736:"Rail spur",737:"Tunnel fork",739:"Cannon road",
    744:"Crater rim",746:"Cave mouth",747:"Rock steps",749:"Cliff caves",750:"Inner caves",
    751:"First split",753:"Stone slides",754:"Rock shelf",755:"Right depths",
    756:"Second split",757:"Lake edge",758:"Marsh",759:"Lake depths",762:"River end",
    763:"Gathering",764:"Confluence",765:"Last ledges",766:"Final descent",
}

# In the short layout some labels describe the skipped destination. Use
# the physical floor names here to distinguish, for instance, floors 59 and 62.
RENAMED={117:"Station",120:"Security doors",127:"Reactor bridge",227:"Forecourt",
         234:"Floor 1",238:"Floor 59",263:"Lab",301:"Spiral stair",302:"Vault",
         303:"Lab corridor",405:"Submarine",514:"Forest fork",518:"Village",
         328:"Armory",340:"Watchtower",500:"Arena counter",506:"Wonder hall",511:"Race hall",
         520:"Shop loft",653:"Inn basement",588:"Temple entry",589:"Shrine",609:"Clock passage",
         612:"Mural",620:"Plant trail",621:"Treetops",622:"Forest gate",623:"Clearing",
         631:"Shell house",644:"Water curtain",745:"Cave entrance",752:"Right fork"}

# Foot connections where the game's regions touch. Each end still uses
# its region's requirements. Keep these separate from the local trails
# so no area ever depends on crossing an excluded region to get home.
BORDERS=(
    (139,146),          # Train to the Sector 7 station
    (146,156),(156,192),(172,191),
    (224,227),          # Upper wall to the Shinra forecourt, past the FMV
    (395,417),          # Junon reactor lift
    (457,496),(504,471),(460,728),  # Ropeway, prison chute and coal train
    (534,546),          # Sealed door above the Cave of the Gi
    (300,301),          # Mansion staircase
    (579,592),(587,586),
    (631,645),(642,644),
    (654,658),(682,686),(695,700),  # Snow route to the Whirlwind Maze
)

# Independent trails share vertices. Switches, timers, plot gates and
# one-way falls are replaced by reversible passages at their physical site.
TRAILS={
    "kalm":((328,335,329),(330,335,331,332),(334,333,335,336,337),
            (339,338,335,341,342),(338,340)),
    "mine":((351,350,349,352),(350,348)),
    "fort":((353,354,355,356,358),),
    "gelnika":((90,88,89,91),),
    "junon":((428,429,430,385,384,386,360,370,382,439,436,437),(439,440),
             (432,428,431),(428,433),(428,395,391,386),(386,387,361,360),
             (361,362,389,372,371,370),(361,390,371),(390,388,392,393,394,391),(387,360,363,361),
             (360,367,368,369),(367,378),(365,360,366),(360,373,379),
             (364,370,376,375,374),(377,370,380,381),
             (389,396,397,398,400),(398,399,402,401,389),(401,398),(392,404),
             (402,414,415,413,416)),
    "underwater":((405,407,427,426,425,424,423,422,421,420,419,418,417),
                  (424,426),(427,106,105,409)),
    "slums":((151,152),(148,151,149),(150,151,153),(151,154,155),(151,156,157),(156,158,159,160)),
    "reactor":((101,117,118,119,120,121,122,123,124,125),
               (119,110,107,108,109,111,138,139,140,142,141,161),
               (139,161),(140,161),(142,161),(163,161,162,164,167,168,166,169,129),
               (168,165,166),(127,126,128,102,129,130,131,132)),
    "church":((170,181,182,184,185,186,181,173,172,177,187,188,190),
              (173,171,181),(177,174,175),(177,176),(177,178),(177,179),(177,180)),
    "market":((191,192,194,195,205,206,207,210,211),(207,208,210),(207,209),
              (210,212,213,144,145,146),(195,214,218,216),(219,218,220),
              (205,222,223,224),*((195,n) for n in range(198,204)),(196,205,197),(205,204)),
    "tower":((227,228,229,230,231,238,239,241,242,245,247,248,250,256,262,264,266,268),
             (227,234,235,237),(235,236),(234,232,238),(235,232),(237,232),
             (239,240),(243,242,244),(245,246),(248,249),(250,252,253,254,251,250),
             (258,256,259,261),(262,263),(266,267),
             *((233,n) for n in (234,238,239,241,242,245,247,248,250,264,266,268))),
    "highway":((226,137,135,134,133,136),),
    "raid":((732,733,735,778,737,738,739,740,741),(733,734),(737,736)),
    "costa":((441,443,444),(445,443,446,447),(448,443,449)),
    "corel":((453,450,454),(455,450,457),(456,450,467,464,462,461,460,459,458),(461,468),(462,463),(465,464,466)),
    "prison":((473,471,478,479,480),(472,471,482,478),(479,482,104,478),
              (474,473,475),(476,473,477),(473,728,729,730)),
    "saucer":((496,497,498),(488,489),(505,506,507),(509,511,512),
              (491,492,495,493,494),(493,491),(486,487),(484,485),
              (499,500,502,504),(502,503,500),
              *((497,n) for n in (484,486,488,491,499,505,509)),
              *((n,m) for n in (486,491,499,505,509) for m in (484,486,488,491,499,505,509)
                if m in (484,488) or m>n)),
    "gongaga":((515,514,518,519,520),(515,516,517),(521,518,522),(523,518,524)),
    "cosmo":((525,527,531,540,544,541),(525,531,534),(535,531,536),
             (525,529,530),(525,532,533,537),(532,538),(525,539)),
    "gi":((546,547,548,549,550),),
    "nibel":((276,284,286,287),(284,297,298),(299,297,300),(284,270),(284,271,272),(284,273,274)),
    "basement":((301,302,303,304,307,309),),
    "mount":((312,313),(316,319),(311,312,317,313,318,319,321,314,315,317),
             (319,320,314),(315,316,322,323,326),(323,325)),
    "rocket":((553,557,554),(559,557,560),(557,555,556),(558,557,561,562,564,567,563,566),(564,570,568,565,569),(568,567),(568,564)),
    "wutai":((575,579,576),(579,578),(579,580,581,582),(579,581),(579,587),(579,577,585)),
    "pagoda":((586,103,588,589,590,591,103),(588,583),(589,584)),
    "dachao":((594,592,593,596,597),(593,595),(598,596,599)),
    "temple":((601,600,602,604,606,607,610,612,613),(602,603),(605,604,608,607),
              (604,607),(607,614),(607,615,609),(607,616,612),(610,611,613),(611,606)),
    "forest":((622,620,623,624),(620,621,623),(623,622)),
    "bone":((617,618,619,625,626),),
    "capital":((630,634,635,630,640,641,631),(632,634,636),(634,627,628,629),
               (638,635,633),(635,637,642),(637,639)),
    "altar":((644,645,646,647,648,649,646),),
    "mideel":((712,715,720,712),(717,712,718),(719,712,721),(722,712,716)),
    "snow":((650,654,651,652),(651,653),(655,654,656),(654,657)),
    "glacier":((675,676),(658,659,672,663,670,668),(658,672,664,665,667,666),
               (658,660,661,662),(658,676,672),(658,673,660),(658,670,671,673,664),
               (670,674,673,675,670),(671,676,674),(677,670,681),(677,678),
               (679,674,680,675,679),(674,683,675),(673,683,684),(682,681)),
    "cliff":((688,687,686,689,690,692,693,696,697,694,699,698,695),(690,691),(693,697)),
    "maze":((700,701,703,709,704,710,705,711,706,707,708),),
    "crater":((744,745,746,747,748,749,751,752,753,754,755,764,763,765,766,767),
              (749,750),(751,756,757,758,759,764),(756,760,761,762,764),(764,765)),
}
