// SPDX-License-Identifier: Apache-2.0
// Runs the production display loop, wire decoder, and NVS adapter on the host.
// Only the RTOS, hardware and NVS backend are substitutes. No device IO.
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "freertos/queue.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "nvs_flash.h"
#include "dose_store.h"
#include "fx_main.c"
#ifdef CONFIG_FLOAT_C6_POWER
#include "driver/gpio.h"
static sem_t can_commit;
static bool stopped;
#endif
static int video, use_adc, fail_commit;
static uint32_t frame;
static uint8_t framebuffer[2][240*960*3];
static int green, pink, stages, writes;
static uint16_t store, staged;
static uint32_t arm;
static int64_t us(void) {return 1000000+(int64_t)frame*1000000/60;}
int64_t esp_timer_get_time(void) {return us();}
void sim_log(char level,const char *tag,const char *fmt,...) {
    if (level=='E' && !fail_commit) {
        fprintf(stderr,"unexpected %s error: %s\n",tag,fmt); abort();
    }
}
static void done(void) {
    uint16_t stored;
    assert(dose_load(&stored)==ESP_OK);
    assert(writes==1 && stored==(fail_commit ? 150 : 182));
    assert(stages==31);
#ifdef CONFIG_FLOAT_C6_POWER
    assert(stopped && frame>1665 && !scale.f.writing_dg && !green && !pink);
    puts("PASS  board main loop: wake touch ignored, power held through long press and pending NVS commit");
#else
    assert(fail_commit ? (!green && pink>40) : (green>40 && !pink));
    if (!video) printf("PASS  board main loop: %s, NVS %s, readback %u dg, %d green and %d pink frames, idle/brew/result/TDS/off\n",
                     use_adc?"ADC queue":"serial",fail_commit?"failure":"commit",stored,green,pink);
#endif
    exit(0);
}
#ifdef CONFIG_FLOAT_C6_POWER
esp_err_t gpio_config(const gpio_config_t *cfg) {
    assert(cfg->mode==GPIO_MODE_OUTPUT && cfg->pin_bit_mask==(1ULL<<CONFIG_FLOAT_OFF_OK));
    return ESP_OK;
}
esp_err_t gpio_set_level(int pin,int high) {
    assert(pin==CONFIG_FLOAT_OFF_OK);
    if (high) done();
    assert(!frame);
    return ESP_OK;
}
#endif
esp_err_t nvs_flash_init(void) {return ESP_OK;}
esp_err_t nvs_open(const char *space,int mode,nvs_handle_t *h) {
    assert(!strcmp(space,"float_scale")); *h=mode;
    return ESP_OK;
}
esp_err_t nvs_get_u16(nvs_handle_t h,const char *key,uint16_t *v) {
    assert(h==NVS_READONLY && !strcmp(key,"dose_dg_v1"));
    *v=store;
    return store ? ESP_OK : ESP_ERR_NVS_NOT_FOUND;
}
esp_err_t nvs_set_u16(nvs_handle_t h,const char *key,uint16_t v) {
    assert(h==NVS_READWRITE && !strcmp(key,"dose_dg_v1"));
    staged=v;
    return ESP_OK;
}
esp_err_t nvs_commit(nvs_handle_t h) {
    assert(h==NVS_READWRITE);
#ifdef CONFIG_FLOAT_C6_POWER
    // Keep the real dose writer outstanding until after the finger is up.
    assert(!sem_wait(&can_commit));
#endif
    writes++;
    if (fail_commit) return 99;
    store=staged;
    return ESP_OK;
}
void nvs_close(nvs_handle_t h) {(void)h;}

sem_t jobs;
struct Queue {pthread_mutex_t lock; sem_t items,slots; unsigned size,n,head,tail; char data[];};
QueueHandle_t xQueueCreate(unsigned n,unsigned size) {
    struct Queue *q=calloc(1,sizeof(*q)+n*size);
    q->size=size; q->n=n;
    pthread_mutex_init(&q->lock,NULL);
    sem_init(&q->slots,0,n); sem_init(&q->items,0,0);
    return q;
}
int xQueueSend(QueueHandle_t q,const void *v,int wait) {
    if (wait ? sem_wait(&q->slots) : sem_trywait(&q->slots)) return 0;
    pthread_mutex_lock(&q->lock);
    memcpy(q->data+(q->tail++%q->n)*q->size,v,q->size);
    pthread_mutex_unlock(&q->lock);
    sem_post(&q->items);
    return 1;
}
int xQueueReceive(QueueHandle_t q,void *v,int wait) {
    if (wait ? sem_wait(&q->items) : sem_trywait(&q->items)) return 0;
    pthread_mutex_lock(&q->lock);
    memcpy(v,q->data+(q->head++%q->n)*q->size,q->size);
    pthread_mutex_unlock(&q->lock);
    sem_post(&q->slots);
    return 1;
}
SemaphoreHandle_t xSemaphoreCreateBinary(void) {
    static sem_t sem;
    sem_init(&sem,0,0);
    return &sem;
}
typedef void (*task_t)(void *);
static void *launch(void *arg) {
    task_t fn=*(task_t *)arg;
    free(arg);
    fn(NULL);
    return NULL;
}
int xTaskCreatePinnedToCore(task_t f,const char *name,unsigned size,void *arg,unsigned prio,TaskHandle_t *out,int core) {
    (void)name; (void)size; (void)arg; (void)prio;
    if (core==0) f(NULL);
    pthread_t t;
    task_t *fn=malloc(sizeof(*fn));
    *fn=f;
    assert(!pthread_create(&t,NULL,launch,fn));
    if (out) *out=t;
    return 1;
}

