// SPDX-License-Identifier: Apache-2.0
#include "tf_card.h"
#include "board_pins.h"
#include "esp_log.h"
#include "esp_vfs_fat.h"
#include "driver/sdmmc_host.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "sdmmc_cmd.h"

#define ROOT "/tf"
#define TAG "brew"
static QueueHandle_t queue;

static sdmmc_card_t *mount_card(void)
{
    sdmmc_host_t host = SDMMC_HOST_DEFAULT();
    host.slot = SDMMC_HOST_SLOT_1;
    sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
    slot.width = 1;
    slot.clk = CONFIG_FLOAT_TF_CLK;
    slot.cmd = CONFIG_FLOAT_TF_CMD;
    slot.d0 = CONFIG_FLOAT_TF_D0;
    const esp_vfs_fat_sdmmc_mount_config_t config = {
        .format_if_mount_failed = false, .max_files = 1
    };
    sdmmc_card_t *card = NULL;
    esp_err_t err = esp_vfs_fat_sdmmc_mount(ROOT, &host, &slot, &config, &card);
    if (err == ESP_OK) return card;
    ESP_LOGW(TAG, "TF mount failed: %s", esp_err_to_name(err));
    return NULL;
}

static void writer(void *arg)
{
    static brew_log_t log;
    sdmmc_card_t *card = NULL;
    brew_event_t e;
    while (xQueueReceive(queue, &e, portMAX_DELAY)) {
        if (!card && e.state == FLOW_BREW && e.cup != log.cup) card = mount_card();
        if (!brew_log_write(&log, &e, card ? ROOT : NULL))
            ESP_LOGW(TAG, "could not record cup %08lx", (unsigned long)e.cup);
        if (card && !log.file) {
            if (esp_vfs_fat_sdcard_unmount(ROOT, card) != ESP_OK) {
                ESP_LOGE(TAG, "TF unmount failed, logging disabled");
                break;
            }
            card = NULL;
        }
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
    static flow_state_t state;
    static bool interrupted, tds, gap;
    if (!queue) return;
    bool change = state != s->f.state || interrupted != s->interrupted || tds != (s->f.tds > 0);
    if (!change && (!p.source || state == FLOW_OFF || state == FLOW_DONE)) return;
    // Reserve space for lift, abort and late TDS even if a card stalls.
    if (!change && uxQueueSpacesAvailable(queue) <= 4) {
        gap = true;
        return;
    }
    p.gap |= gap;
    brew_event_t e = brew_event(s, p);
    if (xQueueSend(queue, &e, 0) != pdTRUE) {
        gap = true;
        return;
    }
    gap = false;
    state = s->f.state;
    interrupted = s->interrupted;
    tds = s->f.tds > 0;
}
