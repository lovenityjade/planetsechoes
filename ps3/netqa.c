#include <stdio.h>
#include <string.h>
#include "network.h"
int main(void){
    FILE *out=fopen("/dev_hdd0/PECHOES/net.log","w");
    if(!out)return 1;
    int m=sysModuleLoad(SYSMODULE_NET);
    int n=netInitialize();
    int c=curl_global_init(CURL_GLOBAL_DEFAULT);
    fprintf(out,"%d %d %d %s\n",m,n,c,curl_version());fflush(out);
    long code=request("{\"format\":\"planets-echoes/2\",\"version\":\"0.2.0\",\"seed\":\"P0 reference\",\"settings\":{\"auto_save\":true,\"dungeon_layout\":\"Original\"}}");
    fprintf(out,"response %ld %s %.420s\n",code,failure,reply);
    fclose(out);
    return 0;
}
