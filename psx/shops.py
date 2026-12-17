"""Native PS1 vendor inventory, prices, re-sale and optional single-stock counters."""
import struct
from engine.data import AREAS,ULTIMATES,MATERIA,ITEMS,EQUIPMENT
from engine.settings import allowed_materia,stream
from engine.plan import PRICES
from .native import payload,symbol
from .title import jump,words
from .equipment import reserved

PATH="MENU/SHOPMENU.MNU"
START=0x4714
PRICE=0x6854
MAT=0x6e54
SELL={"0":None,"12.5":3,"25":2,"50":1,"100":0}

def stock(raw,index):
    if index>=32:raise ValueError("Vendor exceeds stock ledger")
    start=START+84*index
    title,count=struct.unpack_from("<HH",raw,start)
    if not 1<=count<=10:raise ValueError("Wrong store table")
    return title,list(struct.iter_unpack("<II",raw[start+4:start+4+count*8]))

def prices(raw,o,seed):
    low,high=PRICES[o["shopsanity"]]
    if o["shopsanity"]!="Vanilla":
        rng=stream(seed,"price-list")
        for table,n in ((PRICE,320),(MAT,96)):
            for i in range(n):
                struct.pack_into("<I",raw,table+4*i,rng.randint(low,high))

def vendors(raw,p):
    o=p.o
    loaded={}
    distinct=set()
    inventory=set(p.party)|set(o["inventory"])
    healing=o["healing_shop"]
    options={
        0:[(0,v) for v in ITEMS.values() if v<80],
        1:[(0,v) for v in EQUIPMENT.values()]+([] if o["exclude_ultimates"] else [(0,v) for v in ULTIMATES.values()]),
        2:[(1,MATERIA[m]) for m in allowed_materia(o)]}
    allowed=set(options[2])
    mixed=options[0]+options[1]+options[2]
    placeholders=reserved(o)
    for k,r in p.routes.items():
        ident=AREAS[k].shop
        if ident is None:continue
        title,items=stock(raw,ident)
        rng=stream(p.digest,"vendor/"+k)
        choices=[]
        reserve=healing and r.open(inventory)
        if reserve:choices.extend([(0,0),(0,1)]);healing=False
        for orig in items[len(choices):]:
            kind,num=orig
            group=2 if kind else int(num>=128)
            pick=orig
            if o["random_shops"] or (not kind and num in placeholders) or (kind==1 and orig not in allowed) or orig in choices or (
                    o["exclude_ultimates"] and kind==0 and num in ULTIMATES.values()):
                pool=options[group] if o["preserve_shop"] else mixed
                avail=[x for x in pool if x not in choices]
                if not avail and (not o["preserve_shop"] or not choices):
                    avail=[x for x in options[0] if x not in choices]
                if not avail:continue
                pick=rng.choice(avail)
            choices.append(pick)
        if o["unique_shops"]:
            for _ in range(40):
                if tuple(sorted(choices)) not in distinct:break
                tail=choices.pop()
                cat=2 if tail[0] else int(tail[1]>=128)
                pool=options[cat] if o["preserve_shop"] else mixed
                avail=[x for x in pool if x not in choices and x!=tail]
                if not avail:avail=[x for x in options[0] if x not in choices]
                choices.append(rng.choice(avail))
            if tuple(sorted(choices)) in distinct:raise ValueError("No unique shop assortment")
            distinct.add(tuple(sorted(choices)))
        start=START+84*ident
        struct.pack_into("<HH",raw,start,title,len(choices))
        raw[start+4:start+84]=b"".join(struct.pack("<II",*x) for x in choices).ljust(80,b"\xff")
        loaded[k]=choices
    if healing:raise ValueError("No reachable medicine vendor")
    return loaded

def transform(src,p):
    o=p.o
    raw=bytearray(src)
    def change(offset,expected,replacement):
        if raw[offset:offset+4]!=words(expected):raise ValueError(f"Bad shop opcode at {offset:#x}")
        raw[offset:offset+4]=words(replacement)
    prices(raw,o,p.digest)
    shops=vendors(raw,p)
    if o["no_selling"]:
        # Sell exits with the same sound and state transition as Quit.
        change(0x378c,0x10720036,0x1072004b)
    shift=SELL[o["sell_price"]]
    for pos,reg in ((0x3178,6),(0x31b4,2),(0x3e9c,4)):
        base=(reg<<16)|(reg<<11)
        change(pos,base|0x42,(reg<<11)|0x21 if shift is None else base|(shift<<6)|2)
    # Materia normally sell for AP, or 70x cost at mastery. The vanilla
    # default preserves this exception. Configured rates use the buy price.
    if o["sell_price"]!="50" or o["shopsanity"]!="Vanilla":
        for pos in (0x104c,0x10b0):
            code=words(0x2402ffff,0x10820008,0x00001021,0x308200ff,0x3c03801d,
                       0x8c6370e0,0x00021080,0x00431021,0x8c426000,0,0x03e00008,
                       0x00001021 if shift is None else 0x00021002|(shift<<6))
            raw[pos:pos+len(code)]=code
    if o["limited_stock"]:
        code=payload("shop")
        raw[0x6000:0x6000+len(code)]=code
        for pos,old,label in ((0x2d94,0x80028e00,"price"),(0x39b0,0x801d1c4c,"entry"),(0x3ce0,0x801d1c4c,"entry"),
                              (0x3d3c,0x801d1c4c,"entry"),(0x3a18,0x801d1c84,"can_buy_materia"),
                              (0x3a28,0x8002542c,"receive_materia"),(0x3cac,0x80025380,"receive_item")):
            change(pos,jump(old,True),jump(symbol("shop",label),True))
    return bytes(raw),shops

def apply(disc,p):
    if p.o["no_shops"]:return {}
    data,shops=transform(disc.read(PATH),p)
    disc.replace(PATH,data)
    return shops
