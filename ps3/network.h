/* HTTPS control plane only. The caller provides a configuration, never file data. */
#include <net/net.h>
#include <sysmodule/sysmodule.h>
#include <curl/curl.h>
#include <json-c/json.h>

#define PE_URL "https://planetsechoes.com"
#ifndef CERTS
#define CERTS "/dev_hdd0/PECHOES/roots.pem"
#endif
static char reply[68000],failure[256];
static size_t used;
static size_t append_reply(char *data,size_t size,size_t count,void *unused){
    (void)unused;
    size_t n=size*count;
    if(n>=sizeof reply-used)return 0;
    memcpy(reply+used,data,n);
    used+=n;
    reply[used]=0;
    return n;
}
static long request(const char *body){
    used=0;
    reply[0]=failure[0]=0;
    if(!body||strlen(body)>65536||body[0]!='{')return 0;
    CURL *h=curl_easy_init();
    if(!h)return 0;
    struct curl_slist *headers=NULL;
    headers=curl_slist_append(headers,"Content-Type: application/json");
    headers=curl_slist_append(headers,"Origin: " PE_URL);
    headers=curl_slist_append(headers,"Expect:");
    curl_easy_setopt(h,CURLOPT_URL,PE_URL "/api/v2/patch");
    curl_easy_setopt(h,CURLOPT_HTTPHEADER,headers);
    curl_easy_setopt(h,CURLOPT_USERAGENT,"PlanetsEchoes/0.2 (PlayStation 3)");
    curl_easy_setopt(h,CURLOPT_POSTFIELDS,body);
    curl_easy_setopt(h,CURLOPT_CAINFO,CERTS);
    curl_easy_setopt(h,CURLOPT_SSLVERSION,(long)CURL_SSLVERSION_TLSv1_2);
    curl_easy_setopt(h,CURLOPT_SSL_VERIFYPEER,1L);
    curl_easy_setopt(h,CURLOPT_SSL_VERIFYHOST,2L);
    curl_easy_setopt(h,CURLOPT_IPRESOLVE,CURL_IPRESOLVE_V4);
    curl_easy_setopt(h,CURLOPT_CONNECTTIMEOUT,12L);
    curl_easy_setopt(h,CURLOPT_TIMEOUT,30L);
    curl_easy_setopt(h,CURLOPT_WRITEFUNCTION,append_reply);
    curl_easy_setopt(h,CURLOPT_ERRORBUFFER,failure);
    CURLcode ret=curl_easy_perform(h);
    long status=0;
    if(!ret)curl_easy_getinfo(h,CURLINFO_RESPONSE_CODE,&status);
    else if(!failure[0])snprintf(failure,sizeof failure,"%s",curl_easy_strerror(ret));
    curl_easy_cleanup(h);
    curl_slist_free_all(headers);
    return status;
}
