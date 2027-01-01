// SPDX-License-Identifier: Apache-2.0
#include "inputs.h"
#include "bridge_adc.h"
#include "link.h"
#include "esp_timer.h"
#include "sdkconfig.h"
#ifdef CONFIG_FLOAT_FLASH_LOG
#include "flash_log.h"
#endif

static bridge_t bridge;
static uint32_t active;
static int64_t sent;

bool inputs_init(const bridge_cal_t *cal)
{
    if (!bridge_init(&bridge,cal)) return false;
    link_start();
    bridge_adc_start();
#ifdef CONFIG_FLOAT_FLASH_LOG
    flash_log_init();
#endif
    return true;
}

void inputs_poll(scale_t *s)
{
    bridge_sample_t frame;
    for (int i=0; i<64 && bridge_adc_next(&frame); ++i) {
        if (!frame.valid || esp_timer_get_time()-frame.us>30000) bridge_fault(&bridge,s);
        else bridge_push(&bridge,s,frame.channel,frame.us,frame.code);
    }
    bridge_watch(&bridge,s,esp_timer_get_time());

    packet_t p;
    for (int i=0; i<8 && link_poll(&p); ++i) {
        if (!scale_tds(s,p)) continue;
#ifdef CONFIG_FLOAT_FLASH_LOG
        flash_log_observe(s,(input_pair_t){.us=esp_timer_get_time()});
#endif
    }
}

void inputs_sync(const scale_t *s)
{
    uint32_t id=scale_waiting(s);
    int64_t now=esp_timer_get_time();
#ifdef CONFIG_FLOAT_FLASH_LOG
    flash_log_observe(s,(input_pair_t){.us=now});
#endif
    if (id!=active || (id && now-sent>=1000000)) {
        active=id;
        sent=now;
        link_send((packet_t){ARM,id,0});
    }
}
