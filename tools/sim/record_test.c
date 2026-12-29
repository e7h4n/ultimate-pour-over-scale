// SPDX-License-Identifier: Apache-2.0
// Drive the real ADC pairing, input pipeline, scale and CSV writer with
// synthetic DRDY latches and a temporary POSIX directory in place of FAT.
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#include <inttypes.h>
#include <string.h>
#include "adc_capture.h"
#include "tf_card.h"
#include "freertos/queue.h"
#include "link.h"

static int64_t edges[2], now;
static int32_t water, out;
static scale_t s;
static brew_log_t logbook;
static input_pair_t queued;
static bool full, race, fault, missing;
static packet_t packet;
static unsigned file_errors;

int64_t esp_timer_get_time(void) {return now;}
esp_err_t adc_capture_times(int64_t us[2]) {memcpy(us,edges,sizeof edges); return ESP_OK;}
static bool read_adc(void *ctx, int32_t *a, int32_t *b)
{
    (void)ctx;
    *a=40001+water-out;
    *b=39999+out;
    if (race) edges[0]++;
    return !fault;
}

QueueHandle_t xQueueCreate(unsigned n,unsigned size)
{
    assert(n && size==sizeof queued);
    return (QueueHandle_t)&queued;
}
int xQueueSend(QueueHandle_t q,const void *p,int wait)
{
    assert(q && !wait);
    if (full) return 0;
    queued=*(const input_pair_t *)p;
    full=true;
    return 1;
}
int xQueueReceive(QueueHandle_t q,void *p,int wait)
{
    assert(q && !wait);
    if (!full) return 0;
    *(input_pair_t *)p=queued;
    full=false;
    return 1;
}
void link_start(void) {}
void link_send(packet_t p) {(void)p;}
bool link_poll(packet_t *p) {*p=packet; packet.type=0; return p->type!=0;}
void tf_card_init(void) {}
void tf_card_observe(const scale_t *scale,input_pair_t p)
{
    brew_event_t e=brew_event(scale,p);
    if (!brew_log_write(&logbook,&e,missing?NULL:".")) ++file_errors;
}
static void step(int press)
{
    now+=100000;
    edges[0]=now-45000;
    edges[1]=now-44950;
    assert(adc_capture_sample(read_adc,NULL)==(fault?ESP_ERR_INVALID_RESPONSE:ESP_OK));
    inputs_poll(&s);
    fx_input_t in;
    scale_frame(&s,now,0,.1f,press,&in);
    inputs_sync(&s);
}
static void start(uint32_t seed)
{
    water=out=0;
    scale_init(&s,150,seed);
    for (int i=0;i<140;i++) step(0);
    for (int i=0;i<6;i++) {water+=100;step(0);}
    assert(s.f.state==FLOW_BREW && s.onset_us==now-544950);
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
    assert(logbook.file && !file_errors);
    for (int i=6;i<60;i++) {water+=100;if (i>=20) out+=50;step(0);}
    for (int i=0;i<1850;i++) step(0);
    assert(s.n==720);
    water-=15000;
    int tail=0;
    while (s.f.state==FLOW_BREW && tail<16) {step(0); ++tail;}
    assert(s.f.state==FLOW_DONE && s.water==6000 && s.out==2000);
    packet=(packet_t){TDS,s.cup-1,1400,0};
    inputs_poll(&s);
    assert(logbook.file);
    packet=(packet_t){TDS,s.cup,1450,0};
    inputs_poll(&s);
    assert(!logbook.file && !file_errors);

    FILE *f=fopen("0000002B.CSV","r");
    assert(f && !strncmp(row(f),"event,us,",9));
    assert(strstr(row(f),",150,80000,40000,"));
    for (int i=0;i<1910+tail;i++) {
        char *r=row(f);
        int64_t us, a, b;
        int filter, server, valid;
        assert(r && sscanf(r,"sample,%"SCNd64",E,%d,%d,%"SCNd64",%"SCNd64",%d",
                           &us,&filter,&server,&a,&b,&valid)==6);
        assert(us==s.onset_us+i*100000 && b==us && a==us-50 && valid);
        if (i==0) assert(filter==40101 && server==39999);
    }
    char *end=row(f);
    int64_t us;
    assert(sscanf(end,"lift,%"SCNd64,&us)==1 && us==s.duo.end_us && us<now-500000);
    assert(strstr(end,",6000,2000,,0,0\n"));
    assert(strstr(row(f),",1450,,0\n") && !row(f));
    fclose(f);
    puts("PASS  TF captures onset, >3 min at 10 Hz, both edges, lift rollback and first valid TDS");
}

