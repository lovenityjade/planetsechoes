/* US memory card, one block per file. The retail menu creates the save map,
 * CRC, CLUT and icon. Store only into a matching PE file or a new block.
 * No erase, format, truncate or slot-number assumptions about other games. */
#include "roster.h"
#define CARD ((volatile u8*)0x801e6f38)
#define SAVE ((volatile u8*)0x8009c6e4)
#define FLAGS ((volatile const u8*)0x801e6800)
#define IRON FLAGS[0]
#define AUTO FLAGS[1]
#define NEVER FLAGS[2]
#define REQUEST EV[227]
#define OPEN ((int (*)(const char*,int))0x80042b20)
#define READ ((int (*)(int,volatile u8*,int))0x80042b30)
#define WRITE ((int (*)(int,volatile u8*,int))0x80042b40)
#define CLOSE ((int (*)(int))0x80042b50)
#define EXIT (*(volatile int*)0x801e36b0)
#define FILENO 14
#define TAG 40
#define WIDTH 24
#define USED (TAG+WIDTH)
#define MODE 0xa5
#define PURPOSE (USED+1)
#define CHECKPOINT 0xa7
#define AUTOMATIC (*(volatile u8*)0x801e6803)

/* The memory card title is zero-terminated before TAG. The rest of its
 * 64-byte field is ignored by the console. Leave the reserved bytes zero. */
static int matches(volatile u8 *header){
    if(header[0]!='S'||header[1]!='C'||header[3]!=1)return 0;
    for(int i=0;i<WIDTH;i++)if(header[TAG+i]!=FLAGS[4+i])return 0;
    return 1;
}

/* Only create if no file can be opened. BIOS O_CREAT without O_TRUNC
 * fails for an already existing file on a PlayStation memory card. */
__attribute__((section(".entry"))) int entry(const char *path){
    volatile u32 head[32];
    int automatic=AUTOMATIC && AUTO;
    int fd=OPEN(path,1);
    if(NEVER||CARD[0]!='S'||CARD[1]!='C'||CARD[3]!=1){
        if(fd>=0)CLOSE(fd);
        return 1;
    }
    if(fd<0){
        fd=OPEN(path,0x10200);
        if(fd<0)return 1;
        CLOSE(fd);
    }else{
        int n=READ(fd,(volatile u8*)head,128);
        CLOSE(fd);
        if(n!=128||!matches((volatile u8*)head))return 2;
        /* Earlier builds allowed a manual save here. Never adopt one. */
        if(automatic&&((volatile u8*)head)[PURPOSE]!=CHECKPOINT)return 2;
    }
    for(int i=0;i<WIDTH;i++)CARD[TAG+i]=FLAGS[4+i];
    CARD[USED]=0;
    CARD[PURPOSE]=automatic?CHECKPOINT:0;
    /* Do not leak uninitialized overlay work RAM into the card. */
    for(int i=0x12f4;i<0x2000;i++)CARD[i]=0;
    fd=OPEN(path,2);
    if(fd<0)return 2;
    int written=WRITE(fd,CARD,8192);
    CLOSE(fd);
    return written==8192?0:3;
}

int manual(int slot){
    if(NEVER||IRON||(AUTO&&slot==FILENO))return 1;
    return ((int (*)(int))0x801d2a34)(slot);
}

int list(int port){
    int mask=((u16 (*)(int))0x801d1c2c)(port);
    if(NEVER)return 0;
    if(IRON)mask&=port?0:1<<FILENO;
    if((AUTO||IRON)&&!port&&(mask&(1<<FILENO))){
        *(volatile u16*)0x801e3d94=12; /* visible start */
        *(volatile u8*)0x801e3d9d=2;   /* row */
    }
    return mask;
}

int preview(int slot){
    int result=((int (*)(int))0x801d1d40)(slot);
    if(!result&&(!matches(CARD)||CARD[USED]))
        *(volatile u16*)0x80062f3c&=~(1u<<(slot&15));
    return result;
}

/* Read exactly one block. Validate before updating any live game or
 * controller data. A resume in Ironman commits its spent bit first. */
int resume(int slot){
    if(NEVER||(IRON&&slot!=FILENO))return 1;
    char path[28];
    ((void (*)(char*,const char*,const char*))0x80042dd8)
        (path,(const char*)(slot&16?0x801d018c:0x801d0194),((const char**)0x801e2c78)[slot&15]);
    int fd=OPEN(path,1);
    if(fd<0)return 1;
    int n=READ(fd,CARD,8192);
    CLOSE(fd);
    volatile u8 *buf=CARD+512;
    if(n!=8192||!matches(CARD)||CARD[USED]||
       *(volatile u32*)buf!=((u16 (*)(int,volatile u8*))0x801d1950)(0x10f0,buf+4))return 2;
    if(IRON){
        fd=OPEN(path,2);
        if(fd<0)return 1;
        CARD[USED]=1;
        n=WRITE(fd,CARD,128);
        CLOSE(fd);
        if(n!=128)return 2;
    }
    for(int i=0;i<0x10f4;i+=4)*(volatile u32*)(SAVE+i)=*(volatile u32*)(buf+i);
    for(int i=0;i<12;i++)((volatile u8*)0x80049208)[i]=SAVE[0x48+i];
    return 0;
}

int frame(int tick){
    if(REQUEST!=MODE)return ((int (*)(int))0x801d06b0)(tick);
    ((void (*)(int))0x80026b5c)(128);
    ((int (*)(int))0x801d0448)(-24);
    ((void (*)(int,int,volatile const u8*,int))0x80026f44)(24,95,FLAGS+32,5);
    ((void (*)(int,int,volatile const u8*,int))0x80026f44)(24,113,FLAGS+80,7);
    if(tick<16)return 0;
    ((void (*)(int))0x801d3478)(0);
    volatile u8 *status=(volatile u8*)0x801e8f38;
    REQUEST=0;
    AUTOMATIC=AUTO;
    int result=1;
    if(status[0]&&!status[1]&&!status[2]&&!NEVER&&((AUTO&&(EV[234]&2))||IRON))
        result=((int (*)(int))0x801d2a34)(FILENO);
    AUTOMATIC=0;
    REQUEST=result?2:1;
    ((void (*)(int))0x801d0408)(result?3:0xd0);
    EXIT=-1;
    return 0;
}
