/* Field VM extension. This code runs entirely on the original console. */
#include "roster.h"
typedef struct {
    u8 recruitment,cap,perma,showdown,replace,capacity,onehp,no_limits;
    u8 progressive,sort,fast,text,cursor,lava,ironman,no_duplication;
    u8 sapphire,army,instant_breed,reserved;
    u32 palette;
} Options;
#define CFG (*(volatile const Options*)0x800dc680)
#define BYTES ((volatile u8 *)0x8009c6e4u)
#define WORD(idx) (*(volatile u16*)&EV[idx])
#define CLOCK (*(volatile u32*)&BYTES[0xb80])
#define COMMAND EV[236]
#define RECIPIENT EV[237]
#define OVER EV[238]
#define REFORM EV[239]
#define RAW ((const volatile u8*)0x80082268)
#define THRESHOLDS ((const volatile u16*)0x800730d0)
typedef int (*Opcode)(void);
#include "stable.h"

/* Called just before the original ASK confirmation branch. s1 points
 * at this window's short cursor and s3 is its last permitted line. All
 * generated prompts put their non-committing choice on the final line.
 * The engine already translated any user-remapped controller buttons.
 */
__asm__(".text\n.set push\n.set noreorder\n.globl confirm_choice\nconfirm_choice:\n"
        "andi $8,$2,64\nbeqz $8,1f\nandi $2,$2,32\n"
        "sh $19,0($17)\nori $2,$0,32\n"
        "1: jr $31\nnop\n.set pop\n");

/* The US field loader reuses the two menu TIMs in VRAM after battle.
 * Sample a row of the alphabet before drawing any prompts. A bad upload
 * can otherwise survive even opening and closing the equipment menu.
 * Re-read the original compressed WINDOW.BIN only on a mismatch. At this
 * point the MIM is expanded and the loader's 1b0000 staging area is free.
 * Stop before the third archive member (the boot-only character widths).
 */
static void check_windows(void){
    u16 rect[]={896,300,64,1};
    u32 row[32];
    void (*sync)(int)=(void(*)(int))0x80043dd8;
    sync(0);
    ((void(*)(void*,void*))0x80044064)(rect,row);
    sync(0);
    u32 check=0;
    for(int i=0;i<32;i++)check+=row[i];
    if(check==0x7cb71700)return;
    void *archive=(void*)0x801b0000,*tim=(void*)0x801c0000;
    ((void(*)(int,void*,int))0x80014578)(1,archive,0);
    ((void(*)(int))0x800145bc)(0);
    ((void(*)(void*))0x80015b44)(archive);
    for(int i=0;i<2;i++){
        if((u16)((int(*)(void))0x80015b50)()!=0)break;
        ((void(*)(void*))0x80015bc0)(tim);
        ((void(*)(void*))0x80014980)(tim);
        sync(0);
    }
    /* The first sheet contains empty slots for three party portraits.
     * Use the US TIM loader and put each CLUT straight into its live slot. */
    const volatile u32 *faces=(const volatile u32*)0x80048fe8;
    for(int i=0;i<3;i++){
        unsigned id=MEMBER(i);
        if(!playable(id))continue;
        ((void(*)(u32,u32,void*,int))0x80033f40)(faces[2*id],faces[2*id+1],tim,0);
        ((void(*)(void*,int,int,int,int))0x80025d14)(tim,960,312+48*i,256,493+i);
        sync(0);
    }
    ((void(*)(void*))0x80025cd4)((void*)0x800756f8);
    sync(0);
}

/* The MIM is expanded before the DAT read begins. Its initial rectangle
 * contains only the background CLUTs. Keep transparent black, the STP bit,
 * menu textures, playable models and the user's source image intact. */
void background(u32 lba,u32 len,void *dest,int mode){
    check_windows();
    volatile u16 *m=(volatile u16*)0x80128000;
    u32 count=(u32)m[4]*m[5];
    if(CFG.palette&&m[2]==0&&m[3]==480&&m[4]==256&&m[5]<=32&&
       *(volatile u32*)m==12+2*count){
        unsigned field=*(volatile u16*)0x8009a05c;
        unsigned order=((field^CFG.palette)*0x9e3779b1u)%5;
        unsigned a=order==0||order==2?5:order==3?0:10;
        unsigned b=order==0||order==3?10:order==4?5:0;
        unsigned d=order==0||order==4?0:order==2?10:5;
        for(unsigned i=6;i<6+count;i++){
            u16 c=m[i];
            unsigned x=(c>>a)&31,y=(c>>b)&31,z=(c>>d)&31;
            m[i]=(c&0x8000)|x|(y<<5)|(z<<10);
        }
    }
    ((void(*)(u32,u32,void*,int))0x80033e74)(lba,len,dest,mode);
}

/* Mirror the rank tables the US result overlay uses. Characters keep any
 * innate stat variance, bonus points, gear and limit setup from the seed. */
