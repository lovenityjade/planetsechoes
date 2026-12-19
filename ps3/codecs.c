/* Bounded Python buffers for the PPU writer. Numeric results crossing the
 * Python boundary are little-endian to match the browser codec API. */
#include <Python.h>
#include <stdint.h>
#include <string.h>

enum { RAW = 2352, LIMIT = 359850, MAX_BUFFER = 16*1024*1024 };
void pe_init(void);
void pe_fix(unsigned char *);
int pe_check(const unsigned char *, int);
int pe_compress(const unsigned char *, int, unsigned char *, int);
int pe_decompress(const unsigned char *, int, unsigned char *, int);
int pe_gzip(const unsigned char *, size_t, unsigned char *, size_t);

static unsigned char bcd(int n) { return 16*(n/10)+n%10; }

static PyObject *codec(PyObject *module, PyObject *args) {
    const char *operation;
    int cap, start=0;
    Py_buffer in;
    if (!PyArg_ParseTuple(args,"sy*i|i",&operation,&in,&cap,&start)) return NULL;
    PyObject *result=NULL;
    if (in.len > MAX_BUFFER || cap<0 || cap>MAX_BUFFER) goto invalid;
    int length=(int)in.len;
    unsigned char *data=in.buf;
    if (!strcmp(operation,"pe_scan") || !strcmp(operation,"pe_move")) {
        if (start<0 || length%RAW || start>LIMIT-length/RAW) goto invalid;
        if (!strcmp(operation,"pe_move")) {
            if (length!=cap) goto invalid;
            result=PyBytes_FromStringAndSize(in.buf,length);
            if (!result) goto done;
            unsigned char *dest=(unsigned char *)PyBytes_AS_STRING(result);
            for (int i=0;i<length/RAW;i++) {
                int addr=start+i+150;
                dest[i*RAW+12]=bcd(addr/4500);
                dest[i*RAW+13]=bcd(addr/75%60);
                dest[i*RAW+14]=bcd(addr%75);
            }
        } else {
            if (cap<4*(length/RAW)) goto invalid;
            unsigned char *errors=PyMem_Malloc(cap);
            if (!errors) {PyErr_NoMemory();goto done;}
            int used=0;
            for (int i=0;i<length/RAW;i++) {
                int fail=pe_check(data+i*RAW,start+i);
                if (fail) {
                    unsigned code=4*(start+i)+fail;
                    for (int j=0;j<4;j++) errors[used++]=code>>(8*j);
                }
            }
            result=PyBytes_FromStringAndSize((char *)errors,used);
            PyMem_Free(errors);
        }
    } else if (!strcmp(operation,"pe_fix")) {
        if (length!=RAW || cap!=RAW) goto invalid;
        result=PyBytes_FromStringAndSize(in.buf,RAW);
        if (result) pe_fix((unsigned char *)PyBytes_AS_STRING(result));
    } else {
        unsigned char *out=PyMem_Malloc(cap);
        if (!out) {PyErr_NoMemory();goto done;}
        int n=-1;
        if (!strcmp(operation,"pe_compress")) n=pe_compress(data,length,out,cap);
        else if (!strcmp(operation,"pe_decompress")) n=pe_decompress(data,length,out,cap);
        else if (!strcmp(operation,"pe_gzip") && length<=512*1024) n=pe_gzip(data,length,out,cap);
        if (n==-3 && !strcmp(operation,"pe_compress")) PyErr_NoMemory();
        else if (n>=0 && n<=cap) result=PyBytes_FromStringAndSize((char *)out,n);
        else PyErr_SetString(PyExc_ValueError,"Unsupported codec or invalid stream");
        PyMem_Free(out);
    }
    goto done;
invalid:
    PyErr_SetString(PyExc_ValueError,"Invalid PPU codec bounds");
done:
    PyBuffer_Release(&in);
    return result;
}
static PyMethodDef methods[]={{"codec",codec,METH_VARARGS,NULL},{NULL}};
static struct PyModuleDef module={PyModuleDef_HEAD_INIT,"_pecore",NULL,-1,methods};
PyMODINIT_FUNC PyInit__pecore(void) {
    pe_init();
    return PyModule_Create(&module);
}
