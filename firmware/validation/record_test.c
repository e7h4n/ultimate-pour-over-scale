// SPDX-License-Identifier: Apache-2.0
// Feed raw ADS1232 samples through the R4D input pipeline, scale and archive.
// Model an erased NOR partition and check the read-only CSV export.
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#include <inttypes.h>
#include <string.h>
#include "inputs.h"
#include "flash_log.h"
#include "bridge_adc.h"
#include "link.h"

static uint8_t nor[CUP_SLOTS*CUP_BLOCK];
static pair_record ram[CUP_MAX_SAMPLES];
static int fail_at=-1,writes;
static bool rd(void *ctx,size_t off,void *dst,size_t n)
{
    assert(ctx==nor && off<=sizeof nor && n<=sizeof nor-off);
    memcpy(dst,nor+off,n);
    return true;
}
static bool wr(void *ctx,size_t off,const void *src,size_t n)
{
    assert(ctx==nor && off<=sizeof nor && n<=sizeof nor-off && !(n%4) && !(off%4));
    bool torn=writes++==fail_at;
    if(torn)n/=2;
    for(size_t i=0;i<n;i++) {
        assert(nor[off+i]==0xff);
        nor[off+i]=((const uint8_t *)src)[i];
    }
    return !torn;
}
static brew_device flash={nor,rd,wr};
static FILE *open_csv(uint32_t id)
{
    char name[24];
    snprintf(name,sizeof name,"%08"PRIX32".CSV",id);
    FILE *f=fopen(name,"w+");
    assert(f && brew_csv(&flash,id,f));
    rewind(f);
    return f;
}
static void archive_checks(void)
{
    FILE *f=tmpfile();
    assert(f && !brew_command(&flash,"PING",f));
    assert(brew_command(&flash,"LIST",f) && brew_command(&flash,"GET 0000002B",f));
    assert(brew_command(&flash,"GET 00000000",f) && brew_command(NULL,"LIST",f));
    assert(!brew_csv(&flash,0x0badcafe,f));
    uint32_t id=0x1900;
    unsigned slot;
    assert(brew_find_free(&flash,id,&slot));
    assert(slot>=5);
    cup_header h={.id=id,.kind=CUP_MANUAL,.n=4810};
    assert(brew_save(&flash,slot,&h,ram) && brew_csv(&flash,id,f));
    unsigned next;
    assert(brew_find_free(&flash,id+1,&next) && next==slot+2);
    nor[slot*CUP_BLOCK+CUP_START+25]^=0x02;
    assert(!brew_csv(&flash,id,f));
    assert(brew_csv(&flash,43,f));
    puts("PASS  multi-block cup, duplicate protection, unknown command and damaged payload");
    h.n=90;
    // Simulate power loss part way through header, data or 4-byte commit word.
    for(int k=0;k<7;k++){
        memset(nor+slot*CUP_BLOCK,0xff,2*CUP_BLOCK);
        writes=0; fail_at=k;
        assert(!brew_save(&flash,slot,&h,ram) && !brew_csv(&flash,h.id,f));
        assert(brew_csv(&flash,43,f));
        assert(brew_find_free(&flash,id,&next) && next==slot+1);
    }
    fail_at=-1;
    assert(brew_save(&flash,next,&h,ram));
    cup_tail t={.tds=1234,.id=h.id,.us=1};
    fail_at=writes;
    assert(!brew_tds(&flash,next,&t) && brew_csv(&flash,h.id,f));
    fail_at=-1;
    puts("PASS  7 torn-write points and torn TDS, old cup still valid, torn slot skipped");
    memset(nor,0xff,sizeof nor);
    h.n=2410;
    for(unsigned k=0;k<CUP_SLOTS;k++){
        h.id=k+1;
        assert(brew_find_free(&flash,h.id,&next) && next==k);
        assert(brew_save(&flash,next,&h,ram));
    }
    assert(!brew_find_free(&flash,241,&next));
    assert(brew_csv(&flash,1,f) && brew_csv(&flash,240,f));
    fclose(f);
    printf("PASS  %u x %u samples, %zu bytes each with reserved header. Slot 241 refused. No automatic erase.\n",
           CUP_SLOTS,(unsigned)h.n,CUP_START+h.n*sizeof(pair_record));
}

static int64_t now;
static int32_t water, out;
static scale_t s;
static brew_log_t logbook;
static int channel;
static bool fault, missing, drop, gap;
static packet_t packet;
static unsigned file_errors;

int64_t esp_timer_get_time(void) {return now;}

void bridge_adc_start(void) {channel=2;}
bool bridge_adc_next(bridge_sample_t *f)
{
    if (channel>=2) return false;
    *f=(bridge_sample_t){.us=now, .channel=channel, .valid=!fault,
                         .code=channel ? 39999+out : 40001+water-out};
    channel++;
    return true;
}
static void conversion(void)
{
    now+=12500;
    channel=0;
    inputs_poll(&s);
}
void link_start(void) {}
void link_send(packet_t p) {(void)p;}
bool link_poll(packet_t *p) {*p=packet; packet.type=0; return p->type!=0;}
void flash_log_init(void) {}
void flash_log_observe(const scale_t *scale,input_pair_t p)
{
    if (drop && p.sample) { gap=true; return; }
    p.gap=gap;
    gap=false;
    brew_event_t e=brew_event(scale,p);
    if (!brew_log_write(&logbook,&e,missing?NULL:&flash)) ++file_errors;
}
static void step(int press)
{
    for (int i=0;i<8;i++) conversion();
    fx_input_t in;
    scale_frame(&s,now,0,.1f,press,&in);
    inputs_sync(&s);
}
static void start(uint32_t seed)
{
    const bridge_cal_t calibration={.grams_per_count={{.01,0},{0,.01}}};
    assert(inputs_init(&calibration));
    water=out=0;
    scale_init(&s,150,seed);
    // Four settling conversions and one interpolation endpoint.
    for (int i=0;i<5;i++) conversion();
    for (int i=0;i<140;i++) step(0);
    for (int i=0;i<6;i++) {water+=100;step(0);}
    assert(s.f.state==FLOW_BREW && s.onset_us==now-568750);
}

