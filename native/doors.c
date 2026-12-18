/* Walking exits. Each inactive gateway record describes one retail arrow.
 * The script handles the actual transition, including return to the world.
 * No persistent item, travel or check flags are changed by the renderer. */
#include "roster.h"
typedef short s16;
typedef struct {u8 text[18];u16 disabled,radius,tag;} Door;
typedef struct {int x,y,z,type;} Arrow;
typedef struct {
    const u8 *text;
    s16 x,y,w,h,cw,ch,scroll,len,bytes,row;
    u32 flags,more,value,cursor,number;
    u16 state,fixed;
} Window;
_Static_assert(sizeof(Door)==24 && sizeof(Window)==48,"US field layout");
#define CHOICE (*(volatile u8*)0x80075f10) /* volatile field bank 5, byte 236 */
#define REQUEST (*(volatile u8*)0x80075f11) /* volatile field bank 5, byte 237 */
#define PRESSED (*(volatile u32*)0x8009ac74)
#define NEAR (*(volatile u8*)0x80075f12) /* volatile field bank 5, byte 238 */
#define LOCK (*(volatile u8*)0x8009ac26)
#define BUFFER (*(volatile u8*)0x8009abf4)
#define DIALOG (*(volatile u16*)0x800832a0)
#define POS(i) (*(volatile s16*)(EV+(i)))

__attribute__((section(".entry")))
void entry(u8 *render,void *camera,const Door *doors){
    ((void(*)(u8*,void*,const Door*))0x800abfe8)(render,camera,doors);
    NEAR=0;
    if(LOCK || DIALOG || doors->tag!=0x4550)return;
    const Arrow *arrows=(const Arrow*)((const u8*)doors+492);
    int x=POS(198),y=POS(200),z=POS(202);
    unsigned best=0x7fffffff,range=0;
    int pick=-1;
    for(int i=0;i<12;i++){
        const Door *door=doors+i;
        if(door->tag!=0x4550)break;
        int dx=x-arrows[i].x,dy=y-arrows[i].y,dz=z-arrows[i].z;
        if((unsigned)(dx+1024)>2048 || (unsigned)(dy+1024)>2048 || (unsigned)(dz+256)>512)continue;
        unsigned d=dx*dx+dy*dy+dz*dz;
        if(d<=(unsigned)door->radius*door->radius){
            range|=1u<<i;
            if(d<best){best=d;pick=i;}
        }
    }
    /* Narrow platforms can contain two exits closer than a walking
       step. R1 cycles only the actions already within reach. */
    if(pick<0){CHOICE=0;return;}
    int previous=CHOICE;
    if((unsigned)(previous-1)<12 && (range & (1u<<(previous-1))))pick=previous-1;
    else CHOICE=0;
    if(PRESSED&8){
        do{if(++pick>=12)pick=0;}while(!(range&(1u<<pick)));
        CHOICE=pick+1;
    }
    NEAR=pick+1;
    /* Keep even a one-frame press until the next VM cycle. A held key
       must never take the next exit after a room load. */
    if(PRESSED&128)REQUEST=pick+1;
    const u8 *name=doors[pick].text;
    int n=0;
    while(n<18&&name[n]!=255)n++;
    int width=n*8+20;
    Window w={name,9,9,width,26,width,26,0,n,n,0,0,0,0,0,0,6,1};
    ((void(*)(Window*,int,u8*,int))0x8001f1bc)(&w,1,render+0x1748c,!BUFFER);
}
