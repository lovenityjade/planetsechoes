/* FFVII field LZSS: bounded previous-match chains and minimum-bit parsing.
 * The game mirrors a 4096 byte dictionary and cannot copy a distance of 4096.
 * Each token costs a flag bit plus one literal byte or two reference bytes.
 */
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

int pe_compress(const uint8_t *in, int length, uint8_t *out, int room) {
    if (!in || !out || length<0 || length>8*1024*1024 || room<0) return -1;
    if (!length) return 0;
    int *latest=malloc(65536*sizeof(int)), *prev=malloc(4096*sizeof(int));
    /* Only the next 18 costs can affect a decision. Keep them in a ring
     * and retain just the reference and length for the forward pass.
     * Separate arrays avoid a padded 8-byte allocation per input byte. */
    uint32_t costs[32]={0};
    uint16_t *refs=malloc((size_t)length*sizeof(*refs));
    uint8_t *counts=calloc((size_t)length,sizeof(*counts));
    int pos=0;
    if (!latest || !prev || !refs || !counts) { pos=-3; goto cleanup; }
    memset(latest,0xff,65536*sizeof(int));
    for (int i=0;i+2<length;i++) {
        unsigned hash=((in[i]*257u+in[i+1])*251u+in[i+2])&65535;
        int j=latest[hash], best=2;
        prev[i&4095]=j;
        latest[hash]=i;
        int cap=length-i<18?length-i:18;
        for (int effort=0;j>=0 && i-j<4096 && effort<192;j=prev[j&4095],effort++) {
            if (in[i+best]!=in[j+best]) continue;
            int k=0;
            while (k<cap && in[j+k]==in[i+k]) k++;
            if (k>best) {
                best=k;
                refs[i]=(j+0xfee)&4095;
                counts[i]=(uint8_t)k;
                if (best==cap) break;
            }
        }
    }
    for (int i=length-1;i>=0;i--) {
        uint32_t best=9+costs[(i+1)&31];
        unsigned n=1;
        for (int q=3;q<=counts[i];q++) {
            uint32_t cost=17+costs[(i+q)&31];
            if (cost<=best) {best=cost; n=(unsigned)q;}
        }
        costs[i&31]=best;
        counts[i]=(uint8_t)n;
    }
    if ((costs[0]+7u)/8u>(unsigned)room) { pos=-2; goto cleanup; }
    for (int i=0;i<length;) {
        int flag=pos++;
        out[flag]=0;
        for (unsigned bit=0;bit<8 && i<length;bit++) {
            if (counts[i]==1) {
                out[flag]|=(uint8_t)(1u<<bit);
                out[pos++]=in[i];
            } else {
                out[pos++]=(uint8_t)refs[i];
                out[pos++]=(uint8_t)(((refs[i]>>4)&0xf0)|(counts[i]-3));
            }
            i+=counts[i];
        }
    }
cleanup:
    free(latest); free(prev); free(refs); free(counts);
    return pos;
}


/* Decode trusted disc streams, and check back-references in each generated stream. */
int pe_decompress(const uint8_t *in,int size,uint8_t *out,int cap) {
    if (!in || !out || size<0 || cap<0) return -1;
    int used=0;
    for (int i=0;i<size;) {
        unsigned mask=in[i++];
        for (int k=0;k<8 && i<size;k++) {
            if (mask&(1u<<k)) {
                if (used>=cap) return -2;
                out[used++]=in[i++];
            } else {
                if (i>=size-1) return -1;
                int offset=in[i]|((in[i+1]&240)<<4);
                int distance=(used+0xfee - offset)&4095;
                int count=(in[i+1]&15)+3;
                if (!distance) return -1;
                if (cap-used<count) return -2;
                i+=2;
                for (int j=0;j<count;j++) {
                    out[used]=used<distance?0:out[used-distance];
                    used++;
                }
            }
        }
    }
    return used;
}
