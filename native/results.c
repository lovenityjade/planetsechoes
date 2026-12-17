/* Loaded with the original result overlay after combat. No logic relies
 * on a particular party order or on characters still in flashback slots. */
#include "roster.h"
typedef struct {
    u8 split,shared,cap,onehp,tax,perma,no_limits,random_limits;
    u8 order[9][8];
    u8 knowledge;
} Options;
#define CFG (*(volatile const Options*)0x801b1f00)
#define REWARD (*(volatile u32*)0x8009d7d8)
#define LOOT (*(volatile u32*)0x8009d7e0)
#define STATUS(i) (*(volatile u32*)(0x800f83e0+(i)*104))

__attribute__((section(".entry"))) void entry(void) {
    ((void(*)(void))0x800254d8)(); /* clear the retail mastery notification queue */
    int n=0;
    for (int i=0;i<3;i++){
        int id=MEMBER(i);
        if(!playable(id)) continue;
        if(CFG.perma&&(STATUS(i)&1)) FALLEN|=1u<<id;
        if(!(STATUS(i)&0x4001)) n++;
    }
    if(CFG.split&&n>1)REWARD/=n;
    if(CFG.tax){
        u32 gil=LOOT;
        u32 net=100-CFG.tax;
        LOOT=gil/100*net+gil%100*net/100;
    }
}

/* The retail level-up and results screen share this structure. Keep level,
 * EXP, HP gains and the animated gauge consistent at the chosen ceiling. */
typedef struct {
    u32 rank;
    u8 id,level,reserved[38];
    u32 before,after,delta,previous;
    u32 thresholds[16],base,next;
} Level;
_Static_assert(__builtin_offsetof(Level,before)==0x2c,"level calculation ABI");
static u32 need(Level *l,int level) {
    return ((u32(*)(Level*,int))0x801b1320)(l,level);
}
void growth(Level *l) {
    if(CFG.cap<99 && l->delta){
        u32 stop=need(l,CFG.cap-1);
        u32 remaining=l->before<stop?stop-l->before:0u;
        if(l->delta>remaining)l->delta=remaining;
    }
    ((void(*)(Level*))0x801b1204)(l);
}

void award(volatile Record *h,unsigned amount,int slot){
    ((void(*)(volatile Record*,u32,int))0x801b0ef8)(h,amount,slot);
    if(CFG.onehp){
        h->basehp=h->maxhp=1;
        if(h->hp)h->hp=1;
    }
}
void reserves(void) {
    unsigned mask=living();
    u32 xp=CFG.shared?REWARD:REWARD/2;
    restore_members();
    for(int i=0;i<9;i++){
        if(!(mask&(1u<<i))||in_party(i)) continue;
        volatile Record *h=&HEROES[i];
        unsigned hp=h->basehp,mp=h->basemp;
        award(h,xp,-1);
        if(h->hp){
            if(hp<h->basehp)h->hp+=h->basehp-hp;
            if(mp<h->basemp)h->mp+=h->basemp-mp;
        }
    }
    place_members();
}

unsigned learns(volatile Record *h,int kills,int uses) {
    u16 previous=h->limits;
    if(CFG.no_limits||h->id==10){ h->gauge=0; h->limits=0; return 0; }
    /* The normal kill/use thresholds must only trigger once, even when
       the associated ability moved to another tier in the shuffled order. */
    volatile u16 *history=(volatile u16*)&EV[256+96];
    int roll=CFG.random_limits && h->id<9;
    if(roll)h->limits=history[h->id]|1;
    unsigned bits=((unsigned(*)(volatile Record*,int,int))0x801b17cc)(h,kills,uses);
    if(!roll)return bits;
    history[h->id]=h->limits;
    u16 next=previous;
    for(int n=0;n<8&&bits;n++) {
        u8 slot=CFG.order[h->id][n];
        if(slot>=10)break;
        if(next&(1u<<slot))continue;
        next|=1u<<slot;
        if(CFG.knowledge&&((h->id==6&&slot==0)||(h->id==7&&slot<9)))
            next|=2u<<slot;
        bits&=bits-1;
    }
    h->limits=next;
    return next^previous;
}