static int weight(unsigned id,unsigned stat,unsigned lv){
    unsigned rank=lv<61?(lv?lv-1:0)/10:6+(lv-61)/20;
    return RAW[0x21c+16*RAW[id*56+stat]+2*rank];
}
static unsigned xp(unsigned id,unsigned lv){
    unsigned total=0,rate=weight(id,8,lv);
    for(unsigned n=1;n<=lv;n++)total+=rate*n*n/10;
    return total;
}
static unsigned bounded(unsigned v,unsigned cap){return v<cap?v:cap;}
void recruit(unsigned id){
    if(id>=9)return;
    volatile Record *h=&HEROES[id];
    if(ROSTER&(1u<<id)){
        /* A second recruitment is a permanent STR/VIT bonus on the
           original save record. It cannot heal, revive or count twice. */
        for(unsigned i=0;i<2;i++){
            unsigned total=h->stats[i]+h->bonus[i];
            if(total<255)h->bonus[i]+=bounded(255-total,5);
        }
        return;
    }
    if(CFG.recruitment>1)return;
    unsigned sum=0,high=0,count=0;
    for(int i=0;i<3;i++){
        unsigned other=MEMBER(i);
        if(!playable(other)||other==id)continue;
        unsigned lv=other==10?*extra(1):HEROES[other].level;
        sum+=lv;
        if(high<lv)high=lv;
        count++;
    }
    if(!count)return;
    unsigned lv=bounded(CFG.recruitment?high:sum/count,CFG.cap);
    unsigned start=h->level;
    if(lv<=start)return;
    for(unsigned i=0;i<6;i++){
        unsigned change=weight(id,i,lv-1)*(lv-start);
        h->stats[i]=bounded(h->stats[i]+(change+50)/100,255);
    }
    unsigned hp=h->basehp,mp=h->basemp;
    for(unsigned n=start;n<lv;n++){
        hp+=weight(id,6,n);
        unsigned rate=weight(id,7,n);
        mp+=rate*(n+1)/10-rate*n/10;
    }
    h->basehp=h->hp=h->maxhp=CFG.onehp?1:bounded(hp,9999);
    h->basemp=h->mp=h->maxmp=bounded(mp,999);
    h->level=lv;
    h->xp=xp(id,lv-1);
    h->next=lv==99?0:xp(id,lv)-h->xp;
    h->progress=lv==99?61:0;
}

static void sort_items(void) {
    /* Stable, in-place. Both normal and rare stacks use nine-bit IDs. */
    for(unsigned i=1;i<320;i++){
        u16 item=INVENTORY[i];
        if(item==65535)continue;
        unsigned j=i;
        while(j && (INVENTORY[j-1]&511)>(item&511)){
            INVENTORY[j]=INVENTORY[j-1];
            j--;
        }
        if(j!=i)INVENTORY[j]=item;
    }
}
static volatile u32 *orb(unsigned n){
    if(n<200)return &MATERIA[n];
    unsigned hero=(n-200)>>4;
    return (living()&(1u<<hero))?&HEROES[hero].slots[(n-200)&15]:(volatile u32*)0;
}
void synchronise_orbs(void){
    u8 count[96];
    for(unsigned i=0;i<96;i++)count[i]=0;
    /* Count bag and equipped copies once. Enemy Skill holds a spell bitfield. */
    for(unsigned i=0;i<200+9*16;i++){
        volatile u32 *m=orb(i);
        if(!m)continue;
        unsigned id=(u8)*m;
        if(id<96&&id!=44&&count[id]<5)count[id]++;
    }
    for(unsigned i=0;i<200+9*16;i++){
        volatile u32 *m=orb(i);
        if(!m)continue;
        unsigned id=(u8)*m;
        if(id>=96||count[id]<2)continue;
        u32 floor=0;
        for(unsigned k=0;k+1<count[id];k++){
            u16 points=THRESHOLDS[id*10+k];
            if(points==65535)break;
            floor=points*100;
        }
        if((*m>>8)<floor)*m=id|(floor<<8);
    }
}

void roster(void){
    if(!CFG.perma&&!LOST_AERITH)return;
    form_living_party(CFG.showdown,CFG.replace,CFG.capacity);
}
__attribute__((noinline)) static void steps(void) {
    u32 xy=WORD(198)|((u32)WORD(200)<<16);
    if(xy==*(volatile u32*)&EV[244])return;
    *(volatile u32*)&EV[244]=xy;
    if((CFG.sapphire||CFG.army)&&!EV[226]){
        /* One draw per moving sample. Mix a persistent counter and the
         * seed so pacing in the same place cannot force a specific roll. */
        u32 roll=(++WORD(214)^*(volatile u32*)&EV[208]^xy)*0x9e3779b1u;
        roll^=roll>>16;
        if(CFG.sapphire&&!(EV[173]&8)&&!(roll&32767))EV[226]=1;
        else if(CFG.army&&!(EV[173]&16)&&(roll&8191)==1)EV[226]=2;
    }
    if(!CFG.lava)return;
    for(int i=0;i<3;i++){
        unsigned id=MEMBER(i);
        if(!playable(id))continue;
        volatile Record *h=&HEROES[slot_for(id)];
        unsigned cost=1+h->maxhp/100;
        if(h->hp)h->hp=h->hp<=cost?1:h->hp-cost;
    }
}
/* Retail equipment and item menus have no field event callback. At a
 * safe landing, compare only saved gameplay data, never the live clock,
 * position, menu cursor or preview flags. The previous sample travels
 * with the card. Zero denotes a new game or a pre-sample save. */
