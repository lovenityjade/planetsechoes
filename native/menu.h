/* Interface to the retail US menu library in guest RAM. */
#pragma once
typedef unsigned char u8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned int u32;
#define VOID(addr,...) ((void (*)(__VA_ARGS__))addr)
#define INT(addr,...) ((int (*)(__VA_ARGS__))addr)
#define READ_PAD VOID(0x8001cb48,void)
#define PRESSED (*(volatile u16*)0x80062d7c)
#define REPEAT (*(volatile u16*)0x80062d7e)
#define BUTTONS (*(volatile u16*)0x80062d78)
#define SAVE ((volatile u8*)0x8009c6e4)
#define VAL(off) (*(volatile u16*)(SAVE+(off)))
#define VIEW ((u8*)0x801e8400)
#define DISPLAY (VIEW+0xb8)
#define OT ((volatile u32*)(VIEW+0x100))
#define ALLOC (*(volatile u32 **)0x80062f24)
#define PAGE (*(volatile u32*)0x80062fc4)
#define GPU_WAIT VOID(0x80043dd8,int)
#define VSYNC VOID(0x8003cedc,int)
#define BLIT VOID(0x80044000,void*,const void*)
#define STORE_IMAGE VOID(0x80044064,void*,void*)
#define L2 1
#define R2 2
#define L1 4
#define R1 8
#define TRIANGLE 16
#define CIRCLE 32
#define CROSS 64
#define SQUARE 128
#define SELECT 256
#define START 2048
#define UP 4096
#define RIGHT 8192
#define DOWN 16384
#define LEFT 32768
enum {GREY,BLUE,RED,PURPLE,GREEN,CYAN,YELLOW,WHITE};

static inline void setup(void) {
    VOID(0x80021044,void*,void*)(VIEW,DISPLAY);
}

static inline void page(int page) {
    VOID(0x800444ac,void*)(DISPLAY+page*0x14);
    VOID(0x800443b0,void*)(VIEW+page*0x5c);
}
static inline void begin(int n) {
    VOID(0x800269c0,u32)(0x80077f64+n*0x3400);
    VOID(0x8004418c,volatile u32*,int)(OT+n,1);
    VOID(0x80026a00,volatile u32*)(OT+n);
}
static inline void present(int n) {
    GPU_WAIT(0);
    VSYNC(0);
    page(n);
    VOID(0x8004433c,volatile u32*)(OT+n);
}

static inline void finish(void) {
    GPU_WAIT(0);
    VSYNC(0);
    page(0);
    VSYNC(0);
    page(1);
}
static void window(int x,int y,int w,int h) {
    s16 box[]={(s16)x,(s16)y,(s16)w,(s16)h};
    VOID(0x8001e040,void*)(box);
}

static void draw(int x,int y,const u8 *str,int color) {
    VOID(0x80026f44,int,int,const u8*,int)(x,y,str,color);
}
static void text(int x,int y,const char* str,int color) {
    u8 buffer[80];int i;
    for(i=0;i<79 && str[i];i++)buffer[i]=str[i]-32;
    buffer[i]=255;
    draw(x,y,buffer,color);
}
static int decimal(u8 *dst,int n) {
    int k=0;
    if(n>=10)k=decimal(dst,n/10);
    dst[k]=(n%10)+16;
    return k+1;
}
static void digits(int x,int y,int value,int total,int color) {
    u8 buf[24];int n=decimal(buf,value);
    if(total>=0){
        buf[n++]='/'-32;
        n+=decimal(buf+n,total);
    }
    buf[n]=255;
    draw(x,y,buf,color);
}
static inline u32 pair(int a,int b){return (u16)a|((u32)(u16)b<<16);}
static inline void submit(volatile u32 *packet,int words) {
    ALLOC=packet+words+1;
    packet[0]=(u32)words<<24;
    VOID(0x80046794,u32,volatile u32*)(PAGE,packet);
}
static void rect(int x,int y,int width,int height,u32 color){
    volatile u32 *buf=ALLOC;
    buf[1]=0x60000000|color;
    buf[2]=pair(x,y);
    buf[3]=pair(width,height);
    submit(buf,3);
}
static void map_texture(int x,int y,int width,int height,int u,int v,int w,int h) {
    volatile u32 *buf=ALLOC;
    buf[1]=0x2d808080;
    buf[2]=pair(x,y);
    buf[3]=pair(u|(v<<8),255*64+48);
    buf[4]=pair(x+width,y);
    buf[5]=pair((u+w)|(v<<8),0x8c);
    buf[6]=pair(x,y+height);
    buf[7]=u|((v+h)<<8);
    buf[8]=pair(x+width,y+height);
    buf[9]=(u+w)|((v+h)<<8);
    submit(buf,9);
    /* Remove the preceding menu sprite's texture window. OT is LIFO. */
    buf=ALLOC;
    buf[1]=0xe2000000;
    submit(buf,1);
}
/* Field and world textures remain resident while Triangle is open.
 * The 160x112 indexed atlas and its palette temporarily borrow two
 * separate VRAM rectangles. Preserve both before the first upload.
 * 1de000..1e27ff holds their exact 16-bit contents for the whole visit,
 * 1e2800..1e6fff stages disc reads. Session starts at 1e7000. */
#define SAVED_VRAM ((u8*)0x801de000)
#define MAP_BYTES (9*2048)
_Static_assert(160*112+256*2==MAP_BYTES,"atlas size");
static void transfer_texture(u8 *buffer,int save) {
    s16 pixels[]={768,0,80,112},clut[]={768,255,256,1};
    GPU_WAIT(0);
    if(save){
        STORE_IMAGE(pixels,buffer);
        GPU_WAIT(0);
        STORE_IMAGE(clut,buffer+160*112);
    }else{
        BLIT(pixels,buffer);
        BLIT(clut,buffer+160*112);
    }
    GPU_WAIT(0);
}
static void read_texture(u32 lba) {
    u8 *scratch=SAVED_VRAM+MAP_BYTES;
    VOID(0x80033e34,u32,u32,void*,int)(lba,MAP_BYTES,scratch,0);
    while(INT(0x80034b44,void)()!=0){}
    transfer_texture(scratch,0);
}
