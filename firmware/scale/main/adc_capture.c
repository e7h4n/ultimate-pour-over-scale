// SPDX-License-Identifier: Apache-2.0
#include "adc_capture.h"
#include "board_pins.h"
#include "driver/gpio_etm.h"
#include "driver/gptimer.h"
#include "driver/gptimer_etm.h"
#include "esp_check.h"
#include "esp_timer.h"

#define TAG "drdy"
typedef struct {
    gptimer_handle_t timer;
    esp_etm_event_handle_t edge;
    esp_etm_task_handle_t capture;
    esp_etm_channel_handle_t route;
    int64_t offset;
    uint64_t baseline;
    bool enabled, running, connected;
} latch_t;
static latch_t latch[2];

static esp_err_t setup(latch_t *l, int pin)
{
    const gpio_config_t input = {.pin_bit_mask = 1ULL << pin, .mode = GPIO_MODE_INPUT};
    const gpio_etm_event_config_t event = {
#ifdef CONFIG_FLOAT_DRDY_RISING
        .edge = GPIO_ETM_EVENT_EDGE_POS
#else
        .edge = GPIO_ETM_EVENT_EDGE_NEG
#endif
    };
    const gptimer_config_t timer = {.clk_src = GPTIMER_CLK_SRC_XTAL,
        .direction = GPTIMER_COUNT_UP, .resolution_hz = 1000000};
    const gptimer_etm_task_config_t task = {.task_type = GPTIMER_ETM_TASK_CAPTURE};
    const esp_etm_channel_config_t channel = {0};
    ESP_RETURN_ON_ERROR(gpio_config(&input), TAG, "input");
    ESP_RETURN_ON_ERROR(gpio_new_etm_event(&event, &l->edge), TAG, "event");
    ESP_RETURN_ON_ERROR(gpio_etm_event_bind_gpio(l->edge, pin), TAG, "bind");
    ESP_RETURN_ON_ERROR(gptimer_new_timer(&timer, &l->timer), TAG, "timer");
    ESP_RETURN_ON_ERROR(gptimer_new_etm_task(l->timer, &task, &l->capture), TAG, "capture");
    ESP_RETURN_ON_ERROR(esp_etm_new_channel(&channel, &l->route), TAG, "route");
    ESP_RETURN_ON_ERROR(esp_etm_channel_connect(l->route, l->edge, l->capture), TAG, "connect");
    ESP_RETURN_ON_ERROR(gptimer_enable(l->timer), TAG, "enable");
    l->enabled = true;
    ESP_RETURN_ON_ERROR(gptimer_start(l->timer), TAG, "start");
    l->running = true;

    // A raw count read triggers software capture. Only do it BEFORE enabling
    // the route. Use the shortest bracket to reduce scheduling error.
    int64_t best = INT64_MAX;
    for (int i = 0; i < 8; ++i) {
        int64_t a = esp_timer_get_time();
        ESP_RETURN_ON_ERROR(gptimer_get_raw_count(l->timer, &l->baseline), TAG, "clock");
        int64_t span = esp_timer_get_time() - a;
        if (span < best) {
            best = span;
            l->offset = a + span / 2 - (int64_t)l->baseline;
        }
    }
    ESP_RETURN_ON_ERROR(esp_etm_channel_enable(l->route), TAG, "arm");
    l->connected = true;
    return ESP_OK;
}

esp_err_t adc_capture_init(void)
{
    if (latch[0].timer) return ESP_ERR_INVALID_STATE;
    esp_err_t err = setup(&latch[0], CONFIG_FLOAT_FILTER_DRDY);
    if (err == ESP_OK) err = setup(&latch[1], CONFIG_FLOAT_SERVER_DRDY);
    if (err != ESP_OK) {
        for (int i = 0; i < 2; ++i) {
            latch_t *l = &latch[i];
            if (l->connected) esp_etm_channel_disable(l->route);
            if (l->route) esp_etm_del_channel(l->route);
            if (l->capture) esp_etm_del_task(l->capture);
            if (l->edge) esp_etm_del_event(l->edge);
            if (l->running) gptimer_stop(l->timer);
            if (l->enabled) gptimer_disable(l->timer);
            if (l->timer) gptimer_del_timer(l->timer);
            *l = (latch_t){0};
        }
    }
    return err;
}

esp_err_t adc_capture_times(int64_t us[2])
{
    if (!us) return ESP_ERR_INVALID_ARG;
    if (!latch[1].connected) return ESP_ERR_INVALID_STATE;
    for (int i = 0; i < 2; ++i) {
        latch_t *l = &latch[i];
        uint64_t count;
        ESP_RETURN_ON_ERROR(gptimer_get_captured_count(l->timer, &count), TAG, "read");
        us[i] = count > l->baseline ? l->offset + (int64_t)count : 0;
    }
    return ESP_OK;
}

void adc_capture_stop(void)
{
    // Final shutdown only. Both timers go away with the P4 power domain.
    for (int i = 0; i < 2; ++i) {
        latch_t *l = &latch[i];
        if (l->connected) {
            ESP_ERROR_CHECK(esp_etm_channel_disable(l->route));
            l->connected = false;
            ESP_ERROR_CHECK(gptimer_stop(l->timer));
        }
    }
}
