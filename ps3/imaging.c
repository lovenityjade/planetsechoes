/* Native imaging functions for title and field-map generation.
 * All external 15-bit pixels are stored little-endian, including on Cell. */
#include "Imaging.h"
#include <stdint.h>
#include <string.h>

void ImagingSectionEnter(ImagingSectionCookie *cookie) {(void)cookie;}
void ImagingSectionLeave(ImagingSectionCookie *cookie) {(void)cookie;}
void *ImagingError_MemoryError(void) {return PyErr_NoMemory();}
void *ImagingError_ValueError(const char *s) {
    PyErr_SetString(PyExc_ValueError,s?s:"Image operation failed");
    return NULL;
}
void *ImagingError_ModeError(void) {return ImagingError_ValueError("Invalid mode");}
void *ImagingError_Mismatch(void) {return ImagingError_ValueError("Image mismatch");}

/* The desktop octree preserves original bucket order for equal counts.
 * Use a stable merge here, as Newlib qsort does not guarantee that order. */
void pe_sort(void *ptr,size_t n,size_t w,int (*cmp)(const void *,const void *)){
    unsigned char *p=ptr,*tmp=malloc(n*w);
    if(!tmp){
        for(size_t i=1;i<n;i++)for(size_t j=i;j&&cmp(p+j*w,p+(j-1)*w)<0;j--)
            for(size_t k=j*w;k<(j+1)*w;k++){
                unsigned char b=p[k];p[k]=p[k-w];p[k-w]=b;
            }
        return;
    }
    for(size_t half=1;half<n;half*=2){
        for(size_t a=0;a<n;a+=2*half){
            size_t mid=a+half<n?a+half:n,end=a+2*half<n?a+2*half:n;
            for(size_t i=a,j=mid,k=a;k<end;k++){
                size_t index=(i<mid&&(j==end||cmp(p+i*w,p+j*w)<=0))?i++:j++;
                memcpy(tmp+k*w,p+index*w,w);
            }
        }
        memcpy(p,tmp,n*w);
    }
    free(tmp);
}
static int le(const unsigned char *p){return p[0]+256*p[1];}
static void put(unsigned char *p,int v){p[0]=v;p[1]=v>>8;}

static PyObject *indexed(PyObject *self, PyObject *args){
    Py_buffer src;
    int w,h,tw,th,x,y,sw,sh,count,r,g,b;
    PyObject *logo=Py_None,*result=NULL;
    Imaging im=NULL,small=NULL,canvas=NULL,index=NULL;
    if(!PyArg_ParseTuple(args,"y*iiiiiiiiiiii|O",&src,&w,&h,&tw,&th,&x,&y,&sw,&sh,&count,&r,&g,&b,&logo))return NULL;
    if(w<=0||h<=0||(int64_t)w*h>5000000||src.len!=2*w*h||
       tw<=0||tw>256||th<=0||th>256||x<0||y<0||sw<=0||sh<=0||
       x>tw-sw||y>th-sh||count<1||count>256||(unsigned)r>2||(unsigned)g>2||(unsigned)b>2||
       (logo!=Py_None&&(!PyBytes_Check(logo)||PyBytes_GET_SIZE(logo)!=3*tw*th))){
        ImagingError_ValueError("Invalid image bounds");goto done;
    }
    im=ImagingNewDirty(IMAGING_MODE_RGB,w,h);
    if(!im)goto done;
    int any=0;
    for(int j=0;j<h;j++){
        unsigned char *row=(unsigned char *)im->image[j];
        for(int i=0;i<w;i++){
            int c=le((unsigned char *)src.buf+2*(j*w+i));
            any|=c&32767;
            row[4*i]=((c>>(5*r))&31)*255/31;
            row[4*i+1]=((c>>(5*g))&31)*255/31;
            row[4*i+2]=((c>>(5*b))&31)*255/31;
            row[4*i+3]=255;
        }
    }
    if(!any){ImagingError_ValueError("Empty map image");goto done;}
    float box[4]={0,0,w,h};
    small=ImagingResample(im,sw,sh,IMAGING_TRANSFORM_LANCZOS,box);
    if(!small)goto done;
    ImagingDelete(im);im=NULL;
    canvas=ImagingNew(IMAGING_MODE_RGB,tw,th);
    if(!canvas)goto done;
    if(logo!=Py_None){
        const char *data=PyBytes_AS_STRING(logo);
        for(int j=0;j<th;j++)for(int i=0;i<tw;i++)
            memcpy(canvas->image[j]+4*i,data+3*(j*tw+i),3);
    }
    for(int j=0;j<sh;j++)memcpy(canvas->image[j+y]+4*x,small->image[j],4*sw);
    index=ImagingQuantize(canvas,count,logo==Py_None?2:0,0);
    if(!index)goto done;
    if(index->palette->size>count){ImagingError_ValueError("Palette overflow");goto done;}
    result=PyBytes_FromStringAndSize(NULL,tw*th+512);
    if(!result)goto done;
    unsigned char *out=(unsigned char *)PyBytes_AS_STRING(result);
    for(int j=0;j<th;j++)memcpy(out+j*tw,index->image8[j],tw);
    memset(out+tw*th,0,512);
    for(int i=0;i<index->palette->size;i++){
        unsigned char *c=index->palette->palette+4*i;
        put(out+tw*th+2*i,(c[0]>>3)|((c[1]>>3)<<5)|((c[2]>>3)<<10)|(logo==Py_None?32768:0));
    }
done:
    if(im)ImagingDelete(im);
    if(small)ImagingDelete(small);
    if(canvas)ImagingDelete(canvas);
    if(index)ImagingDelete(index);
    PyBuffer_Release(&src);
    return result;
}
static int blend(int back,int front,int mode){
    int result=0;
    for(int s=0;s<=10;s+=5){
        int a=(back>>s)&31,b=(front>>s)&31;
        int c=mode==0?(a+b)/2:mode==1?a+b:mode==2?a-b:a+b/4;
        result|=(c<0?0:c>31?31:c)<<s;
    }
    return result;
}

