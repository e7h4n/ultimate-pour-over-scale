// SPDX-License-Identifier: Apache-2.0
#include "inputs.h"
#include "link.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "sdkconfig.h"
#ifdef CONFIG_FLOAT_UART1
#include "board_pins.h"
#endif
#ifdef CONFIG_FLOAT_ADC_ETM
#include "adc_capture.h"
#endif
#ifdef CONFIG_FLOAT_TF_LOG
#include "tf_card.h"
#endif

static QueueHandle_t pairs;
static bool onboard, have_seq;
static uint32_t last_seq, active;
static int64_t last_rx, sent;

void inputs_init(void)
{
    pairs=xQueueCreate(8,sizeof(input_pair_t));
    configASSERT(pairs);
    link_start();
#ifdef CONFIG_FLOAT_ADC_ETM
    ESP_ERROR_CHECK_WITHOUT_ABORT(adc_capture_init());
#endif
#ifdef CONFIG_FLOAT_TF_LOG
    tf_card_init();
#endif
}

static bool submit(input_pair_t p)
{
    static bool gap; // single board ADC producer
    p.gap = gap;
    gap = !pairs || xQueueSend(pairs,&p,0)!=pdTRUE;
    return !gap;
}

bool inputs_pair(int64_t us, int32_t filter_cg, int32_t server_cg, bool valid)
{
    return submit((input_pair_t){.us=us,.a=filter_cg,.b=server_cg,.source='A',.valid=valid});
}

bool inputs_captured_pair(int64_t filter_us, int64_t server_us, int32_t filter_cg,
                          int32_t server_cg, bool valid)
{
    return submit((input_pair_t){
        .us=filter_us>server_us ? filter_us : server_us, .filter_us=filter_us, .server_us=server_us,
        .a=filter_cg,.b=server_cg,.source='E',.valid=valid});
}

static void apply(scale_t *s, input_pair_t p)
{
    p.valid=scale_sample(s,p.us,p.a,p.b,p.source==PAIR_TOTAL,p.valid);
#ifdef CONFIG_FLOAT_TF_LOG
    tf_card_observe(s,p);
#endif
}

void inputs_poll(scale_t *s)
{
    input_pair_t v;
    for (int i=0; i<8 && xQueueReceive(pairs,&v,0); ++i) {
        if (!onboard && have_seq) apply(s,(input_pair_t){.us=v.us-1,.source=PAIR_ERROR});
        onboard=true; // a board ADC stream always owns the pair until reboot
        apply(s,v);
    }
    packet_t p;
    for (int i=0; i<8 && link_poll(&p); ++i) {
        if (p.type==TDS) {
            if (!scale_tds(s,p)) continue;
#ifdef CONFIG_FLOAT_TF_LOG
            tf_card_observe(s,(input_pair_t){.us=esp_timer_get_time()});
#endif
        } else if (!onboard && (p.type==PAIR_TOTAL || p.type==PAIR_FILTER || p.type==PAIR_ERROR)) {
            int64_t now=esp_timer_get_time();
            if (have_seq && now-last_rx<SCALE_MAX_AGE_US && (int32_t)(p.id-last_seq)<=0) continue;
            bool gap=have_seq && p.id-last_seq!=1;
            last_rx=now;
            last_seq=p.id;
            have_seq=true;
            apply(s,(input_pair_t){.us=now,.a=p.a,.b=p.b,.source=p.type,.valid=p.type!=PAIR_ERROR,.gap=gap});
        }
    }
}
void inputs_sync(const scale_t *s)
{
    uint32_t id=scale_waiting(s);
    int64_t now=esp_timer_get_time();
#ifdef CONFIG_FLOAT_DRDY_TRACE
    // The RAM build's nano printf does not support 64-bit integers.
    static int64_t trace_us;
    if (now-trace_us >= 1000000) {
        int64_t us[2];
        trace_us=now;
        if (adc_capture_times(us)==ESP_OK)
            ESP_LOGI("drdy","filter=%lu server=%lu delta=%ld us",
                     (unsigned long)us[0],(unsigned long)us[1],(long)(us[0]-us[1]));
    }
#endif
#ifdef CONFIG_FLOAT_TF_LOG
    tf_card_observe(s,(input_pair_t){.us=now});
#endif
    if (id!=active || (id && now-sent>=1000000)) {
        active=id;
        sent=now;
        link_send((packet_t){ARM,id,0,0});
    }
}
