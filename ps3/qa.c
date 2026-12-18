#include "core.c"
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
    const char *error=count?build(seals[0]):"No patch";
    note(error?error:"Verified");
    return !!error;
}
