#include "actors.h"
enum { LOCATION,PLAYER,HYBRID,VANILLA };
#define LOOT ((const u16*)0x801f7c00)
#define VISIT (*(volatile u16*)&EV[230])

/* Only the active scene copy is altered. The counter is part of the memory
 * card and allows a replay to reproduce the same sequence without wall time. */
static unsigned reward(int steal) {
    unsigned normal=LOOT[0], rare=LOOT[1];
    if(steal && roll()*100u<CFG.rare*65536u)return LOOT[2+normal+roll()%rare];
    return LOOT[2+roll()%(steal?normal:normal+rare)];
}

void loot(void){
    unsigned mode=CFG.reroll;
    if(!mode||EV[218]||FORM==924||EV[226])return;
    CFG.roll=(*(volatile u32*)&EV[208])^(*(volatile u16*)&EV[212])^FORM^(++VISIT*0x9e3779b9u);
    for(int i=0;i<3;i++){
        volatile u8 *foe=(volatile u8*)(0x800f5f44+184*i);
        for(int j=0;j<4;j++){
            int rate=foe[136+j];
            volatile u16 *item=(volatile u16*)(foe+140+2*j);
            if(rate==255||*item==65535)continue;
            if(mode&(rate&128?2:1))*item=reward(rate&128);
        }
        volatile u16 *morph=(volatile u16*)(foe+160);
        if((mode&4)&&*morph!=65535)*morph=reward(0);
    }
}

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
__attribute__((noinline)) static int blocked(int id){
    return (CFG.magic && (id==2||id==21)) ||
           (CFG.items && (id==4||id==23)) ||
           (CFG.atk && (id==1||id==10||id==17||id==24||id==25||id==26||id==27));
}

__attribute__((noinline)) static void ensure_magic(int slot){
    /* Weapons can be swapped and materia can be removed. Build a temporary
       entry in the per-battle spell list, never in the saved inventory. */
    volatile u8 *spell=(volatile u8*)(0x8009d954+slot*0x440);
    int empty=-1;
    for(int i=0;i<56;i++){
        if(spell[i*8]==27)return;
        if(empty<0&&spell[i*8]==255)empty=i;
    }
    if(empty<0)return;
    volatile u8 *p=spell+8*empty;
    p[0]=27;p[1]=p[2]=p[3]=p[4]=p[6]=p[7]=0;p[5]=3;
}

void rules(int slot){
    volatile u8 *menu=COMMANDS(slot);
    /* BatIni can arrive from a previous phase with a full Limit meter
       and the Limit command already selected, even if the save has none. */
    if(CFG.limits||CFG.atk||MEMBER(slot)==10){
        GAUGES(slot)=0;
        HUD_GAUGE(slot)=0;
        *(volatile u16*)0x80163762&=~(1u<<slot);
        if(menu[0]==20){
            volatile u8 *attack=(volatile u8*)(0x800f39f0+6*slot);
            for(int i=0;i<6;i++)menu[i]=attack[i];
        }
    }
    int empty=-1,sense=0,magic=0;
    for(int j=0;j<16;j++){
        volatile u8 *c=menu+6*j;
        int id=c[0];
        if(blocked(id)){
            /* A blank command must also clear its cursor and modifier bytes. */
            c[0]=c[2]=255;c[3]=1;c[1]=c[4]=c[5]=0;
            id=255;
        }
        if(id==6)sense=1;
        if(id==2||id==21)magic=1;
        if(id==255&&empty<0)empty=j;
    }
    if(CFG.atk){
        ensure_magic(slot);
        if(!magic&&empty>=0){
            volatile u8 *c=menu+6*empty;
            c[0]=2;c[1]=1;c[2]=35;c[3]=c[4]=c[5]=0;
            while(empty<16&&menu[empty*6]!=255)empty++;
            if(empty==16)empty=-1;
        }
    }
    if(CFG.free_sense&&!sense&&empty>=0){
        volatile u8 *c=menu+6*empty;
        c[0]=6;c[1]=0;c[2]=31;c[3]=c[4]=c[5]=0;
    }
    if(menu[0]==255){
        for(int i=1;i<16;i++){
            if(menu[i*6]==255)continue;
            for(int k=0;k<6;k++){
                u8 tmp=menu[k];
                menu[k]=menu[i*6+k];
                menu[i*6+k]=tmp;
            }
            break;
        }
    }
    if(CFG.atk){
        /* The battle menu rebuilds its first slot from two six-byte shadows
           each turn (normal attacks and command replacements). */
        volatile u8 *base=(volatile u8*)(0x800f39f0+6*slot);
        for(int k=0;k<6;k++)base[k]=base[20+k]=menu[k];
        ((void(*)(int,int))0x800a4f60)(slot,1);
    }
}

void escape_rules(void) {
    /* EV[226] is reserved for exceptional encounters. */
    int special=EV[226];
    if(special==2){ARENA|=8;return;}
    if(special!=1&&(EV[218]||FORM==924))return;
    if(special==1 || CFG.flee){
        ARENA&=~8;
        *(volatile u16*)0x800f7db2=0;
        *(volatile u16*)0x800f7db6=1;
    }else if(CFG.stay)ARENA|=8;
}

__attribute__((section(".entry"))) void entry(void) {
    if(!CFG.active)loot();
    CFG.reduced=0;
    CFG.roll=(*(volatile u32*)&EV[212]) ^ (*(volatile u32*)0x8009d264) ^ FORM;
    escape_rules();
    int sum=0,count=0;
    for(int i=0;i<3;i++) {
        volatile Actor *a=&ACTORS[i];
        if(a->id==255||!a->level)continue;
        rules(i);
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
        if(CFG.show_hp && a->id!=255){
            ((void(*)(int))0x800a7090)(i);
            *(volatile u8*)0x8009d7bf|=0x40;
        }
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
        if(boss&&max<a->maxhp)CFG.reduced|=1u<<(i-4);
        update_enemy(i,ratio(a->hp,a->maxhp,max));
        a->maxhp=max;
    }
    if(FORM==924&&CFG.solo&&MEMBER(0)==0&&MEMBER(1)==255&&MEMBER(2)==255&&CFG.finale){
        ((void(*)(u32,u32,void*,int))0x80033e34)(CFG.finale,CFG.bytes,(void*)0x80121200,0);
        while(((int(*)(void))0x80034b44)()!=0){}
        CFG.prayer=1;
    }
}