static PyObject *paint(PyObject *self,PyObject *args){
    Py_buffer vr,dst,ops;
    int w,h;
    if(!PyArg_ParseTuple(args,"y*w*iiy*",&vr,&dst,&w,&h,&ops))return NULL;
    unsigned char *grid=vr.buf,*pixels=dst.buf,*cmd=ops.buf;
    int valid=w>0&&h>0&&(int64_t)w*h<=5000000&&dst.len==2*w*h&&vr.len==1024*512*2&&ops.len%14==0;
    for(Py_ssize_t k=0;valid&&k<ops.len;k+=14){
        int x=le(cmd+k),y=le(cmd+k+2),u=le(cmd+k+4),v=le(cmd+k+6);
        int pal=le(cmd+k+8),page=le(cmd+k+10),semi=le(cmd+k+12);
        int depth=(page>>7)&3;
        if(depth==3){valid=0;break;}
        if(x>w-16||y>h-16)continue;
        int color[256],used=0;
        for(int i=0;i<256;i++){
            int col=u+i%16,row=v+i/16;
            int sx=((page&15)*64+(col>>(2-depth)))%1024;
            int sy=(((page&16)<<4)+row)%512;
            int px=le(grid+2*(sy*1024+sx));
            if(depth<2){
                int bits=4<<depth;
                int id=(px>>((col&((4>>depth)-1))*bits))&((1<<bits)-1);
                used|=id;
                px=le(grid+2*(((pal>>6)&511)*1024+((pal&63)*16+id)%1024));
            }
            color[i]=px;
        }
        if(depth<2&&!used&&(color[0]&32767)==0x3e0)continue;
        for(int i=0;i<256;i++){
            int px=color[i];
            if(!px)continue;
            unsigned char *at=pixels+2*((y+i/16)*w+x+i%16);
            put(at,semi&&(px&32768)?blend(le(at),px,(page>>5)&3):px);
        }
    }
    PyBuffer_Release(&ops);PyBuffer_Release(&dst);PyBuffer_Release(&vr);
    if(!valid)return ImagingError_ValueError("Invalid PSX field tile");
    Py_RETURN_NONE;
}

static PyObject *backdrop(PyObject *self,PyObject *args){
    Py_buffer src,dst,x,y;
    int w,h;
    if(!PyArg_ParseTuple(args,"y*w*iiy*y*",&src,&dst,&w,&h,&x,&y))return NULL;
    int valid=w>0&&h>0&&(int64_t)w*h<=5000000&&src.len==2*w*h&&
        x.len<=10000000&&y.len<=10000000&&x.len%2==0&&y.len%2==0&&dst.len==x.len*y.len/2;
    const unsigned char *xs=x.buf,*ys=y.buf,*pixels=src.buf;
    unsigned char *out=dst.buf;
    if(valid)for(int j=0;j<y.len;j+=2){
        int sy=le(ys+j);
        if(sy>=h)continue;
        for(int i=0;i<x.len;i+=2){
            int sx=le(xs+i);
            if(sx<w)put(out+(j/2)*x.len+i,le(pixels+2*(sy*w+sx)));
        }
    }
    PyBuffer_Release(&y);PyBuffer_Release(&x);PyBuffer_Release(&dst);PyBuffer_Release(&src);
    if(!valid)return ImagingError_ValueError("Invalid PSX backdrop");
    Py_RETURN_NONE;
}

static PyMethodDef methods[]={
    {"indexed",indexed,METH_VARARGS,NULL},
    {"paint",paint,METH_VARARGS,NULL},
    {"backdrop",backdrop,METH_VARARGS,NULL},
    {NULL}
};
static struct PyModuleDef module={PyModuleDef_HEAD_INIT,"_peimage",NULL,-1,methods};
PyMODINIT_FUNC PyInit__peimage(void){return PyModule_Create(&module);}
