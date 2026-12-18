/* Draw on the retail 216 x 168 Select map. The compass, small map and
   player cursor retain their original packets and ordering. */
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;
#define INDEX ((const u16*)0x800bf1e0)
#define SAVE ((const volatile u8*)0x8009c6e4)
#define NEXT (*(volatile u32*)0x800d05e0)
#define BASE (*(volatile u32*)0x800d05dc)
#define ALLOC ((u32*(*)(int))0x800a0be4)

static int flag(int bit) {
    return SAVE[bit>>3]>>(bit&7)&1;
}

enum {LOCK=1, OPEN=2, TRICK=4, FIGHT=8, SHOP=16, UNKNOWN=32};
static u32 color(unsigned states){
    if(!states)return 0x777777;
    if(states==LOCK)return 0x3533e6;
    if(states&LOCK)return 0x1ad9ff;
    if(states&UNKNOWN)return 0xe5df45;
    if(states&OPEN)return 0x41d431;
    if(states&TRICK)return 0xf043c0;
    if(states&FIGHT)return 0x238fff;
    return 0xf5aa30;
}

/* Combine every visible check at the same physical world entrance. No
   reward IDs are encoded. A hidden race route discloses only its gate. */
static __attribute__((noinline)) unsigned collect(const u16 **cursor) {
    const u16 *p=*cursor;
    unsigned states=0;
    int areas=*p++;
    while(areas--){
        int info=*p++,entry=info>>10,access=0;
        for(int n=(info>>6)&7;n;n--)access|=!flag(*p++);
        if(access)access=(info&512)?TRICK:LOCK;
        int hidden=entry&&!flag((0xca4+150)*8+entry-1);
        if(hidden)states|=access?access:UNKNOWN;
        for(int i=info&63;i;i--){
            int c=*p++,missing=0;
            for(int n=c>>12;n;n--)missing|=!flag(*p++);
            if(!hidden&&!flag((0xda4+192)*8+(c&511)))
                states|=missing?LOCK:access?access:1<<((c>>9)&7);
        }
    }
    *cursor=p;
    return states;
}

__attribute__((section(".entry"))) void entry(u32 *map,u32 *ot){
    const u16 *p=INDEX;
    int count=*p++;
    /* The map animates open. Retain the original insertion at all sizes.
       Do not touch the next frame's geometry if the primitive pool is full. */
    if((map[4]&65535)-(map[2]&65535)==216 && NEXT+40*count<BASE+0x20800){
        u32 *packet=ALLOC(count);
        for(int i=0;i<count;i++){
            unsigned pos=*p++;
            u32 xy=map[2]+(pos&255)+((pos>>8)<<16);
            u32 rgb=color(collect(&p));
            packet[0]=0x06000000|(*ot&0xffffff);
            packet[1]=0x60000000;
            packet[2]=xy-0x20002;
            packet[3]=0x50005;
            packet[4]=0x60000000|rgb;
            packet[5]=xy-0x10001;
            packet[6]=0x30003;
            *ot=(*ot&0xff000000)|((u32)packet&0xffffff);
            packet+=7;
        }
    }
    map[0]=(map[0]&0xff000000)|(*ot&0xffffff);
    *ot=(*ot&0xff000000)|((u32)map&0xffffff);
}
