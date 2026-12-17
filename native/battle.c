/* US battle frame hooks. This module replaces a retail 4 KiB NOP pad. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef struct {
    u32 status,flags;
    u8 id,level,x0a,x0b,identity,attack,magic,evade;
    u8 anim,damage,back,size,dex,luck,x16,cover;
    u16 target,prev,physical,magical;
    u16 defense,mdef,index,absorb,mp,maxmp;
    u32 hp,maxhp;
    u8 spare[52];
} Actor;
_Static_assert(sizeof(Actor)==0x68,"actor ABI");
typedef struct {
    u16 boss,enemy;
    u8 scale;
    signed char bias;
    u8 onehp,frog,solo,sense,perma,fast;
    u32 reserved;
} Options;

#define ACTORS ((volatile Actor*)0x800f83e0)
#define CFG (*(volatile Options*)0x800d24f0)
#define EV ((volatile u8*)0x8009d388)
#define FORM (*(volatile u16*)0x800f83cc)
#define MEMBER(i) (*(volatile u8*)(0x8009cbdc+(i)))
#define FALLEN (*(volatile u16*)&EV[232])
#define GUEST(fn) ((void (*)(void))fn)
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
    GUEST(0x800c61c0)();
    int sum=0,count=0;
    for(int i=0;i<3;i++) {
        volatile Actor *a=&ACTORS[i];
        if(a->id==255||!a->level)continue;
        sum+=a->level;count++;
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
        if(FORM==924&&CFG.solo)max=(max+1)/2;
        max=limit(max,1,1000000);
        max=limit((max*pct+50)/100,1,9999999);
        a->hp=ratio(a->hp,a->maxhp,max);
        a->maxhp=max;
    }
}

