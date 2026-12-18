/* Run the same seed compiler as the service in an isolated PPU interpreter. */
#include <Python.h>
#include <errno.h>
#include <unistd.h>
#include <lv2/systime.h>

#define BASE "/dev_hdd0/PECHOES/"
#define MODULES(X) X(math) X(_struct) X(_random) X(_sha2) X(_json) X(binascii) X(zlib) X(_bisect) X(_pecore)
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
    CHECK(PyWideStringList_Append(&config.module_search_paths,L"/dev_hdd0/PECHOES/py314"));
    fprintf(out,"Initializing\n");
    CHECK(Py_InitializeFromConfig(&config));
    PyConfig_Clear(&config);
    fprintf(out,"Initialized\n");
    int rc=PyRun_SimpleString(
        "import sys\n"
        "sys.stderr=sys.stdout=open('/dev_hdd0/PECHOES/compile.log','w',encoding='utf-8',buffering=1)\n"
        "from probe import check\n"
        "check()\n");
    fprintf(out,"Result %d\n",rc);
    Py_FinalizeEx();
    fclose(out);
    return !!rc;
}
