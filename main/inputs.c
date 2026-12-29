// SPDX-License-Identifier: Apache-2.0
#include "inputs.h"
#include "link.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
typedef struct {int64_t us; int32_t a,b; bool valid;} pair_t;
static QueueHandle_t pairs;
static bool onboard, have_seq;
static uint32_t last_seq, active;
static int64_t last_rx, sent;

void inputs_init(void)
{
    pairs=xQueueCreate(8,sizeof(pair_t));
    configASSERT(pairs);
    link_start();
}

bool inputs_pair(int64_t us, int32_t filter_cg, int32_t server_cg, bool valid)
{
    pair_t p={us,filter_cg,server_cg,valid};
    return pairs && xQueueSend(pairs,&p,0)==pdTRUE;
}

void inputs_poll(scale_t *s)
{
    pair_t v;
    for (int i=0; i<8 && xQueueReceive(pairs,&v,0); ++i) {
        if (!onboard && have_seq) scale_sample(s,v.us-1,0,0,false,false);
        onboard=true; // a board ADC stream always owns the pair until reboot
        scale_sample(s,v.us,v.a,v.b,false,v.valid);
    }
    packet_t p;
    for (int i=0; i<8 && link_poll(&p); ++i) {
        if (p.type==TDS) {
            scale_tds(s,p);
        } else if (!onboard && (p.type==PAIR_TOTAL || p.type==PAIR_FILTER || p.type==PAIR_ERROR)) {
            int64_t now=esp_timer_get_time();
            if (have_seq && now-last_rx<350000 && (int32_t)(p.id-last_seq)<=0) continue;
            last_rx=now;
            last_seq=p.id;
            have_seq=true;
            scale_sample(s,now,p.a,p.b,p.type==PAIR_TOTAL,p.type!=PAIR_ERROR);
        }
    }
}
void inputs_sync(const scale_t *s)
{
    uint32_t id=scale_waiting(s);
    int64_t now=esp_timer_get_time();
    if (id!=active || (id && now-sent>=1000000)) {
        active=id;
        sent=now;
        link_send((packet_t){ARM,id,0,0});
    }
}
