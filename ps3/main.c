#include <malloc.h>
#include <time.h>
#include <io/pad.h>
#include <sysutil/video.h>
#include <sysutil/sysutil.h>
#include <rsx/rsx.h>
#include <rsx/gcm_sys.h>
#include "core.c"
#include "screen.h"
#ifdef CONSOLE
#include "online.h"
static int digit;
#endif

#define W 1280
#define H 720
static unsigned char skin[W*H*4+95*1281],letters[32800],widths[1302],archive[14336];
static uint32_t frame[W*H],*buffers[2];
static gcmContextData *ctx;
static videoResolution res;
static int selected,loaded,quit;
static int le(unsigned char *p){return p[0]+256*p[1];}
static int load_font(void){
    for(int disc=0;disc<3;disc++){
        FILE *f=tracks[disc][0]?fopen(tracks[disc],"rb"):NULL;
        if(!f)continue;
        int good=1;
        for(int j=0;j<7;j++)
            if(fseek(f,(615+j)*2352+24,SEEK_SET)||fread(archive+j*2048,1,2048,f)!=2048)good=0;
        fclose(f);
        int pos=0;
        for(int i=0;i<3&&good;i++){
            if(pos+6>13266){good=0;break;}
            int size=le(archive+pos);
            pos+=6;
            if(!size||pos+size>13266){good=0;break;}
            if(i){
                unsigned length=i==1?sizeof letters:sizeof widths;
                z_stream s={0};
                s.next_in=archive+pos;s.avail_in=size;
                s.next_out=i==1?letters:widths;s.avail_out=length;
                if(inflateInit2(&s,31)!=Z_OK){good=0;break;}
                good=inflate(&s,Z_FINISH)==Z_STREAM_END&&s.total_out==length;
                inflateEnd(&s);
            }
            pos+=size;
        }
        if(good&&letters[4]==8&&le(letters+8)==524)return 1;
    }
    return 0;
}

static void text(int x,int y,const char *s,int right,uint32_t color,int native){
    for(;*s&&x+36<right;s++){
        unsigned id=(unsigned char)*s-32;
        if(id>=95)id=31;
        if(native&&loaded){
            for(int j=0;j<12;j++)for(int i=0;i<12;i++){
                int k=(id/21*12+j)*256+id%21*12+i;
                int idx=(letters[544+k/2]>>(4*(k%2)))&15;
                int rgb=le(letters+20+2*(14*16+idx));
                if(!rgb)continue;
                uint32_t c=((rgb&31)<<19)|((rgb&992)<<6)|((rgb&31744)>>7);
                for(int v=0;v<3;v++)for(int u=0;u<3;u++){
                    int dx=x+3*(i+(widths[id]>>5))+u;
                    if(dx<right)frame[(y-18+j*3+v)*W+dx]=c;
                }
            }
            x+=3*(widths[id]&31);
        }else{
            unsigned char *glyph=skin+W*H*4+id*1281;
            for(int i=0;i<1280;i++){
                unsigned a=glyph[i+1];
                if(!a)continue;
                uint32_t *p=&frame[(y-19+i/32)*W+x+i%32],c=0;
                for(int b=0;b<=16;b+=8)c|=((((color>>b)&255)*a+((*p>>b)&255)*(255-a))/255)<<b;
                *p=c;
            }
            x+=glyph[0];
        }
    }
}

static int init_screen(void){
    uLongf len=sizeof skin;
    if(uncompress(skin,&len,artwork,sizeof artwork)!=Z_OK||len!=sizeof skin)return 0;
    void *host=memalign(1024*1024,32*1024*1024);
    if(!host)return 0;
    rsxInit(&ctx,1024*1024,32*1024*1024,host);
    videoState state;
    if(!ctx||videoGetState(0,0,&state)||videoGetResolution(state.displayMode.resolution,&res))return 0;
    videoConfiguration cfg={0};
    cfg.resolution=state.displayMode.resolution;
    cfg.aspect=state.displayMode.aspect;
    cfg.format=VIDEO_BUFFER_FORMAT_XRGB;
    cfg.pitch=4*res.width;
    if(videoConfigure(0,&cfg,NULL,0))return 0;
    gcmSetFlipMode(GCM_FLIP_VSYNC);
    for(int i=0;i<2;i++){
        u32 off;
        buffers[i]=rsxMemalign(64,cfg.pitch*res.height);
        if(!buffers[i]||rsxAddressToOffset(buffers[i],&off)||gcmSetDisplayBuffer(i,off,cfg.pitch,res.width,res.height))return 0;
    }
    gcmResetFlipStatus();
    gcmSetFlip(ctx,1);
    rsxFlushBuffer(ctx);
    gcmSetWaitFlip(ctx);
    return 1;
}