// 60 Hz panel model, right taps, one measured cup, then next cup and long power press.
esp_err_t gt9886_start(void) {return ESP_OK;}
uint32_t gt9886_errors(void) {return 0;}
static bool during(int a,int b) {return (int)frame>=a && (int)frame<b;}
bool gt9886_touched(uint16_t *x,uint16_t *y) {
    (void)x;
#ifdef CONFIG_FLOAT_C6_POWER
    if (during(0,32)) {*y=180;return true;} // would start the stopwatch
    if (frame==32) assert(!scale.f.press);
#endif
    if (during(105,112) || during(159,166) || during(1510,1645)) {*y=740;return true;}
    if (during(1390,1450)) {*y=180;return true;}
    return false;
}
esp_err_t p4_link_panel_start(esp_lcd_panel_handle_t *h,uint8_t **fb) {
    *h=framebuffer; *fb=framebuffer[1]; return ESP_OK;
}
esp_err_t p4_link_panel_stop(void) {
#ifdef CONFIG_FLOAT_C6_POWER
    assert(scale.f.state==FLOW_OFF && frame>1665 && !scale.f.writing_dg);
    stopped=true;
#endif
    return ESP_OK;
}
uint32_t p4_link_panel_frame_count(void) {return frame;}
uint32_t p4_link_panel_te_count(void) {return frame;}
uint32_t p4_link_panel_frame_ns(void) {return 16666667;}
uint32_t p4_link_panel_host_flags(void) {return 0;}
uint8_t *p4_link_panel_back_buffer(void) {return framebuffer[frame%2];}

static uint8_t data[2*PACKET_BYTES];
static int written,read_pos;
static void queue_packet(packet_t p) {
    assert(written+PACKET_BYTES<=(int)sizeof data);
    wire_encode(data+written,p);
    written+=PACKET_BYTES;
}
int esp_rom_output_rx_one_char(uint8_t *c) {
    if (read_pos==written) return 1;
    *c=data[read_pos++]; return 0;
}
int esp_rom_output_tx_one_char(uint8_t c) {
    static decoder_t decoder;
    packet_t p;
    if (wire_push(&decoder,c,&p)) {assert(p.type==ARM);arm=p.id;}
    return 0;
}
static int range(int v,int hi) {return v<=0 ? 0 : v>hi ? hi : v;}
static void inject(void) {
    assert(written==read_pos);
    read_pos=written=0;
    if (frame%6==0) {
        int ds=(int)frame/6;
        int grounds=ds<8 ? 0 : 1820;
        int water=range(ds-50,85)*300;
        int drink=range(ds-60,84)*250;
        int filter=grounds+water-drink-(ds>=160 ? 19000 : 0);
        if (ds>=225) filter=drink=0;
        if (use_adc) assert(inputs_pair(us(),filter,drink,true));
        else queue_packet((packet_t){PAIR_FILTER,ds+1,filter,drink});
    }
    if (frame==1190) {
        assert(arm);
        queue_packet((packet_t){TDS,arm,1450,0});
    }
}
esp_err_t p4_link_panel_present(void) {
    uint8_t *fb=p4_link_panel_back_buffer();
    unsigned g=0,p=0;
    static uint8_t rgb[FX_H][FX_W][3];
    if (video || frame<300 || frame>=1640) {
        for (int x=0;x<FX_W;x++) for (int y=0;y<FX_H;y++) {
            const uint8_t *a=fx_column(fb,x)+(FX_H-1-y)*3;
            if (x>450 && x<510 && y>40 && y<100) {
                g+=(a[1]>160 && a[1]>a[2]+60 && a[1]>a[0]+45);
                p+=(a[2]>160 && a[2]>a[1]+60 && a[2]>a[0]+45);
            }
            if (video) for (int k=0;k<3;k++) rgb[y][x][k]=a[2-k];
            if (frame>=1640) assert(!(a[0]|a[1]|a[2]));
        }
        if (frame<300) {green+=g>20; pink+=p>20;}
        if (video) assert(fwrite(rgb,1,sizeof rgb,stdout)==sizeof rgb);
    }
    stages|=1<<(scale.f.state==FLOW_DONE && scale.f.tds>0 ? 4 : scale.f.state);
    if (frame==1330) {
        assert(scale.f.state==FLOW_DONE && scale.f.tds==1.45f);
        assert(scale.water==25500 && scale.out==21000 && scale.f.dose==18.2f);
    }
#ifdef CONFIG_FLOAT_C6_POWER
    if (frame==1665) {
        assert(scale.f.state==FLOW_OFF && scale.f.writing_dg==182 && !stopped);
        sem_post(&can_commit);
    }
    ++frame;
    assert(frame<1900);
#else
    if (++frame==1680) done();
#endif
    inject();
    return ESP_OK;
}
int main(int argc,char **argv) {
    video=argc>1 && !strcmp(argv[1],"video");
    fail_commit=argc>1 && !strcmp(argv[1],"fail");
    use_adc=fail_commit;
    sem_init(&jobs,0,0);
#ifdef CONFIG_FLOAT_C6_POWER
    sem_init(&can_commit,0,0);
#endif
    uint16_t v;
    assert(dose_load(&v)==ESP_OK && !v);
    store=401;
    assert(dose_load(&v)==ESP_OK && !v && dose_store(49)==ESP_ERR_INVALID_ARG);
    store=150;
    if (!use_adc) inject();
    app_main();
    return 1;
}
