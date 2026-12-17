/* Real-time reserve actions share FFVII's own text queue. They leave the
 * target alive for the engine's final hit, death AI, EXP and item handling. */
#pragma once
#define MSG (*(volatile u16*)0x800f7dbe)
#define DURATION (*(volatile u16*)0x800f7dc0)
#define HELPERS ((EV[168]>>1)&7)
#define TURKS (EV[176]&16)

static void notice(const char *text){
    u8 b[40];
    int i=0;
    while(text[i]&&i<39){b[i]=text[i]-32;i++;}
    b[i]=255;
    MSG=0x100+((unsigned(*)(u8*,void*))0x800a5eb0)(b,0);
    DURATION=32;
}
__attribute__((noinline)) static int ready(int i){
    volatile Actor *a=ACTORS+i;
    return a->id!=255 && a->level && a->hp && !(a->status&KO);
}

__attribute__((noinline)) static void jessie(void){
    int hurt=0;
    for(int i=0;i<3;i++)if(ready(i)&&ACTORS[i].hp*3<ACTORS[i].maxhp*2)hurt++;
    for(int i=0;i<3;i++){
        if(!ready(i))continue;
        volatile Actor *a=ACTORS+i;
        if(hurt){
            u32 v=a->hp+(a->maxhp+3)/4;
            a->hp=v>a->maxhp?a->maxhp:v;
            DISPLAY_HP(i)=a->hp;
        }else{
            a->status|=0x30000; /* Barrier and MBarrier */
            a->defense+=a->defense<245?10:0;
        }
    }
    notice(hurt?"Jessie - First Aid":"Jessie - Cover Fire");
}

__attribute__((noinline)) static void strike(int idx,unsigned amount){
    volatile Actor *a=ACTORS+idx;
    if(a->hp>1)update_enemy(idx,a->hp>amount?a->hp-amount:1);
}

__attribute__((noinline)) void assist(int member){
    int level=0,pick=0;
    unsigned count=0;
    for(int i=0;i<3;i++)if(ready(i)&&ACTORS[i].level>level)level=ACTORS[i].level;
    for(int i=4;i<10;i++)if(ready(i)&&roll()%++count==0)pick=i;
    if(!level||!pick)return;
    unsigned damage=level*10+40;
    if(member==0){
        jessie();
        strike(pick,damage>>2);
    }else if(member==1){
        for(int i=4;i<10;i++)if(ready(i))strike(i,damage);
        notice("Wedge - Avalanche Bomb");
    }else if(member==2){
        strike(pick,damage*2);
        notice("Biggs - Deadeye");
    }else if(member==3){
        strike(pick,damage*2);
        notice("Turks - Crossfire");
    }else{
        /* Hostile Turks can interfere in ordinary fights only. */
        for(int i=0;i<3;i++)if(ready(i))strike(i,ACTORS[i].maxhp>>3);
        notice("Turks - Ambush");
    }
}

static void reserve(void){
    if(DURATION)return;
    if(CFG.overflow){
        CFG.overflow=0;
        notice("Damage limit reached!");
        return;
    }
    if(CFG.prayer||CFG.ticks%149!=92)return;
    int pool=(CFG.team?HELPERS&~CFG.ko:0);
    if(TURKS)pool|=8;
    else if(CFG.guests&&!EV[218]&&FORM!=924&&roll()<13107)pool|=16;
    if(!pool)return;
    int pick=0;
    unsigned n=0;
    for(int i=0;i<5;i++)if(pool&(1<<i)&&roll()%++n==0)pick=i;
    assist(pick);
}

