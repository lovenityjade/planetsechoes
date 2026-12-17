/* Called after the original has established an enemy hitter, a player target
 * and at least one equipped Enemy Skill orb. Keep the animation, command,
 * target and AI unchanged. Only the technique passed to Learn is remapped. */
#include "actors.h"
#define CARRIERS ((volatile const u8*)0x800f24e0)
#define TECHNIQUES (CARRIERS+384)
__attribute__((section(".entry"))) void entry(void){
    volatile int *op=*(volatile int* volatile*)0x80063014;
    unsigned source=op[0];
    if(source<4||source>=10)return;
    int old=op[0x2c/4];
    unsigned type=ACTORS[source].index;
    int teaching=type<384?CARRIERS[type]:0;
    if(!teaching){
        if(op[0x28/4]!=13||old<72||old>=96)return;
        teaching=old;
    }
    op[0x2c/4]=TECHNIQUES[teaching-72];
    ((void(*)(void))0x800ab788)();
    op[0x2c/4]=old;
}


/* Invocation point: the calculated effect is already queued. Replace only
 * the presentation record before the battle renderer takes ownership.
 * No writes to the cost, number of uses, targets, hit or status records. */
__asm__(".set push\n.set noreorder\n.globl present\npresent:\n"
        "move $4,$17\nj presentation\nsb $zero,4($17)\n.set pop\n");
#define LENGTH (TECHNIQUES+24)
void presentation(volatile u8 *e){
    if(e[0]>=3)return;
    unsigned cmd=e[3],attack=e[6],name=attack,visual=27,mode;
    if(cmd==3&&attack<16){
        mode=LENGTH[0];
        name+=56;
        static const u8 fx[16]={45,33,27,30,36,45,33,45,30,45,27,45,39,36,45,45};
        visual=fx[attack];
    }else if(cmd==20&&attack<56){
        mode=LENGTH[1];
        if(attack>=42&&attack<=48)return; /* Dice, Slots, transformations */
        /* Foreign BCX models lack the original animation's opcodes. */
        if(!mode&&LENGTH[2])mode=1;
        name+=128;
        if(attack==14||attack==19||attack==20||attack==50)visual=0;
        else if(attack>=15&&attack<=18)visual=16;
        else visual=45;
    }else return;
    if(!mode)return;
    e[8]=e[9]=255;
    e[7]=0;
    if(mode==2){
        e[2]=255;e[3]=1;e[5]=0x14;e[6]=0;
    }else{
        e[2]=visual;e[3]=2;e[5]=0x1d;e[6]=name;
    }
}
