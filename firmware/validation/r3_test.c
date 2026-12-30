// SPDX-License-Identifier: Apache-2.0
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "tag.h"
#include "scale.h"
#include "sdio_slot.h"

static uint8_t tag[16]={3,13};
static const uint8_t commands[][8]={
    {0x20,0,1,0}, {0x20,1,2,0,0}, {0x21,0,4,1,2,1,1},
    {0x21,3,3,1,0,1}, {0,0,2,0x30,4}
};
static unsigned sent,received,mode;
static bool emit(const uint8_t *data,size_t n)
{
    assert(sent<5 && n==(size_t)commands[sent][2]+3 && !memcmp(commands[sent],data,n));
    sent++;
    return true;
}
static bool take(uint8_t *p,unsigned ms)
{
    static const uint8_t frames[][12]={
        {0x40,0,1,0},{0x60,0,5,2,0,0x20,4,0},{0x40,1,1,0},{0x41,0,1,0},
        {0x41,3,1,0},{0x61,5,7,1,1,2,0,0xff,1,0},{0x60,6,3,1,0,1}
    };
    unsigned i=received++;
    assert(ms && i<=7);
    if (mode==1 && i==5) return false;
    if (i<7 && !(i==6 && mode==2)) {
        memcpy(p,frames[i],3+frames[i][2]);
        if (i==5 && mode==3) p[1]=3;  // multi-target discovery
        if (i==5 && mode==4) p[5]=4;  // ISO-DEP, not T2T
        if (i==3 && mode==5) p[3]=1;
    } else {
        memset(p,0,20);
        p[2]=mode==6?16:17;
        memcpy(p+3,tag,16);
        if (mode==7) p[19]=1;
        if (mode==8) p[0]=16;
    }
    return true;
}
static unsigned read_one(unsigned m)
{
    sent=received=0;mode=m;
    return pn7160_read(emit,take);
}
static void nfc(const char *dir)
{
    for (int i=1;i<=73;i++) {
        char file[2048];
        snprintf(file,sizeof file,"%s/F35-%02d.ndef",dir,i);
        FILE *f=fopen(file,"rb");
        assert(f && fread(tag+2,1,13,f)==13 && fgetc(f)==EOF);
        fclose(f);tag[15]=0xfe;
        assert(read_one(0)==(unsigned)i && sent==5);
        assert(read_one(2)==(unsigned)i);
        for(unsigned n=0;n<16;n++) assert(!tag_flavor(tag,n));
    }
    for(unsigned m=1;m<=8;m++) if (m!=2) assert(!read_one(m));
    for (int i=0;i<16;i++) {tag[i]^=128;assert(!read_one(0));tag[i]^=128;}
    memcpy(tag+13,"74",2);assert(!read_one(0));
    memcpy(tag+13,"00",2);assert(!read_one(0));
    puts("NFC host mock: 73 NDEF files with/without credits, 1168 truncations, 7 transport faults, malformed and out-of-range tags passed.");
}
static void bus(void)
{
    // Golden bytes from the A5 R3 16-byte register layout.
    static const uint8_t golden[][SLOT_BYTES]={
        {0x54,0x34,0x12,0xc0,0xab,0x70,0x05,0,0,32,0,0,0,0xa6,0x9b,0},
        {0x41,0x34,0x12,0xc0,0xab,0,0,0,0,32,0,0,0,0x77,0x04,0},
    };
    for(unsigned i=0;i<2;i++) {
        packet_t a={i?ARM:TDS,0xabc01234,i?0:1392},b={0};
        uint32_t seen=0;
        uint8_t slot[16];
        slot_encode(slot,a,0);
        assert(!slot_decode(slot,a.type,&seen,&b) && !seen);
        slot_encode(slot,a,32);
        assert(!memcmp(slot,golden[i],SLOT_BYTES));
        assert(!slot_decode(slot,i?TDS:ARM,&seen,&b) && !seen);
        assert(slot_decode(slot,a.type,&seen,&b));
        assert(seen==32 && b.id==a.id && b.tds_milli==a.tds_milli && b.type==a.type);
        assert(!slot_decode(slot,a.type,&seen,&b));
        slot_encode(slot,a,33);
        for (unsigned k=0;k<128;k++) {
            slot[k/8]^=1u<<(k%8);
            assert(!slot_decode(slot,a.type,&seen,&b) && seen==32);
            slot[k/8]^=1u<<(k%8);
        }
        assert(slot_decode(slot,a.type,&seen,&b) && seen==33);
        slot_encode(slot,(packet_t){'W',a.id,1},34);
        assert(!slot_decode(slot,'W',&seen,&b) && seen==33);
    }
    puts("SDIO mailbox codec: ARM/TDS, duplicates and 256 single-bit errors passed. No hardware transport.");
}
int main(int argc,char **argv)
{
    assert(argc==2);
    scale_t s;
    scale_init(&s,0,0);assert(!s.f.dose && !s.f.saved_dg);
    scale_init(&s,153,0);assert(s.f.dose>15.29f && s.f.dose<15.31f);
    puts("Unspecified dose stays unknown. Stored 15.3 g preserved.");
    nfc(argv[1]);bus();
}
