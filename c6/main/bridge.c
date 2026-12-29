// SPDX-License-Identifier: Apache-2.0
#include "demo.h"
#include "link.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "sdkconfig.h"
#ifdef CONFIG_FLOAT_UART1
#include "driver/gpio.h"
#include "link_pins.h"
_Static_assert(GPIO_IS_VALID_OUTPUT_GPIO(CONFIG_FLOAT_TX) && FREE_CONSOLE(CONFIG_FLOAT_TX), "Check C6 UART1 TX");
_Static_assert(GPIO_IS_VALID_GPIO(CONFIG_FLOAT_RX) && FREE_CONSOLE(CONFIG_FLOAT_RX), "Check C6 UART1 RX");
#endif
#ifdef CONFIG_FLOAT_C6_POWER
#include "c6_power.h"
#endif
static QueueHandle_t events;
void demo_post(const demo_event_t *e) {
    if (!xQueueSend(events,e,0)) ESP_LOGE("bridge","BLE queue full");
}
void wifi_setup_register(void) {}
void wifi_setup_reset(int reason) { (void)reason; demo_post(&(demo_event_t){.kind=DE_RESET}); }
void wifi_setup_synced(uint8_t type) { (void)type; demo_post(&(demo_event_t){.kind=DE_READY}); }

void app_main(void) {
#ifdef CONFIG_FLOAT_C6_POWER
    c6_power_start();
#endif
    ESP_ERROR_CHECK(nvs_flash_init());
    events=xQueueCreate(24,sizeof(demo_event_t));
    configASSERT(events);
    link_start();
    transport_init();
    unsigned rs_epoch=0;
    uint32_t cup=0, seq=0;
    int64_t armed=0, heartbeat=0;
    bool ready=false;
    int32_t result=0;
    while (true) {
#ifdef CONFIG_FLOAT_C6_POWER
        c6_power_poll();
#endif
        packet_t p;
        while (link_poll(&p)) {
            if (p.type!=ARM) continue;
            heartbeat=esp_timer_get_time();
            if (p.id!=cup) {
                cup=p.id;
                armed=heartbeat;
                result=0;
                if (ready) {
                    if (cup) transport_find_rs();
                    else transport_drop_rs();
                }
            }
            if (cup && result) link_send((packet_t){TDS,cup,result,0});
        }
        if (cup && esp_timer_get_time()-heartbeat>4000000) {
            cup=0; result=0;
            if (ready) transport_drop_rs();
        }
        demo_event_t e;
        if (!xQueueReceive(events,&e,1)) continue;
        switch(e.kind) {
        case DE_READY:
            ready=true;
#ifdef CONFIG_FLOAT_BM2
            transport_find_scale();
#endif
            if (cup) transport_find_rs();
            break;
        case DE_RESET: ready=false; rs_epoch=0; break;
        case DE_RS_UP: rs_epoch=e.epoch; break;
        case DE_RS_DOWN: if (rs_epoch==e.epoch) rs_epoch=0; break;
        case DE_RS: {
            const rs_event_t *r=&e.data.rs;
            if (cup && !result && rs_epoch && rs_epoch==e.epoch && e.us>=armed &&
                r->kind==RS_MEASUREMENT && r->error==RS_OK && !r->error_flags && !r->error_code &&
                r->tds_percent>=0.001f && r->tds_percent<100.f) {
                result=(int32_t)(r->tds_percent*1000.f+0.5f);
                link_send((packet_t){TDS,cup,result,0});
            }
            break;
        }
        case DE_SCALE:
            link_send((packet_t){PAIR_TOTAL,++seq,e.data.scale.ch0_cg,e.data.scale.ch1_cg});
            break;
        case DE_SCALE_DOWN: link_send((packet_t){PAIR_ERROR,++seq,0,0}); break;
        case DE_ERROR: ESP_LOGW("bridge","%s",e.data.error); break;
        default: break;
        }
    }
}
