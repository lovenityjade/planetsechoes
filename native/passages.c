/* Group the PS1's twelve gateway prompts by walkable floor. Keep all points
 * in the local DAT, immediately after FieldTriggers. The game continues to
 * draw the arrows, field font and window and to run the movement opcodes. */
#include "roster.h"

typedef struct {
    u32 signature;
    u16 triangles, current;
    u16 forTriangle[];
} Floors;
typedef struct {
    u32 caption[6], arrow[4];
    u16 triangle, target, landing, reverse;
} Passage;
typedef struct {
    u8 first, count;
    u16 reserved;
    Passage paths[];
} Floor;
_Static_assert(sizeof(Passage)==48,"passage layout");
#define NEAR (*(volatile u8*)0x80075f12)
#define REQUEST (*(volatile u8*)0x80075f11)
#define PRESSED (*(volatile u32*)0x8009ac74)
#define TRIANGLE (*(volatile u16*)&EV[204])
#define SHOW ((void(*)(void*,void*,u32*))0x800dbca0)

__attribute__((section(".entry")))
void entry(void *render,void *camera,u32 *doors){
    Floors *extra=(Floors*)(doors+171);
    unsigned first=0;
    unsigned tri=TRIANGLE;
    if(extra->signature==0x54584550 && tri<extra->triangles){
        unsigned at=extra->forTriangle[tri];
        const Floor *floor=(const Floor*)((const u8*)extra+at);
        first=floor->first;
        if(at!=extra->current){
            extra->current=at;
            u32 *caption=doors,*arrow=doors+123;
            for(unsigned i=0;i<12;i++,caption+=6,arrow+=4){
                if(i<floor->count){
                    const Passage *p=&floor->paths[i];
                    for(unsigned j=0;j<6;j++)caption[j]=p->caption[j];
                    for(unsigned j=0;j<4;j++)arrow[j]=p->arrow[j];
                }else{
                    /* The underlying gateways stay disabled on every page. */
                    caption[5]=0;
                    arrow[3]=0;
                }
            }
        }
    }
    SHOW(render,camera,doors);
    if(NEAR && first){
        NEAR+=first;
        if(PRESSED&128)REQUEST=NEAR;
    }
}
