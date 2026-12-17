/* Six native save records and the Gold Saucer race parameter block.
 * The short expedition replaces catching and the long family tutorial. */
#pragma once
typedef struct {
    u16 sprint, maximum, speed, cruise;
    u8 acceleration, trust, smart, nature, count, victories, sex, color;
} Bird;
_Static_assert(sizeof(Bird)==16,"US chocobo record");
#define BIRD(i) (*(volatile Bird*)(BYTES+((i)<4?0xdc4:0x1084-64)+(i)*16))
#define STAMINA(i) (*(volatile u16*)(BYTES+0xee8+(i)*2))
#define START_BATTLES WORD(84)
#define BATTLES (*(volatile u16*)(BYTES+0xbbc))
#define WAIT_LEFT EV[86]
#define RIDER EV[87]
#define FILLED EV[89]
static const char *const family[]={"Kweh","Coco","Mint","Tide","Dusk","Sunny"};

static void birth(unsigned i){
    volatile Bird *b=&BIRD(i);
    /* Green and blue young from the two yellows. Black from green and
       blue. Gold from black and the Wonderful parent. */
    u32 seed=*(volatile u32*)&EV[208];
    u8 color=i<2?0:i-1;
    u32 speed=3500+color*480+((seed>>(i*4))&255);
    if(i>=2){
        int sire=i<4?0:i==4?2:4;
        int dam=i<4?1:i==4?3:1;
        speed=(BIRD(sire).speed+BIRD(dam).speed+speed)/3+320+color*90;
    }
    b->sprint=speed+1000;b->maximum=speed+1200;
    b->speed=speed;b->cruise=speed+200;
    b->acceleration=70+5*color;
    b->trust=b->smart=100;b->nature=b->count=b->victories=0;
    b->sex=i&1;b->color=color;
    STAMINA(i)=6000+color*850;
    const char *name=family[i];
    for(unsigned j=0;j<6;j++)
        BYTES[0xec4+6*i+j]=*name?*name++-32:255;
    EV[91]|=1<<i;
    FILLED=i+1;RIDER=i+1;
}

__attribute__((noinline)) static void stable(int op){
    if(EV[88]!=6||FILLED<2||FILLED>6){
        EV[88]=6;EV[91]=0;
        birth(0);birth(1);
        WAIT_LEFT=0;EV[92]=0;
    }
    unsigned n=FILLED;
    unsigned gap=3+EV[212]%5;
    unsigned elapsed=(u16)(BATTLES-START_BATTLES);
    if(EV[92]&&(CFG.instant_breed||elapsed>=gap))EV[92]=0;
    WAIT_LEFT=EV[92]?gap-elapsed:0;
    if(op==9&&!WAIT_LEFT&&n<6){
        birth(n);
        START_BATTLES=BATTLES;
        if(!CFG.instant_breed){
            EV[92]=(1u<<n)|(n<4?3:n==4?12:18);
            WAIT_LEFT=gap;
        }
    }
    if(op==10){
        unsigned i=RIDER&&RIDER<=n?RIDER-1:0;
        volatile Bird *b=&BIRD(i);
        volatile u8 *race=&EV[256];
        for(unsigned j=0;j<32;j++)race[j]=j<6?BYTES[0xec4+6*i+j]:0;
        race[6]=MEMBER(0)==2?1:MEMBER(0)==8?2:0;
        race[7]=1;race[8]=race[9]=1;
        WORD(266)=b->sprint;WORD(268)=b->speed;
        race[14]=b->acceleration;race[15]=b->trust;race[16]=b->smart;
        race[17]=b->color;race[18]=b->nature;race[19]=7;race[20]=1;
        race[25]=255;WORD(282)=STAMINA(i);
    }
}
