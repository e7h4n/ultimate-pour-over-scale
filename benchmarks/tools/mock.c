// SPDX-License-Identifier: Apache-2.0
// No device I/O. Clock, panel and inputs are fakes, drawing and scale code are real.
#include <stdio.h>
#include <zlib.h>
#include <string.h>
#include "freertos/queue.h"
#include "freertos/task.h"
#define pdMS_TO_TICKS(n) (n)
#define vTaskDelay(t) ((void)(t))
#undef vTaskDelete
#define vTaskDelete(t) exit(0)
#include "fx_main.c"

static uint8_t fb[2][2][FX_LINE_BYTES*FX_W];
static unsigned frames, pictures, mhz, last, rounds;
enum { PER_TRIAL = 13 + (6335+TARGET_STRIDE-1)/TARGET_STRIDE };
bool p4_link_panel_wait_frame(uint32_t ms) {
    assert(ms==100);
    frames++;
    return true;
}
static int active;
static const char *fault;
static bool mode(const char *test) {return !strcmp(fault,test);}

unsigned psram_mhz(void) {return mode("memory") ? 20 : CONFIG_SPIRAM_SPEED;}
int64_t esp_timer_get_time(void) {return 1000000+((int64_t)frames*16576300)/1000;}
esp_err_t gt9886_start(void) {return ESP_OK;}
uint32_t gt9886_errors(void) {return 0;}
bool gt9886_touched(uint16_t *x,uint16_t *y) {
    (void)x; (void)y; return mode("contact") && pictures==300;
}
esp_err_t p4_link_panel_start(esp_lcd_panel_handle_t *h,uint8_t **f) {
    assert(!active); active=1; *h=fb[rounds]; *f=fb[rounds][1]; return ESP_OK;
}
esp_err_t p4_link_panel_stop(void) {
    assert(active); active=0; rounds++;
    if (mode("match")) assert(pictures==rounds*PER_TRIAL);
    if (mode("stop")) assert(rounds==1 && pictures==16);
    return ESP_OK;
}
esp_err_t p4_link_panel_present(void) {
    assert(active);
    if (mode("match") || mode("pixels")) {
        static uint64_t sums[6400];
        unsigned n=pictures%PER_TRIAL;
        const uint8_t *p=fb[rounds][pictures%2];
        uint64_t sum=crc32(0,p,FX_LINE_BYTES*FX_W);
        if (!rounds && mode("pixels") && n>=13)
            printf("PICTURE %u %08x\n",n-13,(unsigned)sum);
        if (!rounds) sums[n]=sum;
        else if (sum!=sums[n]) {fprintf(stderr,"frame %u differs\n",n); abort();}
    }
    frames+=1+(mode("miss") && pictures==1500);
    if (mode("stall") && pictures==1500) frames+=12;
    pictures++;
    return ESP_OK;
}
uint32_t p4_link_panel_frame_count(void) {return frames;}
uint32_t p4_link_panel_te_count(void) {return frames+(mode("te") && pictures>=50 ? 5 : 0);}
uint32_t p4_link_panel_frame_ns(void) {return 16576300;}
uint32_t p4_link_panel_host_flags(void) {return mode("dsi") && pictures>1300 ? 1u<<19 : 0;}
uint8_t *p4_link_panel_back_buffer(void) {return fb[rounds][pictures%2];}
int esp_rom_output_rx_one_char(uint8_t *c) {
    if (mode("stop") && pictures==16 && !last) {last=1; *c='!'; return 0;}
    return 1;
}
int esp_rom_output_tx_one_char(uint8_t c) {(void)c; return 0;}
esp_err_t esp_pm_configure(const esp_pm_config_t *cfg) {
    assert(!active && !cfg->light_sleep_enable && cfg->min_freq_mhz==cfg->max_freq_mhz);
    assert((unsigned)cfg->min_freq_mhz==levels[rounds]);
    mhz=cfg->min_freq_mhz;
    return ESP_OK;
}
void rtc_clk_cpu_freq_get_config(rtc_cpu_freq_config_t *c) {
    c->freq_mhz=mode("clock") ? 40 : mhz;
}

int main(int argc,char **argv) {
    fault=argc>1 ? argv[1] : "";
    printf("HOST SIMULATION ONLY. Synthetic clock, all timing and power values invalid.\n");
    stats_t s={0};
    for (int i=0;i<99;i++) record_frame(&s,14430,15500,TARGET_STRIDE);
    record_frame(&s,33000,35000,TARGET_STRIDE+2);
    assert(s.slow==1 && s.missed==2 && s.worst_stride==TARGET_STRIDE+2 && p99(s.draw,s.frames,s.max_draw)==14500);
    record_frame(&s,14701,16700,1);
    assert(p99(s.draw,s.frames,s.max_draw)==14800);
    record_frame(&s,67000,77000,4); record_frame(&s,66000,76000,3);
    assert(p99(s.draw,s.frames,s.max_draw)==67000);
    sem_init(&jobs,0,0);
    app_main();
    return 1;
}
