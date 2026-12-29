// SPDX-License-Identifier: Apache-2.0
// Model both chips on a single clock, with a manually scheduled TF task.
// No real GPIO, radio, reboot, sleep or device storage.
#include <assert.h>
#include <stdarg.h>
#include "p4_power.h"
#include "c6_power.h"
#include "tf_card.h"
#include "tf_mount.h"
#include "driver/gpio.h"
#include "esp_sleep.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "nimble/nimble_port.h"
#include "esp_log.h"
#include "p4_link_panel.h"

static int64_t us=100000;
static bool rail, ready, held, isolated, armed, slept, panel_off, stopped, radio_off;
static bool unmount_failure, unmounted, worker_done, logged;
static scale_t scale;
int64_t esp_timer_get_time(void) {return us;}

void sim_log(char level,const char *tag,const char *fmt,...) {
    (void)tag; (void)fmt;
    assert(level=='E' && unmount_failure);
    logged=true;
}
esp_err_t gpio_config(const gpio_config_t *cfg) {
    if (cfg->mode==GPIO_MODE_DISABLE) {
        assert(cfg->pin_bit_mask==((1ULL<<CONFIG_FLOAT_TX)|(1ULL<<CONFIG_FLOAT_RX)));
        isolated=true;
    }
    return ESP_OK;
}
int gpio_get_level(int pin) {
    assert(pin==CONFIG_FLOAT_OFF_OK);
    return ready;
}
esp_err_t gpio_set_level(int pin,int high) {
    if (pin==CONFIG_FLOAT_OFF_OK) {
        if (high) assert(panel_off && unmounted);
        ready=high;
    } else {
        assert(pin==CONFIG_FLOAT_P4_EN && armed);
        if (!high) assert(isolated && ready && panel_off);
        rail=high;
    }
    return ESP_OK;
}
esp_err_t gpio_hold_dis(int pin) {
    if (pin==CONFIG_FLOAT_P4_EN) {
        assert(rail);
        held=false;
    } else assert(pin==CONFIG_FLOAT_TP_INT);
    return ESP_OK;
}
esp_err_t gpio_hold_en(int pin) {
    assert(pin==CONFIG_FLOAT_P4_EN && !rail);
    held=true;
    return ESP_OK;
}
esp_err_t esp_sleep_enable_ext1_wakeup_io(uint64_t mask, esp_sleep_ext1_wakeup_mode_t mode) {
    assert(mask==(1ULL<<CONFIG_FLOAT_TP_INT));
#ifdef CONFIG_FLOAT_TP_ACTIVE_HIGH
    assert(mode==ESP_EXT1_WAKEUP_ANY_HIGH);
#else
    assert(mode==ESP_EXT1_WAKEUP_ANY_LOW);
#endif
    armed=true;
    return ESP_OK;
}
esp_err_t p4_link_panel_stop(void) {
    assert(rail && !ready && tf_card_ready_for_off());
    panel_off=true;
    return ESP_OK;
}
int nimble_port_stop(void) {assert(!rail);stopped=true;return 0;}
int nimble_port_deinit(void) {assert(stopped);radio_off=true;return 0;}
void vTaskDelay(unsigned ticks) {assert(!rail && ticks>=100);}
void esp_deep_sleep_start(void) {
    assert(armed && radio_off && held && !rail);
    slept=true;
}

struct Queue {brew_event_t events[8];unsigned head,tail;};
static struct Queue queue;
static void (*worker)(void *);
QueueHandle_t xQueueCreate(unsigned n,unsigned size) {
    assert(n>=8 && size==sizeof(brew_event_t));
    return &queue;
}
void vQueueDelete(QueueHandle_t q) {(void)q;abort();}
unsigned uxQueueSpacesAvailable(QueueHandle_t q) {return 8-(q->tail-q->head);}
int xQueueSend(QueueHandle_t q,const void *v,int wait) {
    assert(!wait);
    if (!uxQueueSpacesAvailable(q)) return 0;
    q->events[q->tail++%8]=*(const brew_event_t*)v;
    return pdTRUE;
}
int xQueueReceive(QueueHandle_t q,void *v,int wait) {
    (void)wait;
    if (q->head==q->tail) return 0;
    *(brew_event_t*)v=q->events[q->head++%8];
    return pdTRUE;
}
int xTaskCreatePinnedToCore(void (*f)(void *),const char *n,unsigned b,void *a,unsigned p,TaskHandle_t *t,int c) {
    (void)n;(void)b;(void)a;(void)p;(void)t;(void)c;
    worker=f;
    return pdPASS;
}
void vTaskDelete(void *task) {assert(!task);worker_done=true;}
const char *tf_mount(void) {assert(rail && !ready);return ".";}
bool tf_unmount(void) {
    // The last event was dequeued but the card is still busy.
    assert(queue.head==queue.tail && !tf_card_ready_for_off());
    us+=9000000;
    c6_power_poll();
    assert(rail && !ready && !p4_power_can_stop(&scale.f));
    unmounted=!unmount_failure;
    return unmounted;
}

int main(int argc,char **argv) {
    (void)argv;
    unmount_failure=argc>1;
    ready=true; // stuck high at boot cannot authorize immediate power loss
    c6_power_start();
    c6_power_poll();
    us+=10000000;
    c6_power_poll();
    assert(rail);
    p4_power_init();
    c6_power_poll();
    ready=true;
    c6_power_poll();
    us+=39000;
    c6_power_poll();
    ready=false;
    c6_power_poll();
    us+=10000000;
    c6_power_poll();
    assert(rail && !isolated);

    // Long wake touch, interrupted release, then a genuine second touch.
    for(int i=0;i<180;i++) assert(!p4_power_touch(true,0));
    for(int i=0;i<12;i++) assert(!p4_power_touch(false,0));
    assert(!p4_power_touch(false,1) && !p4_power_touch(true,1));
    for(int i=0;i<20;i++) assert(!p4_power_touch(false,1));
    assert(p4_power_touch(true,1));

    tf_card_init();
    scale.cup=33;
    scale.onset_us=us;
    scale.f.state=FLOW_BREW;
    tf_card_observe(&scale,(input_pair_t){.us=us,.source='A',.valid=true});
    scale.f.state=FLOW_OFF;
    tf_card_observe(&scale,(input_pair_t){.us=us+1000000});
    assert(!p4_power_can_stop(&scale.f));
    for(int i=0;i<20;i++) p4_power_touch(false,1);
    assert(!p4_power_can_stop(&scale.f));
    worker(NULL);
    assert(worker_done);
    if (unmount_failure) {
        assert(logged && !p4_power_can_stop(&scale.f) && rail && !ready);
        puts("PASS  failed TF unmount vetoes physical power-off");
        return 0;
    }
    assert(!logged);
    scale.f.save_requested=true;
    assert(!p4_power_can_stop(&scale.f));
    scale.f.save_requested=false;
    scale.f.writing_dg=182;
    assert(!p4_power_can_stop(&scale.f));
    scale.f.writing_dg=0;
    assert(p4_power_can_stop(&scale.f));
    p4_power_touch(true,1);
    assert(!p4_power_can_stop(&scale.f));
    for(int i=0;i<20;i++) p4_power_touch(false,1);
    assert(p4_power_can_stop(&scale.f));
    p4_power_finish();
    assert(ready && rail);
    c6_power_poll();
    us+=40000;
    c6_power_poll();
    assert(slept && !rail && held);
    ready=false;
    c6_power_start();
    assert(rail && !held);
    puts("PASS  wake guard, TF drain, NVS interlock, stable OFF_OK, UART isolation, BLE shutdown and EXT1 reboot");
}
