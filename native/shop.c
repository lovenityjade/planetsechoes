/* The original menu reads the current vendor, scroll row and cursor row.
   One slot = one persistent bit in the event bank, shared with field saves. */
typedef unsigned short u16;
typedef unsigned int u32;
typedef unsigned char u8;
typedef int (*Query)(void);
typedef void (*Receive)(u32);
#define SHOP (*(volatile int*)0x801d70e4)
#define ROW (*(volatile short*)0x801d95fc + *(volatile signed char*)0x801d9605)
#define STOCK ((volatile u16*)0x8009d508)
#define SLOT (1u<<ROW)

static int available(void) {
    if ((unsigned)SHOP>=32 || (unsigned)ROW>=10) return 0;
    return !(STOCK[SHOP]&SLOT);
}

__attribute__((section(".entry"))) int entry(void) {
    return available() && ((Query)0x801d1c4c)()>0;
}

int can_buy_materia(void) {
    return available() && ((Query)0x801d1c84)()!=0;
}

void receive_item(u32 item) {
    STOCK[SHOP]|=SLOT;
    ((Receive)0x80025380)(item);
}

void receive_materia(u32 materia) {
    STOCK[SHOP]|=SLOT;
    ((Receive)0x8002542c)(materia);
}

void price(int x,int y,int cost,int width,int color) {
    int offset=*(volatile signed char*)0x801d9609 * 4 + *(volatile short*)0x801d706e + 8;
    int slot=*(volatile short*)0x801d95fc + ((y-offset)>>4);
    if ((unsigned)SHOP<32 && (unsigned)slot<10 && (STOCK[SHOP]&(1u<<slot))) {
        static const u8 text[]={'S'-32,'o'-32,'l'-32,'d'-32,0,'o'-32,'u'-32,'t'-32,255};
        ((void(*)(int,int,const u8*,int))0x80026f44)(x+16,y,text,4);
    } else {
        ((void(*)(int,int,int,int,int))0x80028e00)(x,y,cost,width,color);
    }
}