static void changed(void){
    u32 h=2166136261u;
    const volatile u32 *p=(const volatile u32*)HEROES;
    const volatile u32 *end=(const volatile u32*)&COINS+1;
    while(p<end)h=(h^*p++)*16777619u;
    for(int i=96;i<182;i++)h=(h^EV[i])*16777619u;
    volatile u32 *prior=(volatile u32*)&EV[252];
    h|=1;
    if(*prior&&*prior!=h)EV[234]|=4;
    *prior=h;
}
static void stats(void) {
    const u32 t=CLOCK;
    WORD(188)=(u16)(t/3600);
    EV[190]=(t/60)%60;
    EV[191]=t%60;
    const u32 count=WORD(102);
    const u32 total=WORD(196);
    u32 percentage=total?(count*10000+total/2)/total:0;
    WORD(192)=percentage/100;
    EV[194]=percentage/10%10;
    EV[195]=percentage%10;
}

__attribute__((section(".entry"))) int entry(void) {
    unsigned op=COMMAND;
    COMMAND=0;
    if(op==0)stats();
    if(op==14)changed();
    if(op>=8&&op<=10)stable(op);
    if(op==11){
        /* On entry only. Keep one reserve model for the gondola instead
           of letting the field loader discard all off-party actors. */
        volatile u8 *models=*(volatile u8*volatile*)0x8008357c;
        volatile const u8 *order=(volatile const u8*)0x800dc744;
        u32 eligible=living()&~(1u<<(MEMBER(0)&31));
        EV[93]=0;
        for(int i=0;i<9;i++){
            unsigned id=order[2*i];
            unsigned model=order[2*i+1];
            if(id<9&&model<9&&(eligible&(1u<<id))){
                models[8*model+5]=1;
                EV[93]=id+1;
                break;
            }
        }
    }
    if(op==1){
        steps();
        if(EV[234]&1)((void (*)(void))0x800ded80u)();
    }
    if(op==12){
        /* Keep the active line-up while Cloud fights alone. SPTYE uses
           FE for an empty slot. FF can pull someone from the old party. */
        for(unsigned i=0;i<3;i++)
            EV[248+i]=MEMBER(i)==255?254:MEMBER(i);
        EV[251]=HEROES[0].hp==0;
    }
    if(op==13){
        unsigned count=0;
        for(unsigned i=0;i<3;i++){
            unsigned id=EV[248+i];
            MEMBER(i)=id<9?id:255;
            count+=id<9;
            EV[248+i]=0;
        }
        EV[180]=count;
        EV[251]=0;
    }
    if(op==3){
        restore_members();
        recruit(RECIPIENT);
        place_members();
    }
    if(op==5||op==7){
        restore_members();
        /* SPTYE preserves the order of returning members. The custom PHS
         * promises the order chosen by the player, including the leader. */
        if(op==7)for(unsigned i=0;i<3;i++)MEMBER(i)=EV[9+i];
        place_members();
    }
    if(op==6&&!SECRET){
        volatile const u8 *initial=(volatile const u8*)0x800dc6a0;
        for(unsigned i=0;i<132;i++)*extra(i)=initial[i];
        EV[169]=1;
    }
    if(op==4){
        if(CFG.fast)BYTES[0x10d8]=BYTES[0x10d9]=0;
        if(CFG.text)BYTES[0x10ec]=0;
        if(CFG.cursor)BYTES[0x10da]|=16;
    }
    if(op==2||op==4){
        restore_members();
        roster();
        if(CFG.progressive)synchronise_orbs();
        if(CFG.sort)sort_items();
        place_members();
    }
    return ((Opcode)0x800c0be8u)();
}

/* Rebuild the field cast after changing leader. The new actor did not
   necessarily have a model in the previous scene. Preserve the floor,
   including vertically stacked triangles with identical XY coordinates. */
int map_jump(void){
    int result=((Opcode)0x800c40a4u)();
    volatile u16 *next=*(volatile u16*volatile*)0x8009c6e0;
    if(next[17]==0x7fff){
        next[2]=WORD(198);
        next[3]=WORD(200);
        next[17]=WORD(204);
    }
    return result;
}
