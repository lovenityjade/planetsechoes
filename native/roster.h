/* Save-map ABI for the US field, battle and results overlays. */
#pragma once
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef struct {
    u8 id,level,stats[6],bonus[6],tier,gauge,label[12];
    u8 weapon,armor,accessory,flags,row,progress;
    u16 limits,kills,uses[3];
    u16 hp,basehp,mp,basemp;
    u32 flags2;
    u16 maxhp,maxmp;
    u32 xp,slots[16],next;
} Record;
_Static_assert(sizeof(Record)==132,"US save record");
#define HEROES ((volatile Record*)0x8009c738)
#define EV ((volatile u8*)0x8009d388)
#define MEMBER(i) (*(volatile u8*)(0x8009cbdc+(i)))
#define FALLEN (*(volatile u16*)&EV[232])
#define LOST_AERITH (EV[173]&32)
#define INVENTORY ((volatile u16*)0x8009cbe0u)
#define MATERIA ((volatile u32*)0x8009ce60u)
#define COINS (*(volatile u32*)0x8009d260u)
#define ROSTER ((EV[167]|((u32)(EV[168]&1)<<8)))
static inline unsigned living(void) {
    return ROSTER & ~FALLEN & ~(LOST_AERITH?8u:0u);
}
static inline int in_party(int id) {
    return MEMBER(0)==id||MEMBER(1)==id||MEMBER(2)==id;
}

/* Use the engine's existing flashback portrait and battle ID. When that
 * character is active, displace an off-party record into story variables.
 * Keep the key, racing, world map, shop and tracker bytes intact. */
#define GUEST_ID 10
#define SECRET (EV[169]&1u)
#define GUEST_MAP (*(volatile u32*)0x800491f8u)
static inline unsigned displaced(void){return (EV[169]>>1)&15;}
static inline int slot_for(int id){return id==GUEST_ID?(int)GUEST_MAP:id;}
static inline int playable(unsigned id){return id<9||(id==GUEST_ID&&SECRET);}
static inline volatile u8 *extra(unsigned i){
    /* The old chapter masks and part of event bank 3. Keep the chocobo
       stable records, names, stamina and minigame counters intact. */
    if(i<68)return &EV[16+i];
    return (volatile u8*)0x8009d308+(i-68);
}
static inline void exchange(unsigned slot){
    volatile u8 *data=(volatile u8*)&HEROES[slot];
    for(unsigned i=0;i<132;i++){
        volatile u8 *backup=extra(i);
        u8 b=*backup;
        *backup=data[i];
        data[i]=b;
    }
}
static inline void restore_members(void){
    if(!SECRET)return;
    unsigned pos=displaced();
    if(pos&&pos<=9){
        exchange(pos-1);
        EV[169]=1;
    }
    GUEST_MAP=7;
}
static inline void place_members(void){
    if(!SECRET||!in_party(GUEST_ID))return;
    unsigned slot=7;
    while(in_party(slot))slot=slot==8?5:slot+1;
    if(slot==displaced()-1){
        GUEST_MAP=slot;
        return;
    }
    restore_members();
    exchange(slot);
    EV[169]=1|((slot+1)<<1);
    GUEST_MAP=slot;
}


/* Both field events and post-combat transitions use the same reserve order.
   Call between restore_members() and place_members() for the hidden guest. */
static inline void form_living_party(int showdown,int replace,unsigned capacity) {
    unsigned alive=living()|((SECRET&&!(FALLEN&1024))?1024:0);
    if(SECRET&&(FALLEN&1024))*extra(44)=*extra(45)=0;
    unsigned n=0;
    for(int i=0;i<9;i++){
        if(!(FALLEN&(1u<<i)))continue;
        HEROES[i].hp=0;
        /* Prevent revival through the PHS or a field restore. */
        ((volatile u8*)0x8009d78a)[i>>3]&=~(1u<<(i&7));
    }
    if(showdown && (FALLEN&1))EV[238]=1;
    for(int i=0;i<3;i++){
        unsigned id=MEMBER(i);
        if(!playable(id))continue;
        if(!(alive&(1u<<id)))continue;
        if(MEMBER(n)!=id)EV[239]=1;
        MEMBER(n++)=id;
        alive&=~(1u<<id);
    }
    if(replace){
        for(int i=0;i<9 && n<capacity;i++){
            if(!(alive&(1u<<i))||!HEROES[i].hp)continue;
            MEMBER(n++)=i;
            EV[239]=1;
        }
        if((alive&1024)&&n<capacity&&(*extra(44)||*extra(45))){
            MEMBER(n++)=10;
            EV[239]=1;
        }
    }
    if(n==0)EV[238]=1;
    EV[180]=n;
    while(n<3){
        if(MEMBER(n)!=255)EV[239]=1;
        MEMBER(n++)=255;
    }
    for(int i=0;i<3;i++)EV[240+i]=MEMBER(i)==255?254:MEMBER(i);
}