static void show(const char *message,int pct){
    static int id=0;
    for(int i=0;i<W*H;i++)frame[i]=be(skin+4*i)>>8;
#ifdef CONSOLE
    const char *rows[]={"Seed number","Shard preset","Shards needed","Shop prices","Shop inventory"};
    char s[24],q[32];
    snprintf(s,sizeof s,"%08u",number);
    snprintf(q,sizeof q,"%u of 17",quota);
    const char *values[]={s,quota==6?"Sprint":quota==10?"Standard":quota==14?"Epic":quota==17?"Marathon":"Custom",
        q,tiers[price],mix?"Shuffle":"Fixed pool"};
    for(int r=0;r<5;r++){
        int y=293+45*r;
        if(selected==r)for(int j=y-20;j<y+20;j++)for(int i=118;i<732;i++)
            frame[j*W+i]=i<124?0x79f5e7:0x2849a5;
        text(144,y,rows[r],415,selected==r?0x79f5e7:0xffffff,0);
        text(443,y,values[r],732,0xffffff,1);
    }
    if(!selected)for(int i=0,x=443;i<8;i++){
        int dx=loaded?3*(widths[s[i]-32]&31):skin[W*H*4+(s[i]-32)*1281];
        if(i==digit)for(int j=308;j<311;j++)for(int k=x;k<x+dx;k++)frame[j*W+k]=0x79f5e7;
        x+=dx;
    }
    text(798,288,q,1160,0xffffff,1);
    for(int i=0;i<3;i++){
        char cd[]="CD 1";
        cd[3]+=i;
        text(798+i*118,420,tracks[i][0]?cd:"Missing",1162,tracks[i][0]?0x79f5e7:0xffad86,0);
    }
    text(134,572,message,1165,0xffffff,1);
#else
    for(int i=0;i<3;i++){
        const char *name=strrchr(tracks[i],'/');
        text(255,345+56*i,name?name+1:"Missing BIN",681,name?0xffffff:0xffb783,0);
    }
    char seed[64];
    if(count)snprintf(seed,sizeof seed,"<  %s  >",seals[selected]);
    else strcpy(seed,"No .pe3 in PECHOES");
    text(755,342,seed,1160,0xffffff,1);
    text(134,564,message,1150,0xffffff,1);
#endif
    for(int j=598;j<608;j++)for(int i=0;i<1010;i++)
        frame[j*W+i+135]=i*100<pct*1010?0x64f3ce:0x04092b;
    while(gcmGetFlipStatus())usleep(300);
    gcmResetFlipStatus();
    for(int y=0;y<res.height;y++){
        uint32_t *row=frame+(y*H/res.height)*W;
        for(int x=0;x<res.width;x++)buffers[id][y*res.width+x]=row[x*W/res.width];
    }
    gcmSetFlip(ctx,id);
    rsxFlushBuffer(ctx);
    gcmSetWaitFlip(ctx);
    id^=1;
}

