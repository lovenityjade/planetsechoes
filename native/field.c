/* Runs inside the US field VM. All addresses refer to the original guest. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
#define BYTES ((volatile u8 *)0x8009c6e4u)
#define S(idx) (BYTES[0xca4+(idx)])
#define WORD(idx) (*(volatile u16*)&S(idx))
#define CLOCK (*(volatile u32*)&BYTES[0xb80])
typedef int (*Opcode)(void);

__attribute__((section(".entry"))) int entry(void) {
    if (S(236)) {
        S(236)=0;
        if (S(234)&1) ((void (*)(void))0x800dc770u)();
        return ((Opcode)0x800c0be8u)();
    }
    const u32 t=CLOCK;
    WORD(188)=(u16)(t/3600);
    S(190)=(t/60)%60;
    S(191)=t%60;
    const u32 count=WORD(102);
    const u32 total=WORD(196);
    u32 percentage=total?(count*10000+total/2)/total:0;
    WORD(192)=percentage/100;
    S(194)=percentage/10%10;
    S(195)=percentage%10;
    return ((Opcode)0x800c0be8u)();
}

