/* Mode 2 XA verification and repair. Never writes data or addresses.
 * P parity is over header (zeroed), subheaders, data and EDC. Q includes P.
 */
#include <stdint.h>
#include <string.h>
#include <stddef.h>
typedef uint8_t u8;
static uint32_t crc[256];
static u8 twice[256], divide3[256];

void pe_init(void) {
    for (unsigned i=0; i<256; ++i) {
        unsigned c=i;
        for (int n=0;n<8;n++) c=(c>>1)^((c&1)?0xd8018001u:0);
        crc[i]=c;
        twice[i]=(i<<1)^((i&128)?0x11d:0);
        divide3[i^twice[i]]=i;
    }
}

static void rs(u8 *data,int columns,int rows,int spacing,int step,u8 *dst) {
    int length=rows*columns;
    for(int x=0;x<columns;x++){
        int pos=(x>>1)*spacing+(x&1);
        unsigned a=0,b=0;
        for(int y=0;y<rows;y++){
            unsigned v=data[pos];
            pos+=step;
            if(pos>=length)pos-=length;
            a=twice[a^v];
            b^=v;
        }
        unsigned first=divide3[twice[a]^b];
        dst[x]=first;
        dst[columns+x]=first^b;
    }
}
void pe_fix(u8 *s) {
    int form2=s[18]&32;
    int end=form2?2348:2072;
    uint32_t v=0;
    for(int i=16;i<end;i++)v=(v>>8)^crc[(v^s[i])&255];
    for(int i=0;i<4;i++)s[end+i]=v>>(i*8);
    if(form2)return;
    u8 msf[4];
    memcpy(msf,s+12,4);
    memset(s+12,0,4);
    rs(s+12,86,24,2,86,s+2076);
    rs(s+12,52,43,86,88,s+2248);
    memcpy(s+12,msf,4);
}

static int bcd(int a){return (a/10)*16+(a%10);}
int pe_check(const u8 *s,int lba) {
    static const u8 sync[12]={0,255,255,255,255,255,255,255,255,255,255,0};
    int t=lba+150;
    if(memcmp(s,sync,12)||s[15]!=2||s[12]!=bcd(t/4500)||s[13]!=bcd(t/75%60)||s[14]!=bcd(t%75))return 1;
    if(memcmp(s+16,s+20,4))return 2;
    int off=(s[18]&32)?2348:2072;
    if(off==2348 && !(s[2348]|s[2349]|s[2350]|s[2351]))return 0; /* optional EDC */
    u8 tmp[2352];
    memcpy(tmp,s,2352);
    pe_fix(tmp);
    return memcmp(tmp+off,s+off,2352-off)?3:0;
}
int pe_scan(const u8 *s,int start,int count,int *bads,int max) {
    int n=0;
    for(int i=0;i<count;i++,s+=2352){
        int failure=pe_check(s,start+i);
        if(failure && n<max)bads[n++]=(start+i)*4+failure;
    }
    return n;
}
