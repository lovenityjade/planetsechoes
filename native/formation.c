#include "actors.h"
enum { LOCATION,PLAYER,HYBRID,VANILLA };

static int limit(int v,int lo,int hi){return v<lo?lo:v>hi?hi:v;}
static u32 ratio(u32 value,u32 source,u32 target) {
    if(!value||!source)return value;
    if(value==source)return target;
    while(source>3000){source=(source+1)>>1;value=(value+1)>>1;}
    return value*(target/source)+(value*(target%source)+source/2)/source;
}
static int power(int n,int src,int dst){
    if(!n)return 0;
    return limit(n*(dst+8)/(src+8),1,255);
}
__attribute__((section(".entry"))) void entry(void) {
    CFG.roll=(*(volatile u32*)&EV[212]) ^ (*(volatile u32*)0x8009d264) ^ FORM;
    int sum=0,count=0;
    for(int i=0;i<3;i++) {
        volatile Actor *a=&ACTORS[i];
        if(a->id==255||!a->level)continue;
        sum+=a->level;count++;
        if(CFG.break_damage)LIMIT(i)=32766;
        if(CFG.onehp){a->maxhp=1;if(a->hp)a->hp=1;}
        if(CFG.frog)a->status|=0x800;
    }
    int party=count?sum/count:1;
    int boss=EV[218]||FORM==924;
    int mode=CFG.scale;
    int location=EV[219];
    int pct=boss?CFG.boss:CFG.enemy;
    u32 pool=*(volatile u32*)&EV[220];
    u32 base=0;
    for(int i=4;i<10;i++) {
        volatile Actor *a=&ACTORS[i];
        if(a->id!=255&&a->maxhp>base&&a->maxhp<10000000)base=a->maxhp;
    }
    for(int i=4;i<10;i++){
        volatile Actor *a=&ACTORS[i];
        if(a->id==255||!a->level||a->maxhp<2||a->maxhp>=10000000)continue;
        int original=a->level;
        int level=location?location:original;
        if(mode==PLAYER)level=party;
        if(mode==HYBRID)level=(level+party+1)/2;
        if(mode==VANILLA)level=original;
        level=limit(level+CFG.bias,1,99);
        if(mode!=VANILLA||CFG.bias){
            a->level=level;
            a->attack=power(a->attack,original,level);
            a->magic=power(a->magic,original,level);
            a->defense=power(a->defense,original,level);
            a->mdef=power(a->mdef,original,level);
            a->dex=power(a->dex,original,level);
        }
        u32 max=a->maxhp;
        if(mode!=VANILLA){
            if(boss){
                u32 player=400+10*party*party;
                u32 target=pool?pool:base;
                if(mode==PLAYER)target=player;
                if(mode==HYBRID)target=(target+player)/2;
                max=ratio(max,base,target);
            } else max=ratio(max,(original+6)*(original+6),(level+6)*(level+6));
        }
        if(FORM==924&&CFG.solo){
            max=(max+1)/2;
            a->attack=(a->attack*3+4)/5;
            a->magic=(a->magic*3+4)/5;
        }
        max=limit(max,1,1000000);
        max=limit((max*pct+50)/100,1,9999999);
        a->hp=ratio(a->hp,a->maxhp,max);
        a->maxhp=max;
    }
    if(FORM==924&&CFG.solo&&MEMBER(0)==0&&MEMBER(1)==255&&MEMBER(2)==255&&CFG.finale){
        ((void(*)(u32,u32,void*,int))0x80033e34)(CFG.finale,CFG.bytes,(void*)0x80121200,0);
        while(((int(*)(void))0x80034b44)()!=0){}
        CFG.prayer=1;
    }
}

