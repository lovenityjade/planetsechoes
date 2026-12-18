#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <dirent.h>
#include <sys/stat.h>
#include <zlib.h>
#include <mbedtls/sha256.h>
#include "media.h"

#define HOME "/dev_hdd0/PECHOES"
#define ISO "/dev_hdd0/PSXISO"
#define BLOCK (256*2352)
static unsigned char buf[BLOCK],diff[BLOCK],packed[BLOCK+2048];
static char tracks[3][512],seals[64][9];
static unsigned count;
static int cancelled;
static void progress(int phase,int percent);
#ifdef CONSOLE
#include "console.h"
#endif
static int exists(const char *name){
    struct stat st;
    return !stat(name,&st);
}
static void scan(void){
    count=0;
    memset(tracks,0,sizeof tracks);
    DIR *d=opendir(ISO);
    struct dirent *e;
    if(d){
        while((e=readdir(d))){
            char name[512];
            if(snprintf(name,sizeof name,ISO "/%s",e->d_name)>=(int)sizeof name)continue;
            struct stat st;
            if(stat(name,&st)||!S_ISREG(st.st_mode))continue;
            for(int i=0;i<3;i++)if(st.st_size==sizes[i]&&!tracks[i][0])strcpy(tracks[i],name);
        }
        closedir(d);
    }
#ifdef CONSOLE
    count=1;
    return;
#endif
    d=opendir(HOME);
    if(!d)return;
    while(count<64&&(e=readdir(d))){
        if(strlen(e->d_name)==12&&!strcmp(e->d_name+8,".pe3")&&strspn(e->d_name,"0123456789ABCDEF")==8)
            memcpy(seals[count++],e->d_name,8);
    }
    closedir(d);
}

static int check(FILE *f,unsigned size,const unsigned char *expected,unsigned crc,int phase){
    mbedtls_sha256_context ctx;
    unsigned char digest[32];
    unsigned done=0,sum=0;
    mbedtls_sha256_init(&ctx);
    int ok=!mbedtls_sha256_starts_ret(&ctx,0);
    while(ok&&done<size&&!cancelled){
        unsigned n=size-done>BLOCK?BLOCK:size-done;
        ok=fread(buf,1,n,f)==n&&!mbedtls_sha256_update_ret(&ctx,buf,n);
        if(phase<3)sum=crc32(sum,buf,n);
        done+=n;
        progress(phase,done/(size/100));
    }
    ok=ok&&!cancelled&&fgetc(f)==EOF&&!ferror(f)&&!mbedtls_sha256_finish_ret(&ctx,digest)
        &&!memcmp(expected,digest,32)&&(phase>=3||crc==sum);
    mbedtls_sha256_free(&ctx);
    return ok;
}
static unsigned be(const unsigned char *p){
    return (uint32_t)p[0]<<24|(uint32_t)p[1]<<16|(uint32_t)p[2]<<8|p[3];
}

static const char *build(const char *seal){
    char name[128],bin[128],cue[128],temp[128],sheet[128];
#ifdef CONSOLE
    strcpy(name,"/dev_hdd0/game/PECH00002/USRDIR/offline.pek");
#else
    snprintf(name,sizeof name,HOME "/%s.pe3",seal);
#endif
    snprintf(bin,sizeof bin,ISO "/Planets-Echoes-%s.bin",seal);
    snprintf(cue,sizeof cue,ISO "/Planets-Echoes-%s.cue",seal);
    snprintf(temp,sizeof temp,HOME "/%s.bin.part",seal);
    snprintf(sheet,sizeof sheet,HOME "/%s.cue.part",seal);
    if(exists(bin)||exists(cue))return "This seed already exists";
    if(exists(temp)||exists(sheet))return "Check unfinished files in PECHOES";
    FILE *p=fopen(name,"rb"),*f[3]={0},*out=NULL;
    int own=0,owncue=0;
    unsigned char h[48],r[16];
    const char *error="Invalid patch";
    if(!p||fread(h,1,sizeof h,p)!=sizeof h||memcmp(h,"PE3A",4))goto end;
#ifdef CONSOLE
    if(memcmp(h+16,base_digest,32))goto end;
#else
    if(memcmp(h+4,seal,8))goto end;
#endif
    unsigned total=be(h+12);
    if(total<2352*20||total>359850*2352||total%2352)goto end;
    for(int i=0;i<3;i++){
        error="Original BIN missing or invalid";
        f[i]=fopen(tracks[i],"rb");
        if(!f[i]||!check(f[i],sizes[i],shas[i],crcs[i],i))goto end;
    }
    error="Cannot write to PECHOES";
    out=fopen(temp,"wb");
    if(!out)goto end;
    own=1;
    unsigned done=0;
    while(done<total){
        error="Patch damaged or incomplete";
        if(cancelled||fread(r,1,16,p)!=16)goto end;
        unsigned d=be(r),off=be(r+4),n=be(r+8),z=be(r+12);
        if(d>=3||!n||n>BLOCK||n%2352||off%2352||off>sizes[d]-n||n>total-done||z>sizeof packed)goto end;
        if(fseek(f[d],off,SEEK_SET)||fread(buf,1,n,f[d])!=n)goto end;
        if(z){
            uLongf len=n;
            if(fread(packed,1,z,p)!=z||uncompress(diff,&len,packed,z)!=Z_OK||len!=n)goto end;
            for(unsigned i=0;i<n;i++)buf[i]^=diff[i];
        }
        error="Write failed - check free space";
        if(fwrite(buf,1,n,out)!=n)goto end;
        done+=n;
        progress(3,done/(total/100));
    }
    int rc=fclose(out);
    out=NULL;
    if(rc||fgetc(p)!=EOF||ferror(p))goto end;
    error="Disc verification failed";
    out=fopen(temp,"rb");
    if(!out||!check(out,total,h+16,0,4))goto end;
    fclose(out);
#ifdef CONSOLE
    error="Could not create seed";
    out=fopen(temp,"r+b");
    if(!out||!customize(out))goto end;
    rc=fclose(out);out=NULL;
    if(rc)goto end;
#endif
    error="Could not publish BIN and CUE";
    out=fopen(sheet,"wb");
    if(!out)goto end;
    owncue=1;
    int wrote=fprintf(out,"FILE \"Planets-Echoes-%s.bin\" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n",seal);
    rc=fclose(out);
    out=NULL;
    if(wrote<0||rc||exists(bin)||exists(cue)||rename(temp,bin))goto end;
    if(rename(sheet,cue)){rename(bin,temp);goto end;}
    error=NULL;
end:
    if(p)fclose(p);
    if(out)fclose(out);
    for(int i=0;i<3;i++)if(f[i])fclose(f[i]);
    if(error&&own)remove(temp);
    if(error&&owncue)remove(sheet);
    return cancelled?"Cancelled":error;
}
