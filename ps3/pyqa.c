/* Run the same seed compiler as the service in an isolated PPU interpreter. */
#include <Python.h>
#include <errno.h>
#include <unistd.h>
#include <lv2/systime.h>
#include <lv2/sysfs.h>

#define BASE "/dev_hdd0/PECHOES/"
#ifdef STUDIO
#include <sys/stat.h>
#include "display.h"
#ifdef PACKAGE
#define CERTS "/dev_hdd0/game/PECH00003/USRDIR/roots.pem"
#define LIBRARY L"/dev_hdd0/game/PECH00003/USRDIR/py314"
#endif
#endif
#ifndef LIBRARY
#define LIBRARY L"/dev_hdd0/PECHOES/py314"
#endif
#include "network.h"

/* The Python entry point validates and re-encodes a PE2 envelope before
 * requesting the only allowed endpoint. No path or upload API is exposed. */
static PyObject *fetch_recipe(PyObject *self, PyObject *config){
    if(!PyBytes_Check(config)||PyBytes_GET_SIZE(config)>65536||
       strlen(PyBytes_AS_STRING(config))!=(size_t)PyBytes_GET_SIZE(config))
        return PyErr_Format(PyExc_ValueError,"Invalid configuration");
    static int ready;
    if(!ready){
        sysModuleLoad(SYSMODULE_NET);
        if(netInitialize()!=0||curl_global_init(CURL_GLOBAL_DEFAULT))
            return PyErr_Format(PyExc_ConnectionError,"Network unavailable");
        ready=1;
    }
    long status=request(PyBytes_AS_STRING(config));
    PyObject *result=status==200?PyBytes_FromStringAndSize(reply,used):
        PyErr_Format(PyExc_ConnectionError,"Recipe request failed (%ld)",status);
    memset(reply,0,sizeof reply);
    return result;
}
static PyObject *free_bytes(PyObject *self, PyObject *unused){
    u32 size=0;
    u64 blocks=0;
    if(sysFsGetFreeSize("/dev_hdd0",&size,&blocks)!=0 || !size)
        Py_RETURN_NONE;
    return PyLong_FromUnsignedLongLong(blocks*size);
}
static PyMethodDef transport_methods[]={
    {"free_bytes",free_bytes,METH_NOARGS,NULL},
    {"fetch",fetch_recipe,METH_O,NULL},
    {NULL,NULL,0,NULL}
};
static struct PyModuleDef transport={PyModuleDef_HEAD_INIT,"_petransport",NULL,-1,transport_methods};
PyMODINIT_FUNC PyInit__petransport(void){return PyModule_Create(&transport);}
#define MODULES(X) X(_petransport) X(math) X(_struct) X(_random) X(_sha2) X(_json) X(binascii) X(zlib) X(_bisect) X(_pecore) X(_peimage) X(_multibytecodec) X(_codecs_jp)
#define DECLARE(n) PyMODINIT_FUNC PyInit_##n(void);
MODULES(DECLARE)

int clock_gettime(clockid_t id,struct timespec *t){
    if(id==CLOCK_MONOTONIC){
        int64_t us=sysGetSystemTime();
        t->tv_sec=us/1000000;
        t->tv_nsec=(us%1000000)*1000;
        return 0;
    }
    if(id!=CLOCK_REALTIME){errno=EINVAL;return -1;}
    struct timeval now;
    if(gettimeofday(&now,NULL))return -1;
    t->tv_sec=now.tv_sec;
    t->tv_nsec=now.tv_usec*1000;
    return 0;
}
int clock_getres(clockid_t id,struct timespec *t){
    if(id!=CLOCK_REALTIME&&id!=CLOCK_MONOTONIC){errno=EINVAL;return -1;}
    if(t){t->tv_sec=0;t->tv_nsec=1000;}
    return 0;
}
int nanosleep(const struct timespec *req,struct timespec *rem){
    if(req->tv_sec<0||req->tv_nsec<0||req->tv_nsec>=1000000000){errno=EINVAL;return -1;}
    time_t n=req->tv_sec;
    while(n--)usleep(1000000);
    if(rem)rem->tv_sec=rem->tv_nsec=0;
    return usleep((req->tv_nsec+999)/1000);
}

int fdatasync(int fd){return fsync(fd);}
int pause(void){for(;;)usleep(500000);}

int main(void){
#ifdef STUDIO
    mkdir("/dev_hdd0/PECHOES",0755);
    mkdir("/dev_hdd0/PSXISO",0755);
    if(!init_screen())return 1;
    ioPadInit(1);
    sysUtilRegisterCallback(0,callback,NULL);
    if(PyImport_AppendInittab("_pedisplay",PyInit__pedisplay)<0)return 3;
#endif
    FILE *out=fopen(BASE "python.log","w");
    if(!out)return 2;
    setvbuf(out,NULL,_IONBF,0);
    fprintf(out,"PPU %s\n",Py_GetVersion());
#define REGISTER(n) if(PyImport_AppendInittab(#n,PyInit_##n)<0)return 3;
    MODULES(REGISTER)
    PyPreConfig pre;
    PyPreConfig_InitIsolatedConfig(&pre);
    pre.utf8_mode=1;
    if(PyStatus_Exception(Py_PreInitialize(&pre)))return 4;
    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);
    config.site_import=0;
    config.install_signal_handlers=0;
    config.write_bytecode=0;
    config.module_search_paths_set=1;
    config.use_hash_seed=1;
    config.hash_seed=42;
#define CHECK(call) do {PyStatus st=(call);if(PyStatus_Exception(st)){ \
    fprintf(out,"Error %s\n",st.err_msg?st.err_msg:"exit");return 4;}}while(0)
    CHECK(PyConfig_SetBytesString(&config,&config.program_name,"/dev_hdd0/PECHOES/pyqa.self"));
    CHECK(PyConfig_SetBytesString(&config,&config.home,BASE));
    CHECK(PyConfig_SetString(&config,&config.filesystem_encoding,L"utf-8"));
    CHECK(PyConfig_SetString(&config,&config.stdio_encoding,L"utf-8"));
    CHECK(PyWideStringList_Append(&config.module_search_paths,LIBRARY));
    fprintf(out,"Initializing\n");
    CHECK(Py_InitializeFromConfig(&config));
    PyConfig_Clear(&config);
    fprintf(out,"Initialized\n");
    int rc=PyRun_SimpleString(
        "import sys\n"
        "sys.stderr=sys.stdout=open('/dev_hdd0/PECHOES/compile.log','w',encoding='utf-8',buffering=1)\n"
#ifdef STUDIO
        "from pe_app import run\n"
        "run()\n");
    ioPadEnd();
    sysUtilUnregisterCallback(0);
#else
        "from probe import check\n"
        "check()\n");
#endif
    fprintf(out,"Result %d\n",rc);
    Py_FinalizeEx();
    fclose(out);
    return !!rc;
}
