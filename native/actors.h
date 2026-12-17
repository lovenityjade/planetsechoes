#pragma once
#include "roster.h"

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
    u8 limits,items,healing,magic,atk,flee,stay,price;
    u8 break_damage,break_hp,show_hp,show_cap,legends,zack,team,guests;
    u8 reroll,steal,rare,free_sense;
    u32 finale,bytes;
    /* Volatile state is initialised by loading BATTLE.X, once per combat. */
    u32 ticks,roll;
    u16 party_mask;
    u8 active,prayer,ko,reduced,applied,aid;
    u16 timer;
    u8 overflow,seen;
    u32 damage;
} Options;
_Static_assert(sizeof(Options)==64,"battle configuration pad");
#define ACTORS ((volatile Actor*)0x800f83e0)
#define DISPLAY_HP(i) (*(volatile u16*)(0x800f5bf4+68*(i)))
static inline void update_enemy(int i,u32 hp) {
    ACTORS[i].hp=hp;
    DISPLAY_HP(i)=hp>65535?65535:hp;
}
#define CFG (*(volatile Options*)0x800d24f0)
#define FORM (*(volatile u16*)0x800f83cc)
#define GUEST(fn) ((void (*)(void))fn)
#define LIMIT(i) (*(volatile u16*)(0x800f5e76+52*(i)))
/* Two halfwords: pending gauge, then gauge copied to the HUD each tick. */
#define GAUGES(i) (*(volatile u32*)(0x800f5e68+52*(i)))
#define HUD_GAUGE(i) (*(volatile u16*)(0x8009d866+0x440*(i)))
#define COMMANDS(i) ((volatile u8*)(0x8009d898+0x440*(i)))
#define SWAP (*(volatile u32*)0x800f8368)
#define ARENA (*(volatile u16*)0x8016376a)
#define SCENE ((void (*)(void))0x80121200)
#define KO 1u
static inline unsigned roll(void){
    CFG.roll=CFG.roll*1664525u+1013904223u;
    return CFG.roll>>16;
}