static char *row(FILE *fp)
{
    static char line[300];
    if (!fgets(line,sizeof line,fp)) return NULL;
    int commas=0;
    for (char *p=line;*p;p++) commas+=*p==',';
    if (commas!=15) fprintf(stderr,"bad CSV row %s",line);
    assert(commas==15 && strchr(line,'\n'));
    return line;
}
static void check_long_brew(void)
{
    start(42);
    assert(logbook.active && !file_errors);
    for (int i=6;i<60;i++) {water+=100;if (i>=20) out+=50;step(0);}
    for (int i=0;i<2340;i++) step(0);
    assert(s.n==720);
    water-=15000;
    int tail=0;
    while (s.f.state==FLOW_BREW && tail<16) {step(0); ++tail;}
    assert(s.f.state==FLOW_DONE && s.water==6000 && s.out==2000);
    packet=(packet_t){TDS,s.cup-1,1400};
    inputs_poll(&s);
    assert(logbook.active);
    packet=(packet_t){TDS,s.cup,1450};
    inputs_poll(&s);
    assert(!logbook.active && !file_errors);

    FILE *f=open_csv(0x2B);
    assert(f && !strncmp(row(f),"event,us,",9));
    assert(strstr(row(f),",150,80000,40000,"));
    for (int i=0;i<2400+tail;i++) {
        char *r=row(f);
        int64_t us, a, b;
        int filter, server, valid;
        assert(r && sscanf(r,"sample,%"SCNd64",A,%d,%d,%"SCNd64",%"SCNd64",%d",
                           &us,&filter,&server,&a,&b,&valid)==6);
        assert(us==s.onset_us+i*100000 && b==us && a==us && valid);
        if (i==0) assert(filter==40101 && server==39999);
    }
    char *end=row(f);
    int64_t us;
    assert(sscanf(end,"lift,%"SCNd64,&us)==1 && us==s.duo.end_us && us<now-500000);
    assert(strstr(end,",6000,2000,,0,0\n"));
    assert(strstr(row(f),",1450,,0\n") && !row(f));
    fclose(f);
    puts("PASS  flash captures onset, 4 min at 10 Hz, both channel centroids, lift rollback and first valid TDS");
}

int main(void)
{
    assert(!inputs_init(NULL));
    logbook.records=ram;
    memset(nor,0xff,sizeof nor);
    now=500000;

    check_long_brew();
    start(43);
    drop=true; step(0); drop=false;
    fault=true; step(0); fault=false;
    // A remote weight sent during an ADC outage must never revive a reading.
    packet=(packet_t){'W',42,1234};
    inputs_poll(&s);
    assert(!s.online && s.interrupted && s.f.state==FLOW_BREW);
    step(1);step(0);
    assert(s.f.state==FLOW_IDLE && !scale_waiting(&s));
    assert(!logbook.active && !file_errors);
    FILE *f=open_csv(0x2C);
    assert(f);
    int interrupts=0, aborts=0;
    for (char *r; (r=row(f)); ) {
        if (!strncmp(r,"interrupt,",10)) ++interrupts;
        if (!strncmp(r,"abort,",6) && strstr(r,",1,1\n")) ++aborts;
    }
    assert(interrupts==1 && aborts==1);
    fclose(f);
    puts("PASS  flash gap and ADC fault latch interruption, no remote weight or stale TDS");

    start(48);
    step(1);step(0);
    assert(s.f.state==FLOW_DONE && scale_waiting(&s));
    assert(flow_event(&s.f,FLOW_RIGHT_LONG,0));
    inputs_sync(&s);
    assert(!logbook.active && !file_errors);
    f=open_csv(0x31);
    assert(f);
    int manual=0;
    for (char *r; (r=row(f)); )
        if (!strncmp(r,"manual,",7) && strstr(r,",600,0,,0,0\n")) ++manual;
    assert(manual==1);
    fclose(f);
    puts("PASS  healthy manual finish and power-off close without TDS");

    start(44);
    step(2);step(0);
    assert(!logbook.active && !file_errors && s.f.state==FLOW_IDLE);
    f=open_csv(0x2D);
    assert(f);
    int aborted=0;
    for (char *r; (r=row(f)); ) if (!strncmp(r,"abort,",6)) ++aborted;
    assert(aborted==1);
    fclose(f);
    missing=true;
    start(45);
    assert(!logbook.active && file_errors==1);
    missing=false;
    start(42);
    assert(!logbook.active && file_errors==2);
    f=open_csv(0x2B);
    assert(f && !strncmp(row(f),"event,us,",9));
    fclose(f);
    puts("PASS  correction aborts, absent storage leaves scale usable, duplicate cup never truncates existing CSV");

    start(46);
    assert(logbook.active);
    fail_at=writes+1;
    step(2);step(0);
    assert(!logbook.active && file_errors==3 && s.f.state==FLOW_IDLE);
    fail_at=-1;
    start(47);
    assert(logbook.active);
    assert(flow_event(&s.f,FLOW_RIGHT_LONG,0));
    inputs_sync(&s);
    assert(!logbook.active && file_errors==3);
    puts("PASS  failed commit leaves scale usable, next cup can log again");
    FILE *wire=fopen("usb.txt","w");
    assert(wire && brew_command(&flash,"LIST",wire) && brew_command(&flash,"GET 0000002B",wire));
    fclose(wire);
    archive_checks();
}
