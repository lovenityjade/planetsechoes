/* Runtime specialization of a console scenario. No seed-specific patch. */
struct reward {
    unsigned char group,code[96],refs[2],texts[2][64];
};
#include "profile.h"
typedef unsigned char byte;
void pe_init(void);
int pe_compress(const byte *,int,byte *,int);
int pe_decompress(const byte *,int,byte *,int);
void pe_fix(byte *);
int pe_check(const byte *,int);
static unsigned be(const unsigned char *);
static unsigned quota=12,price=3,mix=1;
static const char *tiers[]={"Free","Cheap","Affordable","Vanilla","Expensive","Extorsion"};
static byte identity[32];
static unsigned perm[NREWARDS],prng;
static char hexid[13];
static unsigned rnd(void){
    prng^=prng<<13;
    prng^=prng>>17;
    prng^=prng<<5;
    return prng;
}
static void choose(const char *digest){
    char key[128];
    snprintf(key,sizeof key,"Planet's Echoes/PS3/v1/%s",digest);
    mbedtls_sha256_ret((byte *)key,strlen(key),identity,0);
    for(int i=0;i<6;i++)snprintf(hexid+2*i,3,"%02X",identity[i]);
    prng=be(identity+4)|1;
    for(int i=0;i<NREWARDS;i++){
        unsigned options[NREWARDS],n=0;
        for(int j=0;j<=i;j++)if(rewards[j].group==rewards[i].group)options[n++]=j;
        unsigned j=options[rnd()%n];
        perm[i]=i;
        perm[i]=perm[j];
        perm[j]=i;
    }
}

static int sector_io(FILE *f,unsigned lba,byte *data,unsigned size,int write){
    byte sec[2352],back[2352];
    while(size){
        unsigned n=size<2048?size:2048;
        if(fseek(f,lba*2352,SEEK_SET)||fread(sec,1,sizeof sec,f)!=sizeof sec||(sec[18]&32))return 0;
        if(!write)memcpy(data,sec+24,n);
        else if(memcmp(sec+24,data,n)){
            memcpy(sec+24,data,n);
            pe_fix(sec);
            if(fseek(f,lba*2352,SEEK_SET)||fwrite(sec,1,sizeof sec,f)!=sizeof sec||
               fseek(f,lba*2352,SEEK_SET)||fread(back,1,sizeof back,f)!=sizeof back||
               memcmp(back,sec,sizeof sec)||pe_check(back,lba))return 0;
        }
        lba++;data+=n;size-=n;
    }
    return 1;
}

static byte glyph(int i){return hexid[i]-32;}
static unsigned le32(const byte *p){
    return p[0]+256u*p[1]+65536u*p[2]+16777216u*p[3];
}
static int swap_seals(byte *raw,int len){
    int n=0;
    for(int j=0;j+8<=len;j++)if(!memcmp(raw+j,oldseal,8)){
        for(int k=0;k<8;k++)raw[j+k]=glyph(k);
        n++;
    }
    return n;
}

static int shops(FILE *f){
    if(SHOP_LEN>BLOCK||!sector_io(f,SHOP_LBA,buf,SHOP_LEN,0))return 0;
    if(mix){
        unsigned indices[320],count=0;
        for(unsigned i=0;i<sizeof vendors/sizeof *vendors;i++)
            for(unsigned j=0;j<vendors[i][1];j++)indices[count++]=vendors[i][0]+8*j;
        for(unsigned i=1;i<count;i++){
            unsigned j=rnd()%(i+1),a=indices[i],b=indices[j];
            int valid=1;
            for(unsigned k=0;k<count;k++){
                if(k==i||k==j)continue;
                unsigned c=indices[k];
                if(((c-0x4714)/84==(a-0x4714)/84&&!memcmp(buf+c,buf+b,8))||
                   ((c-0x4714)/84==(b-0x4714)/84&&!memcmp(buf+c,buf+a,8)))valid=0;
            }
            if(valid){byte tmp[8];memcpy(tmp,buf+a,8);memcpy(buf+a,buf+b,8);memcpy(buf+b,tmp,8);}
        }
    }
    if(price!=3)for(int i=0;i<416;i++){
        unsigned low=ranges[price][0],v=low+rnd()%(ranges[price][1]-low+1);
        unsigned offset=i<320?PRICE+4*i:MAT_PRICE+4*(i-320);
        for(int k=0;k<4;k++)buf[offset+k]=v>>(8*k);
    }
    return sector_io(f,SHOP_LBA,buf,SHOP_LEN,1);
}