int main(void)
{
    inputs_init();
    assert(adc_capture_sample(read_adc,NULL)==ESP_ERR_NOT_FOUND);
    edges[0]=100000;
    assert(adc_capture_sample(read_adc,NULL)==ESP_ERR_NOT_FOUND);
    edges[1]=102001;
    assert(adc_capture_sample(read_adc,NULL)==ESP_ERR_INVALID_RESPONSE && !queued.valid);
    full=false;
    edges[0]=edges[1]=200000;
    race=true;
    assert(adc_capture_sample(read_adc,NULL)==ESP_ERR_INVALID_RESPONSE && !queued.valid);
    race=false;
    edges[0]=edges[1]=300000;
    assert(adc_capture_sample(read_adc,NULL)==ESP_ERR_NO_MEM);
    full=false;
    assert(adc_capture_sample(read_adc,NULL)==ESP_ERR_NOT_FOUND);
    edges[0]=400000;edges[1]=402000;
    assert(adc_capture_sample(read_adc,NULL)==ESP_OK && queued.valid && queued.gap && queued.us==402000);
    full=false;
    now=500000;
    puts("PASS  ETM invalidates mixed conversions and excess skew, rejects duplicates and reports queue loss");

    check_long_brew();
    start(43);
    assert(inputs_pair(now+1,40500,40000,true));
    assert(!inputs_pair(now+2,40500,40000,true));
    inputs_poll(&s);
    fault=true;step(0);fault=false;
    step(1);step(0);
    assert(s.interrupted && s.f.state==FLOW_DONE);
    assert(flow_event(&s.f,FLOW_RIGHT_LONG,0));
    inputs_sync(&s);
    assert(!logbook.file && !file_errors);
    FILE *f=fopen("0000002C.CSV","r");
    assert(f);
    int interrupts=0, manual=0;
    for (char *r; (r=row(f)); ) {
        if (!strncmp(r,"interrupt,",10)) ++interrupts;
        if (!strncmp(r,"manual,",7) && strstr(r,",500,0,,1,1\n")) ++manual;
    }
    assert(interrupts==1 && manual==1);
    fclose(f);
    puts("PASS  queue loss and bad ADC recorded, manual end and power-off close without TDS");

    start(44);
    step(2);step(0);
    assert(!logbook.file && !file_errors && s.f.state==FLOW_IDLE);
    f=fopen("0000002D.CSV","r");
    assert(f);
    int aborted=0;
    for (char *r; (r=row(f)); ) if (!strncmp(r,"abort,",6)) ++aborted;
    assert(aborted==1);
    fclose(f);
    missing=true;
    start(45);
    assert(!logbook.file && file_errors==1);
    missing=false;
    start(42);
    assert(!logbook.file && file_errors==2);
    f=fopen("0000002B.CSV","r");
    assert(f && !strncmp(row(f),"event,us,",9));
    fclose(f);
    puts("PASS  correction aborts, absent card leaves scale usable, duplicate cup never truncates existing CSV");

    start(46);
    int fd=open("/dev/full",O_WRONLY);
    assert(logbook.file && fd>=0 && dup2(fd,fileno(logbook.file))>=0);
    close(fd);
    for(int i=0;i<15;i++) step(0);
    assert(!logbook.file && file_errors==3 && s.f.state==FLOW_BREW);
    start(47);
    assert(logbook.file);
    assert(flow_event(&s.f,FLOW_RIGHT_LONG,0));
    inputs_sync(&s);
    assert(!logbook.file && file_errors==3);
    puts("PASS  failed sync stops the file, weighing continues, next cup can log again");
}
