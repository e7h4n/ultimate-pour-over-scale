// SPDX-License-Identifier: Apache-2.0
// Real scan task and renderer, with a host I2C fixture and zlib in place of ROM.
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <zlib.h>
#include "../../pcb/A5-R3/Firmware/f33_pins.h"
#include "fx.h"
#define ESP_OK 0
#define ESP_ERROR_CHECK(x) assert((x)==ESP_OK)
#define ESP_LOGI(tag,fmt,...) ((void)sizeof(printf(fmt, ##__VA_ARGS__)))
#define ESP_LOGW(...) ((void)0)
#define ESP_LOGE(...) ((void)0)
#define GPIO_MODE_INPUT 1
#define GPIO_MODE_OUTPUT 2
#define MALLOC_CAP_SPIRAM 1
#define MALLOC_CAP_8BIT 2
#define I2C_ADDR_BIT_LEN_7 7
#define I2C_CLK_SRC_DEFAULT 0
#define pdPASS 1
#define pdMS_TO_TICKS(ms) (ms)
#define TINFL_FLAG_PARSE_ZLIB_HEADER 1
#define TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF 2
#define TINFL_STATUS_DONE 0
typedef int tinfl_decompressor,tinfl_status;
typedef void *TaskHandle_t;
typedef void *i2c_master_bus_handle_t,*i2c_master_dev_handle_t;
typedef struct{uint64_t pin_bit_mask;int mode;}gpio_config_t;
typedef struct{int i2c_port,sda_io_num,scl_io_num,clk_source,glitch_ignore_cnt;}i2c_master_bus_config_t;
typedef struct{int dev_addr_length,device_address,scl_speed_hz;}i2c_device_config_t;
static bool power,ven,attached,has_bus,notified,excited;
static unsigned sensor_cfg,turns,syscode=13767; // 3.700 V
static char sense;
static int aux_fault;
static uint8_t record[16]={3,13};
static unsigned slot,worker_calls,fail,delay,dirty;
static int64_t us;
static void (*run_task)(void *);
void fx_reader_dirty(void){dirty++;}
static int64_t esp_timer_get_time(void){return us;}
static void vTaskDelay(unsigned ms){us+=1000*ms;}
static void *heap_caps_malloc(size_t n,int caps){(void)caps;return malloc(n);}
static void tinfl_init(int *s){*s=1;}
static int tinfl_decompress(int *s,const void *src,size_t *n,void *dest,void *out,size_t *cap,int flags){
    assert(*s==1 && dest==out && flags==3 && !power && !ven);
    return uncompress2(out,cap,src,n);
}
static int gpio_config(const gpio_config_t *g){assert(g->pin_bit_mask);return 0;}
static int gpio_set_level(int pin,int level){
    if(pin==23){excited=level;return 0;}
    if(pin==21){
        if(level)turns++;
        if(!level)assert(!ven && !has_bus && !attached);
        power=level;
    }else {assert(pin==27);if(level)assert(power&&has_bus&&attached);ven=level;}
    return 0;
}
static int gpio_get_level(int pin){
    assert(pin==26 && power && ven);delay++;return !(fail==3 && slot==5);
}
static int i2c_new_master_bus(const i2c_master_bus_config_t *x,void **bus){
    assert(power && !ven && x->scl_io_num==32 && x->sda_io_num==31);
    if(fail==1)return 1;
    has_bus=true;*bus=&has_bus;return 0;
}
static int i2c_master_bus_add_device(void *h,const i2c_device_config_t *c,void **d){
    if (h==&sense) {
        assert(c->device_address==0x48 && c->scl_speed_hz==100000);*d=h;return 0;
    }
    assert(h==&has_bus && c->device_address==0x28 && c->scl_speed_hz==100000);
    if(fail==2)return 1;
    attached=true;*d=&attached;return 0;
}
static int i2c_master_bus_rm_device(void *dev){assert(dev==&attached && !ven);attached=false;return 0;}
static int i2c_del_master_bus(void *bus){assert(bus==&has_bus && !attached);has_bus=false;return 0;}
static int i2c_master_transmit(void *dev,const unsigned char *ptr,size_t n,int limit){
    if (dev==&sense) {
        assert(!power && n==3 && ptr[0]==1);
        sensor_cfg=ptr[1]*256+ptr[2];
        assert(sensor_cfg==0xc3a3 || sensor_cfg==0xd3a3 || sensor_cfg==0xe5a3);
        assert(excited==(sensor_cfg!=0xe5a3));
        return aux_fault==1;
    }
    assert(power && ven && dev==&attached && n==3u+ptr[2] && limit>0);return fail==4;
}
static int i2c_master_receive(void *dev,unsigned char *ptr,size_t n,int limit){
    static const uint8_t response[][20]={
        {0x40,0,1,0},{0x60,0,5,2,0,0x20,4,0},{0x40,1,1,0},
        {0x41,0,1,0},{0x41,3,1,0},{0x61,5,7,1,1,2,0,0xff,1,0},
        {0x60,6,3,1,0,1},{0,0,17}
    };
    assert(ven && dev==&attached && limit>0 && slot<8);
    if(fail==5)return 1;
    static bool body;
    assert(n==(body?response[slot][2]:3));
    memcpy(ptr,response[slot]+(body?3:0),n);
    if(body && slot==7)memcpy(ptr,record,16);
    if(body)slot++;
    body=!body;
    return 0;
}
static int xTaskCreate(void(*fn)(void*),const char *s,int n,void *ctx,int p,TaskHandle_t *slotp){
    (void)s;(void)n;(void)ctx;(void)p;run_task=fn;*slotp=&run_task;return pdPASS;
}
static void xTaskNotifyGive(TaskHandle_t worker){assert(worker && !notified);notified=true;}
#define ulTaskNotifyTake(x,y) do { if(worker_calls++)return;assert(notified);notified=false; }while(0)
static int i2c_master_transmit_receive(void *dev,const uint8_t *p,size_t n,uint8_t *out,size_t m,int limit){
    assert(dev==&sense && n==1 && m==2 && limit==20 && !power && p[0]<2);
    unsigned v=sensor_cfg;
    if (p[0]==0) v=sensor_cfg==0xc3a3?13200:sensor_cfg==0xd3a3?26400:syscode;
    else if (aux_fault==2) v&=0x7fff;
    else if (aux_fault==3) v^=0x1000;
    out[0]=(uint8_t)(v>>8);out[1]=(uint8_t)v;
    return aux_fault==4;
}
#include "../scale/main/r3_aux.c"
#include "../scale/main/nfc_reader.c"
static void trigger(void){
    assert(reader_idle() && !power);
    assert(reader_touch(true,FX_W/2,true));
    reader_update(false);assert(!notified);
    reader_touch(false,0,false);
    reader_update(false);assert(!notified);
    us+=80000;reader_update(true);assert(notified && !reader_idle());
    slot=worker_calls=delay=0;
}
static void run(void){
    run_task(NULL);
    assert(!power && !ven && !attached && !has_bus);
}
int main(int argc,char **argv){
    assert(argc==2);
    reader_init();
    assert(r3_sys_mv()==-1);
    r3_aux_start(&sense);
    assert(!excited && r3_sys_mv()==3700);
    for(aux_fault=1;aux_fault<=4;aux_fault++){
        trigger();run();assert(!turns && state==INVALID);reader_update(false);
    }
    aux_fault=0;
    const unsigned invalid[]={0,11907,12835,17600,32767,0xffff};
    for(unsigned j=0;j<sizeof(invalid)/sizeof(*invalid);j++) {
        syscode=invalid[j];
        trigger();run();assert(!turns && state==INVALID);reader_update(false);
    }
    syscode=13767;
    puts("ADS1115 mock: correct single-shot registers for J6 and SYS. T_EX released. 4 I2C/ADC faults and 6 invalid or low/high readings kept boost off.");
    const size_t n=FX_LINE_BYTES*FX_W;
    unsigned char *fb=malloc(n);
    uint32_t sums[73]={0};
    for(int i=1;i<=73;i++){
        char file[2048];snprintf(file,sizeof file,"%s/F35-%02d.ndef",argv[1],i);
        FILE *f=fopen(file,"rb");assert(f && fread(record+2,1,13,f)==13);
        record[15]=0xfe;fclose(f);
        trigger();run();assert(state==READY && slot==8);
        memset(fb,0x55,n);reader_update(true);reader_overlay(fb);
        for(int x=0;x<FX_W;x++)for(int j=0;j<72;j++){
            assert(fb[FX_LINE_BYTES*x+j]==0x55);
            assert(fb[FX_LINE_BYTES*(x+1)-1-j]==0x55);
        }
        sums[i-1]=(uint32_t)crc32(0,fb,n);
        for(int j=0;j<i-1;j++)assert(sums[j]!=sums[i-1]);
        us+=5000001;reader_update(true);assert(reader_idle());
    }
    for(fail=1;fail<=5;fail++){
        trigger();run();assert(state==INVALID);reader_update(false);assert(reader_idle());
    }
    fail=0;trigger();reader_update(false);run();assert(reader_idle());
    assert(!reader_touch(true,FX_W/2,false));reader_touch(false,0,false);
    reader_update(false);assert(!notified && dirty==73);
    free(fb);free(picture);free(inflate_state);
    puts("Reader task with mocked GPIO/I2C and host zlib: 73 distinct visible frames, 24-pixel borders intact, reader off before decode. 5 failure paths and cancellation released VEN and power.");
}
