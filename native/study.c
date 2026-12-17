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

