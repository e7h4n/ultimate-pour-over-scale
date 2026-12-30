// SPDX-License-Identifier: Apache-2.0
#include "tf_card.h"
#include "tf_mount.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include <stdatomic.h>

#define TAG "brew"
static QueueHandle_t queue;
static flow_state_t state; // last transition accepted from the control task
// Include the event being processed, even when the queue is already empty.
static atomic_uint pending;
static atomic_bool unmount_failed;

bool tf_card_ready_for_off(void)
{
    return !queue || (state == FLOW_OFF && atomic_load(&pending) == 0 && !atomic_load(&unmount_failed));
}

static void writer(void *arg)
{
    (void)arg;
    static brew_log_t log;
    const char *dir = NULL;
    brew_event_t e;
    while (xQueueReceive(queue, &e, portMAX_DELAY)) {
        if (!dir && e.state == FLOW_BREW && e.cup != log.cup) dir = tf_mount();
        if (!brew_log_write(&log, &e, dir))
            ESP_LOGW(TAG, "could not record cup %08lx", (unsigned long)e.cup);
        if (dir && !log.file) {
            if (!tf_unmount()) {
                atomic_store(&unmount_failed, true);
                atomic_fetch_sub(&pending, 1);
                ESP_LOGE(TAG, "TF unmount failed, logging disabled, cannot cut power");
                break;
            }
            dir = NULL;
        }
        atomic_fetch_sub(&pending, 1);
    }
    vTaskDelete(NULL);
}

void tf_card_init(void)
{
    queue = xQueueCreate(64, sizeof(brew_event_t));
    if (queue && xTaskCreate(writer, "tf", 6144, NULL, 2, NULL) == pdPASS) return;
    if (queue) vQueueDelete(queue);
    queue = NULL;
    ESP_LOGW(TAG, "TF queue or task unavailable");
}

void tf_card_observe(const scale_t *s, input_pair_t p)
{
    static bool interrupted, tds, gap;
    if (!queue || atomic_load(&unmount_failed)) return;
    bool change = state != s->f.state || interrupted != s->interrupted || tds != (s->f.tds > 0);
    if (!change && (!p.sample || state == FLOW_OFF || state == FLOW_DONE)) return;
    // Reserve space for lift, abort and late TDS even if a card stalls.
    if (!change && uxQueueSpacesAvailable(queue) <= 4) {
        gap = true;
        return;
    }
    p.gap |= gap;
    brew_event_t e = brew_event(s, p);
    atomic_fetch_add(&pending, 1);
    if (xQueueSend(queue, &e, 0) != pdTRUE) {
        atomic_fetch_sub(&pending, 1);
        gap = true;
        return;
    }
    gap = false;
    state = s->f.state;
    interrupted = s->interrupted;
    tds = s->f.tds > 0;
}
