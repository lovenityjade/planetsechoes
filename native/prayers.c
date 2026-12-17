/* This module runs only in the solo finale. Cloud uses model slot zero.
   A cut-in is decompressed above the largest possible high-detail Cloud
   model. Neither area overlaps the spell, Super Nova or audio buffers. */
#include "actors.h"
#define BASE ((const u8*)0x80121200u)
#define OFFSETS ((const u32*)0x80122a00u)
#define BUFFER ((void*)0x8011b000u)
#define RENDER (*(volatile u16**)0x801517c0)
#define HASTE 0x100u
#define REGEN 0x8000u
#define BARRIER 0x10000u
#define MBARRIER 0x20000u
#define PEERLESS 0x800000u
#define MAXIMUM 2
#define SOLDIER 1

static unsigned boost(unsigned v,unsigned n){
    return v+n>255?255:v+n;
}
static void protect(volatile Actor *cloud){
    cloud->hp=cloud->maxhp;
    cloud->mp=cloud->maxmp;
    cloud->attack=cloud->magic=cloud->dex=cloud->luck=cloud->evade=255;
    cloud->defense=cloud->mdef=510;
    cloud->status=HASTE|PEERLESS|REGEN;
}
static void hit(unsigned dmg){
    for(int i=4;i<10;i++){
        volatile Actor *foe=ACTORS+i;
        if(foe->id==255 || !foe->hp || foe->status&1)continue;
        /* The engine must process the real killing blow and death script. */
        update_enemy(i,foe->hp>dmg?foe->hp-dmg:1);
    }
}
void effect(int n){
    volatile Actor *cloud=ACTORS;
    CFG.party_mask|=1u<<n;
    switch(n){
        case 1:
            cloud->status|=BARRIER|MBARRIER;
            cloud->defense=boost(cloud->defense,55);
            cloud->mdef=boost(cloud->mdef,55);break;
        case 2:
            cloud->status=(cloud->status&~0x600u)|HASTE;
            cloud->attack=boost(cloud->attack,70);break;
        case 3:cloud->hp=cloud->maxhp; cloud->mp=cloud->maxmp;break;
        case 4:cloud->defense=boost(cloud->defense,95);cloud->status|=REGEN;break;
        case 5:cloud->mp=cloud->maxmp;cloud->evade=boost(cloud->evade,40);break;
        case 6:cloud->luck=255;cloud->status|=REGEN;break;
        case 7:cloud->magic=boost(cloud->magic,95);cloud->status|=MBARRIER;break;
        case 8:hit(300+cloud->level*60);break;
        case 9:CFG.applied|=SOLDIER;break;
        case 10:CFG.applied|=MAXIMUM;protect(cloud);break;
    }
}
/* Random selection from eligible, recruited allies without replacement. */
int choose(void){
    unsigned remaining=ROSTER&~CFG.party_mask&~1u;
    if(LOST_AERITH)remaining&=~8u;
    /* One secret roll per finale. Ghost requires the optional farewell. */
    if(CFG.zack && !(CFG.party_mask&1)){
        CFG.party_mask|=1;
        if((EV[173]&1) && roll()<66){
            if(CFG.legends)return 9;
            if(LOST_AERITH&&(EV[173]&2)&&(ROSTER&8))return 10;
        }
    }
    int chosen=0;
    unsigned count=0;
    for(int i=1;i<=8;i++){
        if(!(remaining&(1u<<i)))continue;
        count++;
        if(roll()%count==0)chosen=i;
    }
    return chosen;
}
__attribute__((section(".entry"))) void entry(void){
    if(CFG.applied&MAXIMUM)protect(ACTORS);
    if((ACTORS[0].status&KO)||!ACTORS[0].hp)return;
    if((CFG.applied&SOLDIER) && !(CFG.ticks%45))hit(150);
    if(!CFG.timer){
        CFG.timer=100+roll()%76;
        return;
    }
    CFG.timer--;
    if(!CFG.timer){
        int n=choose();
        CFG.timer=116+roll()%134;
        if(n&&OFFSETS[n]){
            effect(n);
            ((void(*)(const void*,void*))0x80034bb0)(BASE+OFFSETS[n],BUFFER);
            CFG.seen=56;
        }
    }
    if(CFG.seen){
        CFG.seen--;
        u16 rect[4]={52,RENDER[1]+14,216,56};
        ((void(*)(u16*,void*))0x80044000)(rect,BUFFER);
    }
}
