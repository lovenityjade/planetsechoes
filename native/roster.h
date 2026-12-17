/* Save-map ABI for the US field, battle and results overlays. */
#pragma once
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef struct {
    u8 id,level,stats[6],bonus[6],tier,gauge,label[12];
    u8 weapon,armor,accessory,flags,row,progress;
    u16 limits,kills,uses[3];
    u16 hp,basehp,mp,basemp;
    u32 flags2;
    u16 maxhp,maxmp;
    u32 xp,slots[16],next;
} Record;
_Static_assert(sizeof(Record)==132,"US save record");
#define HEROES ((volatile Record*)0x8009c738)
#define EV ((volatile u8*)0x8009d388)
#define MEMBER(i) (*(volatile u8*)(0x8009cbdc+(i)))
#define FALLEN (*(volatile u16*)&EV[232])
#define LOST_AERITH (EV[173]&32)
#define INVENTORY ((volatile u16*)0x8009cbe0u)
#define MATERIA ((volatile u32*)0x8009ce60u)
#define COINS (*(volatile u32*)0x8009d260u)
#define ROSTER ((EV[167]|((u32)(EV[168]&1)<<8)))
static inline unsigned living(void) {
    return ROSTER & ~FALLEN & ~(LOST_AERITH?8u:0u);
}
static inline int in_party(int id) {
    return MEMBER(0)==id||MEMBER(1)==id||MEMBER(2)==id;
}
