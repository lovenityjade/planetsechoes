/* Controller and presentation bridge. Rendering never opens a game track. */
#include <stdint.h>
#include <string.h>
#include <zlib.h>
#include <malloc.h>
#include <time.h>
#include <io/pad.h>
#include <sysutil/video.h>
#include <sysutil/sysutil.h>
#include <rsx/rsx.h>
#include <rsx/gcm_sys.h>

#include "screen.h"
#define W 1280
#define H 720
static unsigned char skin[W*H*4+224*1281];
static uint32_t frame[W*H],*buffers[2];
static gcmContextData *ctx;
static videoResolution res;
static int quit,cancelled;
static int init_screen(void){
    uLongf len=sizeof skin;
    if(uncompress(skin,&len,artwork,sizeof artwork)!=Z_OK||len!=sizeof skin)return 0;
    void *host=memalign(1024*1024,4*1024*1024);
    if(!host)return 0;
    rsxInit(&ctx,1024*1024,4*1024*1024,host);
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


static void present(void){
    static int id;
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

static int glyph(unsigned id,int x,int y,uint32_t color,int draw){
    // Barlow C1 atlas slots from assets.py. The font has no arrow.
    switch(id){
        case 0x153:id=128;break;
        case 0x152:id=129;break;
        case 0x2019:id=130;break;
        case 0x2013:id=131;break;
        case 0x2014:id=132;break;
        case 0x2192:id='>';break;
    }
    if(id<32||id>255)id=63;
    unsigned char *g=skin+W*H*4+(id-32)*1281;
    if(draw&&y>=20&&y<H-21&&x>=0&&x<W-32){
        for(int i=0;i<1280;i++){
            unsigned a=g[i+1];
            if(!a)continue;
            uint32_t *p=frame+(y-19+i/32)*W+x+i%32,c=0;
            for(int b=0;b<=16;b+=8)c|=((((color>>b)&255)*a+((*p>>b)&255)*(255-a))/255)<<b;
            *p=c;
        }
    }
    return g[0];
}

static void label(PyObject *s,int x,int y,int right,int lines,uint32_t color){
    if(!PyUnicode_Check(s))return;
    int start=x;
    Py_ssize_t n=PyUnicode_GET_LENGTH(s);
    for(Py_ssize_t i=0;i<n;i++){
        unsigned ch=PyUnicode_READ_CHAR(s,i);
        int width=glyph(ch,0,0,0,0);
        if(ch==' '&&lines>1){
            int end=x+width;
            for(Py_ssize_t k=i+1;k<n&&PyUnicode_READ_CHAR(s,k)!=' ';k++)
                end+=glyph(PyUnicode_READ_CHAR(s,k),0,0,0,0);
            if(end>right){lines--;x=start;y+=30;continue;}
        }
        if(x+width>right){
            if(--lines==0)return;
            x=start;y+=30;
        }
        x+=glyph(ch,x,y,color,1);
    }
}

static void literal(const char *s,int x,int y,int right,uint32_t color){
    PyObject *txt=PyUnicode_FromString(s);
    if(txt){label(txt,x,y,right,1,color);Py_DECREF(txt);}
}
#define AQUA 0x79f5e7
#define WHITE 0xf5f8ff
/* Nearest-neighbour expansion of Kenney's 16 px RGBA prompts. */
static void prompt(const unsigned char *sprite,int x){
    for(int v=0;v<48;v++)for(int u=0;u<48;u++){
        const unsigned char *p=sprite+4*(16*(v/3)+u/3);
        int i=(641+v)*W+x+u;
        unsigned bg=frame[i],a=p[3],out=0;
        for(int c=0;c<3;c++){
            int shift=16-8*c;
            out|=((p[c]*a+((bg>>shift)&255)*(255-a)+127)/255)<<shift;
        }
        frame[i]=out;
    }
}
static void controls(const char *mode,int total,int fr,int busy){
    int gil=!strcmp(mode,"gil"),seek=!strcmp(mode,"seek"),digits=!strcmp(mode,"digits");
    int home=!strcmp(mode,"home"),text=!strcmp(mode,"text"),jump=gil||seek||!strcmp(mode,"jump");
    prompt(icon_circle,970);
    literal(busy?(fr?"Annuler":"Cancel"):home?(fr?"Quitter":"Exit"):(fr?"Retour":"Back"),1020,665,1190,WHITE);
    if(busy)return;
    prompt(icon_cross,100);
    literal((digits||text)?"OK":(fr?"Choisir":"Select"),151,665,273,WHITE);
    prompt(icon_pad,275);
    int edit=digits||text||jump||!strcmp(mode,"edit");
    literal(edit?(fr?"Modifier":"Edit"):(fr?"Naviguer":"Move"),327,665,454,WHITE);
    if(gil||seek){
        prompt(icon_start,457);
        literal(seek?(fr?"Trouver":"Find"):(fr?"Montant":"Amount"),507,665,677,WHITE);
    }else if(total>7){
        prompt(icon_l1,457);prompt(icon_r1,502);
        literal("Page",554,665,677,WHITE);
    }
    if(home){
        prompt(icon_start,457);
        literal(fr?"Sauver":"Save",507,665,677,WHITE);
    }
    if(home||text||jump){
        prompt(icon_square,680);
        literal(jump?"-100":text?(fr?"Couper":"Trim"):(fr?"Tirage":"Roll"),731,665,855,WHITE);
    }
    if(jump){
        prompt(icon_triangle,837);
        literal("+100",887,665,968,WHITE);
    }
}
static PyObject *render(PyObject *self,PyObject *args){
    PyObject *heading,*rows,*tip;
    int pos,total,selected,fr,pct;
    const char *mode="browse";
    if(!PyArg_ParseTuple(args,"OiiiOOpi|s",&heading,&pos,&total,&selected,&rows,&tip,&fr,&pct,&mode))return NULL;
    if(!PyList_Check(rows)||PyList_GET_SIZE(rows)>7)return PyErr_Format(PyExc_ValueError,"Rows");
    for(int i=0;i<W*H;i++){
        unsigned char *p=skin+i*4;
        frame[i]=(p[0]<<16)|(p[1]<<8)|p[2];
    }
    label(heading,134,245,627,1,AQUA);
    char count[48];
    if(total>9999)snprintf(count,sizeof count,"%d",pos);
    else snprintf(count,sizeof count,"%d / %d",pos,total);
    literal(count,644,245,771,AQUA);
    for(int j=0;j<PyList_GET_SIZE(rows);j++){
        PyObject *pair=PyList_GET_ITEM(rows,j);
        if(!PyTuple_Check(pair)||PyTuple_GET_SIZE(pair)!=2)return PyErr_Format(PyExc_ValueError,"Row");
        int y=294+45*j;
        if(j==selected)for(int v=y-20;v<y+20;v++)for(int u=118;u<768;u++)
            frame[v*W+u]=u<124?AQUA:0x2849a5;
        PyObject *value=PyTuple_GET_ITEM(pair,1);
        label(PyTuple_GET_ITEM(pair,0),135,y,PyUnicode_GetLength(value)?489:752,1,j==selected?AQUA:WHITE);
        label(value,500,y,756,1,WHITE);
    }
    literal(pct<0?(fr?"Détails":"Details"):!strcmp(mode,"check")?(fr?"Vérification":"Disc check"):(fr?"Création":"Disc build"),833,245,1154,AQUA);
    label(tip,833,295,1150,10,WHITE);
    if(pct>=0)for(int y=584;y<594;y++)for(int x=0;x<310;x++)
        frame[y*W+x+833]=100*x<310*pct?AQUA:0x04092b;
    controls(mode,total,fr,pct>=0);
    present();
    Py_RETURN_NONE;
}
static PyObject *poll_input(PyObject *self,PyObject *unused){
    int b=buttons();
    if(!b)usleep(16000);
    return PyLong_FromLong(quit?-1:b);
}
static PyMethodDef display_methods[]={
    {"render",render,METH_VARARGS,NULL},{"buttons",poll_input,METH_NOARGS,NULL},{NULL,NULL,0,NULL}
};
static struct PyModuleDef display={PyModuleDef_HEAD_INIT,"_pedisplay",NULL,-1,display_methods};
PyMODINIT_FUNC PyInit__pedisplay(void){return PyModule_Create(&display);}
