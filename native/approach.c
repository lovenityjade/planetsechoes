/* Standard overworld only. Entry is called after WM0.TXZ has populated the
   event buffer. All field links go through the original world fade/loader. */
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;
typedef short s16;
typedef struct {u16 x,z,offset,direction;u32 landing[2];} Port;
typedef struct {
    const u8 *text;
    s16 x,y,w,h,cw,ch,scroll,len,bytes,row;
    u32 flags,more,value,cursor,number;
    u16 state,fixed;
} Window;
_Static_assert(sizeof(Window)==48,"US world message layout");

#define RETURN (*(volatile u8*)0x8009d3e7)
#define CONFIG ((const u8*)0x800d7000)
#define BUTTONS (*(volatile u32*)0x800c84c8)
#define HELD (*(volatile u32*)0x800d75a0)
#define PLAYER (*(volatile const int*volatile*)0x8010ad40)
#define FIELD_STATE (*(volatile int*)0x800e566c)
#define CONTROL (*(volatile int*)0x800e55fc)
#define DIALOG (*(volatile u16*)0x800832a0)
#define MODE (*(volatile int*)0x801164f8)
#define OT (*(volatile u32*)0x800bd130)
#define FRAME (*(volatile u32*)0x800d05e8)

static __attribute__((noinline)) void caption(const u8 *name){
    int len=0;
    while(name[len]!=255)len++;
    int width=len*8+22;
    Window win={name,9,9,width,26,width,26,0,len,len,0,0,0,0,0,0,6,1};
    ((void (*)(Window*,int,u32,int))0x8001f1bc)(&win,1,OT,!FRAME);
}

__attribute__((section(".entry"))) void entry(void){
    ((void (*)(void))0x800b85d4)();
    int key=BUTTONS;
    int pressed=key&~HELD;
    HELD=key;
    volatile const int *pc=PLAYER;
    if(!pc||FIELD_STATE!=1||!CONTROL||DIALOG)return;
    const Port *ports=(const Port*)(CONFIG+4);
    const Port *near=(const Port*)0;
    if(RETURN&16){
        /* The final entry is the bridge, outside normal approach lookup. */
        RETURN&=~16;
        near=ports+CONFIG[0];
        goto transfer;
    }
    if(((volatile const u8*)pc)[80]!=3)return;
    int range=4900*4900;
    int x=pc[3]>>3,z=pc[5]>>3;
    range>>=6;
    for(int i=0;i<CONFIG[0];i++){
        const Port *p=&ports[i];
        int dx=x-p->x,dz=z-p->z;
        int d=dx*dx+dz*dz;
        if(d<range){near=p;range=d;}
    }
    if(!near||MODE==1)return;
    if(pressed&128){
transfer:;
        /* Entry 127 is the unused alternative to the glacier exit.
           The overlay is freshly loaded whenever the world is restored. */
        volatile u32 *dst=(volatile u32*)(0x800bf5f0+12*127);
        dst[0]=near->landing[0];
        dst[1]=near->landing[1];
        dst[2]=near->direction;
        ((void (*)(int))0x800a3ec8)(0x4001);
        return;
    }
    caption(CONFIG+near->offset);
}
