"""Shared ABI for field event scripts, battle hooks and the read-only companion."""
from engine.data import AREAS,BOSSES,HEROES,KEYS,RELICS,SUMMONS,SUPPORTS,TURKS,VEHICLES
from engine.goals import GOALS
from .vm import addw,bit,number,setb,setw

# These pools replace chapter event flags. Keep 3:207 (world map) and the
# original key-item, vehicle and menu bits untouched.
SAVE=0x8009c6e4
ORIGINS={1:0xba4,2:0xba4,3:0xca4,4:0xca4,11:0xda4,12:0xda4,13:0xea4,14:0xea4}
def offset(bank,index):return ORIGINS[bank]+index
def flag(first,n,bank=3):return bank,first+n//8,n%8
COUNTS={name:96+2*i for i,name in enumerate(GOALS)}
VALIDATED={name:flag(146,i) for i,name in enumerate(GOALS)}
VISITED={name:flag(150,i) for i,name in enumerate(AREAS)}
HEARD={name:flag(156,i) for i,name in enumerate(AREAS)}
BOSSES_WON={boss:flag(162,i) for i,boss in enumerate(BOSSES)}
HERO={name:flag(167,i) for i,name in enumerate((*HEROES,*SUPPORTS,*TURKS,"Sephiroth"))}
SPELL={name:flag(170,i) for i,name in enumerate(SUMMONS)}
OWN={k:flag(64,n,1) for k,n in KEYS.items()} | HERO | SPELL | {
    k:flag(172,i) for i,k in enumerate((*VEHICLES,*RELICS,"Silver Feather","Zack","Ghost",
          "Silver Chocobo","Sapphire","Red Army","Fate","Figurines","Avalanche","Meeting"))}
OPTION={k:flag(176,i) for i,k in enumerate(("encounters","completed","intro","airborne","reveal","shortcuts",
                           "credits","end","victory","healed","sapphire","vouchers","wall","date","grace","escape"))}
REPORTS=178
FIGURES=179
PARTY_COUNT=180
GEAR=181
PENDING=182
PENDING_RESULT=183
LAST_ROOM=184
WELCOME=186
MODE=187
SHARDS=COUNTS["shards"]
TIMER=188
PROGRESS=192
SEAL=208
# Virtual changes for tracker planning. Actual key and recruit masks never change.
SIMULATED={name:flag(216,i) for i,name in enumerate(OWN)}
def done(n):
    if not 0<=n<512:raise ValueError("Location flag capacity exceeded")
    return flag(192,n,11)

def plus(key,n=1):return addw(4,COUNTS[key],n)
def show(key,slot=0):return number(4,COUNTS[key],slot)
def clear(seed,encounters):
    raw=bytearray()
    for bank,lo,hi in ((4,96,206),(4,208,248),(12,192,256),(2,64,72)):
        for i in range(lo,hi,2):raw.extend(setw(bank,i,0))
    for i,b in enumerate(b"PE"+bytes.fromhex(seed[:8])):raw.extend(setb(3,SEAL+i,b))
    if encounters:raw.extend(bit(*OPTION["encounters"]))
    return bytes(raw)

def abi(plan):
    def single(value):
        bank,index,mask=value
        return (offset(bank,index),mask)
    def group(flags):return {str(k):single(v) for k,v in flags.items()}
    return dict(base=SAVE,seal=offset(3,SEAL),
        counters={k:offset(4,v) for k,v in COUNTS.items()},flags=group(OPTION),
        approved=group(VALIDATED),areas=group({k:VISITED[k] for k in plan.routes}),
        items=group({k:v for k,v in OWN.items() if k in (*HEROES,*VEHICLES,*KEYS,*RELICS,*SUMMONS,*SUPPORTS)}),
        bosses=group(BOSSES_WON),locations={c.id:single(done(i)) for i,c in enumerate(plan.checks)})

