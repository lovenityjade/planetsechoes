/* Opt-in, one-way local tracing for emulators that log PS1 kernel messages.
 * The same five small ranges feed the BizHawk Lua adapter. No input path. */
typedef unsigned char u8;
typedef unsigned short u16;
#define SAVE ((volatile const u8*)0x8009c6e4u)
static const u16 ranges[][2]={
    {0x4f8,3}, {0xbe4,8}, {0xd04,118}, {0xe64,64}, {0xd8c,2}
};
extern void bios_puts(const char *);
__asm__(".text\n.set push\n.set noreorder\n.align 2\nbios_puts:\n"
        "addiu $9,$0,62\naddiu $8,$0,160\njr $8\nnop\n.set pop\n");

__attribute__((section(".entry"))) void entry(void) {
    static const char digits[]="0123456789ABCDEF";
    char line[408];
    char *p=line;
    *p++='\n';*p++='P';*p++='E';*p++='2';*p++='|';
    unsigned checksum=0;
    for(unsigned j=0;j<sizeof(ranges)/sizeof(ranges[0]);j++){
        const volatile u8 *r=SAVE+ranges[j][0];
        unsigned length=ranges[j][1];
        while(length--){
            unsigned v=*r++;
            checksum=checksum*33+v;
            *p++=digits[v>>4];*p++=digits[v&15];
        }
    }
    *p++='|';
    for(int i=12;i>=0;i-=4)*p++=digits[(checksum>>i)&15];
    *p++='\n';*p=0;
    bios_puts(line);
}

