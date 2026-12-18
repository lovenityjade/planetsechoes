#include <time.h>
#include "core.c"
#ifdef CONSOLE
#include "online.h"
#endif
static void note(const char *s){
    FILE *f=fopen(HOME "/qa.log","a");
    if(f){fprintf(f,"%s\n",s);fclose(f);}
}
static void progress(int phase,int percent){
    static int old=-1;
    if(old!=phase*10+percent/10){
        old=phase*10+percent/10;
        char msg[48];snprintf(msg,sizeof msg,"%d %d",phase,percent);note(msg);
    }
}
int main(void){
    note("Starting");
    scan();
#ifdef CONSOLE
    sysModuleLoad(SYSMODULE_NET);
    network_ready=netInitialize()==0&&!curl_global_init(CURL_GLOBAL_DEFAULT);
    number=12345678;quota=6;price=1;
    const char *error=fetch();
    if(!error){
        note(hexid);
        note(reply);
        memcpy(seals[0],hexid,8);
        error=build(seals[0]);
    }
#else
    const char *error=count?build(seals[0]):"No patch";
#endif
    note(error?error:"Verified");
    return !!error;
}