static void callback(u64 status,u64 param,void *user){
    (void)param;(void)user;
    if(status==SYSUTIL_EXIT_GAME)quit=cancelled=1;
}
static int buttons(void){
    static int held;
    sysUtilCheckCallback();
    padData p={0};
    if(ioPadGetData(0,&p)||!p.len)return 0;
    int b=p.BTN_CROSS|p.BTN_CIRCLE<<1|p.BTN_LEFT<<2|p.BTN_RIGHT<<3|p.BTN_TRIANGLE<<4|p.BTN_UP<<5|p.BTN_DOWN<<6|p.BTN_SQUARE<<7|p.BTN_START<<8|p.BTN_L1<<9|p.BTN_R1<<10;
    int edge=b&~held;
    held=b;
    return edge;
}
static void progress(int phase,int percent){
    static int last=-1;
    const char *labels[]={"Checking CD 1","Checking CD 2","Checking CD 3","Building disc","Verifying disc","Shuffling and verifying rewards"};
    if(buttons()&2)cancelled=1;
#ifdef CONSOLE
    int value=(phase*100+percent)/6;
#else
    int value=(phase*100+percent)/5;
#endif
    if(last==value)return;
    last=value;
    char line[64];
    snprintf(line,sizeof line,"%s    %d%%",labels[phase],value);
    show(line,value);
}
int main(void){
    if(!init_screen())return 1;
    ioPadInit(1);
    sysUtilRegisterCallback(0,callback,NULL);
    mkdir(HOME,0755);
    mkdir(ISO,0755);
    int refresh=1;
#ifdef CONSOLE
    sysModuleLoad(SYSMODULE_NET);
    network_ready=netInitialize()==0&&!curl_global_init(CURL_GLOBAL_DEFAULT);
    restore();
    int reload=1;
    const char *help[]={"Left / Right change digit. L1 / R1 move the cursor.",
        "Choose a preset or adjust the shard count below.",
        "More shards mean a longer hunt. Find up to 17.",
        "Vanilla keeps the original prices. Other tiers set ranges.",
        "Shuffle moves stock between shops for this seed."};
#endif
    while(!quit){
        int b=buttons();
        if((b&2)||quit)break;
#ifdef CONSOLE
        if(reload||(b&16)){
            scan();
            loaded=load_font();
            reload=0;
            refresh=1;
        }
        if(b&96)selected=(selected+(b&32?4:1))%5;
        if(b&1536)digit=(digit+(b&512?7:1))%8;
        if(b&12){
            int d=b&4?-1:1;
            if(selected==0){
                unsigned step=1;
                for(int i=digit;i<7;i++)step*=10;
                int old=number/step%10;
                number+=((old+10+d)%10-old)*(int)step;
            }else if(selected==1){
                unsigned presets[]={6,10,14,17};
                int i=0;
                while(i<3&&quota>presets[i])i++;
                if(d>0&&quota<presets[i])i--;
                quota=presets[(i+4+d)%4];
            }else if(selected==2)quota=(quota+16+d)%17+1;
            else if(selected==3)price=(price+6+d)%6;
            else mix=!mix;
        }
        if(b&128)number=(number*1664525u+1013904223u+(unsigned)time(NULL))%100000000;
        if(b&~1)refresh=1;
#else
        if(refresh||(b&16)){
            selected=0;
            scan();
            loaded=load_font();
            refresh=1;
        }
        if((b&12)&&count){
            selected=(selected+count+(b&4?-1:1))%count;
            refresh=1;
        }
#endif
        int ready=tracks[0][0]&&tracks[1][0]&&tracks[2][0]&&count;
        if(refresh){
#ifdef CONSOLE
            show(b&256?(save()?"Settings saved on this PS3":"Could not save settings"):
                ready?help[selected]:"Add all three US BINs to PSXISO and rescan",0);
#else
            show(!count?"Add a patch to /dev_hdd0/PECHOES":ready?"Ready to verify your original discs":"Add the three US BINs to PSXISO",0);
#endif
            refresh=0;
        }
        if((b&1)&&ready){
            cancelled=0;
#ifdef CONSOLE
            show("Requesting seed from planetsechoes.com",0);
            const char *error=fetch();
            if(!error&&!quit){
                memcpy(seals[0],hexid,8);
                error=build(seals[0]);
            }
            char result[64];
            snprintf(result,sizeof result,"Disc %.8s saved in PSXISO",hexid);
            show(error?error:result,error?0:100);
#else
            const char *error=build(seals[selected]);
            show(error?error:"Disc verified and saved in PSXISO",error?0:100);
#endif
        }
        usleep(16000);
    }
    ioPadEnd();
    sysUtilUnregisterCallback(0);
    return 0;
}