static int customize(FILE *f){
    pe_init();
    int gates=0,labels=0;
    int tagged=0,stamp=0,inserted=0;
    byte seen[NREWARDS]={0};
    int nf=sizeof fields/sizeof fields[0];
    for(int y=0;y<nf;y++){
        unsigned lba=fields[y][0],size=fields[y][1];
        if(size<4||size>BLOCK||!sector_io(f,lba,buf,size,0)||le32(buf)>size-4)return 0;
        int len=pe_decompress(buf+4,le32(buf),diff,0x13000);
        if(len<=0)return 0;
        for(int i=0;i+7<=len;i++){
            byte *p=diff+i;
            if(!memcmp(p,"\x19\x40\x60\0\x0c\0\x03",7)){p[4]=quota;gates++;}
            if(!memcmp(p,"\0\x0f\0\x11\x12",5)){p[3]=16+quota/10;p[4]=16+quota%10;labels++;}
        }
        tagged+=swap_seals(diff,len);
        for(int j=0;j+16<=len;j++){
            byte *q=diff+j;
            if(!memcmp(q,startseal,16)){
                for(int k=0;k<4;k++)q[3+4*k]=identity[k];
                stamp++;
            }
            if(q[0]!=247||memcmp(q+1,"PE3",3))continue;
            unsigned i=q[4]*256+q[5],part=q[6];
            if(i>=NREWARDS||part>2||(seen[i]&(1<<part)))return 0;
            seen[i]|=1<<part;
            const struct reward *r=&rewards[perm[i]];
            if(part==0){
                if(j+96>len)return 0;
                byte first=q[7],second=q[8];
                memcpy(q,r->code,96);
                q[r->refs[0]]=first;
                if(r->refs[1])q[r->refs[1]]=second;
                inserted++;
                j+=95;
            }else{
                if(j+64>len)return 0;
                memcpy(q,r->texts[part-1],64);
                j+=63;
            }
        }
        memset(buf,0,size);
        int n=pe_compress(diff,len,buf+4,size-4);
        if(n<=0||pe_decompress(buf+4,n,packed,BLOCK)!=len||memcmp(diff,packed,len))return 0;
        for(int j=0;j<4;j++)buf[j]=n>>(8*j);
        if(!sector_io(f,lba,buf,size,1))return 0;
        progress(5,100*(y+1)/nf);
        if(cancelled)return 0;
    }
    if(gates!=1||labels!=4||!stamp||!tagged||inserted!=NREWARDS)return 0;
    for(int i=0;i<NREWARDS;i++)if(seen[i]!=(rewards[i].refs[1]?7:3))return 0;

    /* Include the session identity in the save key, title, icons and tracker. */
    if(!sector_io(f,MENU_LBA,buf,113732,0)||swap_seals(buf,113732)!=1)return 0;
    for(int j=0;j<15;j++){
        memcpy(buf+0x50+20*j+4,hexid,12);
        if(j)for(int k=0;k<4;k++){
            byte c=hexid[k];
            buf[0x19c+36*j+9+2*k]=c<='9'?c-'0'+0x4f:c-'A'+0x60;
        }
    }
    memcpy(buf+0x16808,identity,20);
    unsigned carry[5]={0};
    for(int i=0;i<32;i++){
        unsigned v=identity[i];
        for(int k=0;k<5;k++){v+=256*carry[k];carry[k]=v%12;v/=12;}
    }
    for(int k=0;k<5;k++){
        unsigned pos=TITLE_BASE+56+36*k;
        buf[pos+24]=96+(carry[k]%2)*16;
        buf[pos+32]=112+(carry[k]/2)*16;
    }
    if(!sector_io(f,MENU_LBA,buf,113732,1))return 0;
    if(!sector_io(f,TRACKER_LBA,buf,TRACKER_SIZE,0)||swap_seals(buf+TABLE,TRACKER_SIZE-TABLE)!=1)return 0;
    unsigned pos=TABLE+buf[TABLE+26]+256*buf[TABLE+27]+14;
    if(pos+2>TRACKER_SIZE||buf[pos]!=12)return 0;
    buf[pos]=quota;
    return sector_io(f,TRACKER_LBA,buf,TRACKER_SIZE,1)&&shops(f);
}
