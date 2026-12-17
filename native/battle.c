/* The retail battle loader clears its BSS just before entry. The first
 * 16 KiB temporarily carry an initializer. Move it to the unused far end
 * of the spell buffer until initialisation finishes, restoring every word.
 * No callbacks or pointers to this initializer survive the first frame. */
#include "actors.h"
#include "support.h"

__asm__(".section .entry,\"ax\",@progbits\n"
        ".set push\n.set noreorder\n.globl entry\nentry:\n"
        "sw $16,16($29)\n"
        "lui $8,0x800f\nori $8,$8,0x38ac\n"
        "lui $9,0x801f\nori $9,$9,0x4000\n"
        "addiu $10,$8,0x4000\n"
        "1: lw $11,0($8)\n"
        "sw $0,0($8)\nsw $11,0($9)\n"
        "addiu $8,$8,4\nbne $8,$10,1b\naddiu $9,$9,4\n"
        "j 0x800a1160\nnop\n"
        ".set pop\n.text\n");

void prepare(void) {
    GUEST(0x800c61c0)();
    /* The initialization code is read through KSEG1 once to avoid stale
       instruction-cache lines in case a previous summon occupied this buffer. */
    GUEST(0xa01f4000)();
    CFG.active=1;
}

__attribute__((noinline)) static void disable_limits(int i,int id){
    GAUGES(i)=HEROES[id].gauge=0;
    *(volatile u16*)0x80163762&=~(1u<<i);
}

static void health(void){
    u32 current=0;
    for(int i=0;i<3;i++){
        volatile Actor *a=ACTORS+i;
        unsigned id=MEMBER(i);
        if(!playable(id)||a->id==255||!a->level)continue;
        unsigned slot=slot_for(id);
        if(id==10||CFG.limits||CFG.atk)disable_limits(i,slot);
        if(CFG.perma){
            if(a->status&KO)FALLEN|=1u<<id;
            if((FALLEN&(1u<<id))||(CFG.solo&&(FALLEN&1))){
                a->hp=HEROES[slot].hp=0;
                a->status|=KO;
                if(CFG.solo&&(FALLEN&1))EV[238]=1;
            }
        }
        if(CFG.onehp){
            a->maxhp=1;
            if(a->hp>1)a->hp=1;
        }
        current+=a->hp;
    }
    if(CFG.price&&CFG.damage>current){
        u32 cost=CFG.damage-current;
        COINS=COINS>cost?COINS-cost:0;
    }
    /* Exposure is per battle. Biggs is twice as likely to be driven back. */
    if(CFG.team&&HELPERS&&CFG.damage>current){
        unsigned n=roll();
        if(n<4096)CFG.ko|=4;
        else if(n<6144)CFG.ko|=2;
        else if(n<8192)CFG.ko|=1;
    }
    CFG.damage=current;
}

int frame(void){
    if(CFG.active){
        CFG.ticks++;
        health();
        reserve();
        if(CFG.prayer)SCENE();
    }
    return ((int(*)(void))0x800d8a88)();
}

int damage(int target){
    volatile int *op=*(volatile int* volatile*)0x80063014;
    int value=op[0x214/4];
    int flags=op[0x220/4];
    if(value>0 && (flags&5)==1 && op[0]>=4 && target>=4 && target<10 &&
       (CFG.reduced&(1u<<(target-4)))){
        /* Early shuffled bosses may have less total HP than a single Cure2. */
        int cap=(ACTORS[target].maxhp+7)>>3;
        if(value>cap)op[0x214/4]=cap;
    }
    if(value>0 && !(flags&5)){
        if((CFG.applied&1)&&target>=4&&target<10){
            value=9999;
            ACTORS[target].status|=8;
        }
        if((CFG.applied&2)&&target==0)value=0;
        if(CFG.show_cap&&value>=(CFG.break_damage?32766:9999))CFG.overflow=42;
        op[0x214/4]=value;
    }
    return ((int(*)(int))0x800ace14)(target);
}
