#define CERTS "/dev_hdd0/game/PECH00002/USRDIR/roots.pem"
#include "network.h"

static unsigned number;
static int network_ready;
static const char *preset_path=HOME "/settings.txt";
static void restore(void){
    number=(unsigned)time(NULL)%100000000;
    FILE *f=fopen(preset_path,"r");
    if(!f)return;
    unsigned n,q,p,m;
    if(fscanf(f,"%u%u%u%u",&n,&q,&p,&m)==4&&n<100000000&&q>=1&&q<=17&&p<6&&m<2){
        number=n;quota=q;price=p;mix=m;
    }
    fclose(f);
}
static int save(void){
    FILE *f=fopen(preset_path,"w");
    if(!f)return 0;
    int n=fprintf(f,"%08u %u %u %u\n",number,quota,price,mix);
    return !fclose(f)&&n>0;
}
static struct json_object *field(struct json_object *o,const char *k){
    struct json_object *v=NULL;
    if(o&&json_object_is_type(o,json_type_object))json_object_object_get_ex(o,k,&v);
    return v;
}
static int equals(struct json_object *o,const char *k,const char *s){
    struct json_object *v=field(o,k);
    return v&&json_object_is_type(v,json_type_string)&&
        (size_t)json_object_get_string_len(v)==strlen(s)&&!strcmp(json_object_get_string(v),s);
}
static const char *fetch(void){
    if(!network_ready)return "Network unavailable. Check PS3 network settings.";
    char seed[24],body[320];
    snprintf(seed,sizeof seed,"PS3-%08u",number);
    snprintf(body,sizeof body,"{\"format\":\"planets-echoes/2\",\"version\":\"0.2.0\","
        "\"seed\":\"%s\",\"settings\":{\"hints\":false,\"targets\":{\"shards\":%u},"
        "\"shopsanity\":\"%s\",\"random_shops\":%s}}",seed,quota,tiers[price],mix?"true":"false");
    long code=request(body);
    if(!code)return "Connection failed. Check Internet and PS3 clock.";
    if(code!=200)return code==429?"Please wait before retrying.":"Server declined the request.";
    struct json_object *doc=json_tokener_parse(reply),*config=field(doc,"configuration"),
        *opts=field(config,"settings"),*hash=field(doc,"plan_sha256");
    const char *digest=hash?json_object_get_string(hash):NULL;
    int ok=equals(doc,"format","pepatch/1")&&equals(doc,"version","0.2.0")&&
        equals(doc,"writer","ff7-us-raw2352-single/1")&&equals(config,"seed",seed)&&
        (field(opts,"shopsanity")?equals(opts,"shopsanity",tiers[price]):price==3)&&
        (field(opts,"random_shops")?!!json_object_get_boolean(field(opts,"random_shops"))==!!mix:!mix)&&
        json_object_get_int(field(field(opts,"targets"),"shards"))==(int)quota&&
        digest&&json_object_is_type(hash,json_type_string)&&json_object_get_string_len(hash)==64&&
        strspn(digest,"0123456789abcdef")==64;
    if(ok)choose(digest);
    if(doc)json_object_put(doc);
    return ok?NULL:"Incompatible recipe. Please update the app.";
}
