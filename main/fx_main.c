/* SPDX-License-Identifier: Apache-2.0
 * P4 scale. The control task owns all mutable measurement and UI state.
 * Both drawing tasks finish each pass before a new pass or frame begins. */
#include "scale.h"
#include "esp_attr.h"
#include "dose.h"
#include "inputs.h"
#include "link.h"
#include "esp_random.h"
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_rom_uart.h"
#include "esp_timer.h"
#include "sdkconfig.h"
#include "flow.h"
#include "fx.h"
#include "gt9886.h"
#include "p4_link_panel.h"
#ifdef CONFIG_FLOAT_C6_POWER
#include "p4_power.h"
#endif

#ifndef P4_LINK_DEMO_MINUTES
#if CONFIG_APP_BUILD_TYPE_RAM
#define P4_LINK_DEMO_MINUTES 720 /* the RAM-loaded build switches the AMOLED off after 12 hours */
#else
#define P4_LINK_DEMO_MINUTES 0
#endif
#endif
#define RELEASE_POLLS 3   /* pictures without a finger before its button counts as let go */
_Static_assert(FX_H == P4_LINK_H_RES && FX_W == P4_LINK_V_RES && FX_LINE_BYTES == P4_LINK_LINE_PIXELS * 3 &&
                   P4_LINK_X0 == 24, "fx.h and p4_link_panel.h describe the same frame buffer");

static const char *TAG = "fx";
static TaskHandle_t s_worker;
static SemaphoreHandle_t s_done;
static volatile int s_job_fx, s_job_pass;
static uint8_t *volatile s_job_fb;
static EXT_RAM_BSS_ATTR scale_t scale;
static _Alignas(16) uint8_t draw_arena[FX_SHARED_BYTES];

static void worker(void *arg)
{
    (void)arg;
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        fx_work(s_job_fx, s_job_pass, 1, 2, s_job_fb);
        xSemaphoreGive(s_done);
    }
}

static void *get_big(size_t n)
{
    void *p = heap_caps_malloc(n, MALLOC_CAP_SPIRAM);
    return p ? p : heap_caps_malloc(n, MALLOC_CAP_8BIT);
}

static void *get_fast(size_t n)
{
    return n == sizeof draw_arena ? draw_arena : NULL;
}

/* what the scale shows: the index of its name */
enum { ST_IDLE, ST_BREW, ST_RESULT, ST_RESULT_TDS, ST_OFF };
static const char *const s_state_names[] = {"idle", "brew", "result", "result+tds", "off"};

static int state_of(bool on, const fx_input_t *in)
{
    if (!on) {
        return ST_OFF;
    }
    return in->mode == FX_BREW ? ST_BREW : in->mode == FX_DONE ? (in->tds > 0 ? ST_RESULT_TDS : ST_RESULT) : ST_IDLE;
}

static void run_scale(void *arg)
{
    (void)arg;
#ifdef CONFIG_FLOAT_C6_POWER
    p4_power_init();
#endif
    ESP_LOGI(TAG, "P4 Link R1: the coffee scale in neon over a liquid surface (%d x %d)", FX_W, FX_H);
    esp_lcd_panel_handle_t panel = NULL;
    uint8_t *fb = NULL;
    const esp_err_t err = p4_link_panel_start(&panel, &fb);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "panel start failed: 0x%x - OLED supply is off, nothing is shown", err);
        vTaskDelete(NULL);
    }
    const bool touch = gt9886_start() == ESP_OK;
    if (!touch) {
        ESP_LOGW(TAG, "touch controller unavailable");
    }
    ESP_LOGI(TAG, "free memory: internal %u (largest block %u), PSRAM %u",
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL), (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    int64_t t0 = esp_timer_get_time();
    const fx_alloc_t alloc = {get_fast, get_big};
    if (!fx_init(&alloc)) {
        ESP_LOGE(TAG, "not enough memory for the effects - powering the panel down");
        p4_link_panel_stop();
        vTaskDelete(NULL);
    }
    ESP_LOGI(TAG, "effects ready after %u ms; %u bytes internal required; internal left %u",
             (unsigned)((esp_timer_get_time() - t0) / 1000), FX_SHARED_BYTES,
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL));
    inputs_init();
    scale_init(&scale,dose_begin(),esp_random());
    s_done = xSemaphoreCreateBinary();
    if (!s_done || xTaskCreatePinnedToCore(worker, "fx1", 6144, NULL, uxTaskPriorityGet(NULL), &s_worker, 1) != pdPASS) {
        ESP_LOGE(TAG, "second drawing task not started - powering the panel down");
        p4_link_panel_stop();
        vTaskDelete(NULL);
    }
    ESP_LOGI(TAG,"ready, internal free %u, largest %u",
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL));
    const float frame_s = (float)p4_link_panel_frame_ns() * 1e-9f;
    const int fx = 0;
    int state = ST_IDLE;
    uint32_t slow = 0;
    int finger = 0, lifted = 0; /* the button under the finger (the half it came down on); pictures since it left */
    uint32_t f_start = p4_link_panel_frame_count(), f_prev = f_start, f_fx = f_start;
    uint32_t pictures = 0, work_sum = 0, work_max = 0, update_sum = 0, f_stat = f_start, te_stat = p4_link_panel_te_count();
    int64_t t_stat = esp_timer_get_time();
    const int64_t t_end = P4_LINK_DEMO_MINUTES ? t_stat + (int64_t)P4_LINK_DEMO_MINUTES * 60 * 1000000 : INT64_MAX;
    for (;;) {
        inputs_poll(&scale);
        if (link_stop() || esp_timer_get_time() >= t_end) {
            p4_link_panel_stop();
            ESP_LOGI(TAG, "panel off (OLED supply off, Sleep In, reset low)");
            vTaskDelete(NULL);
        }
        const uint32_t f_now = p4_link_panel_frame_count();
        /* The finger: its button is the half of the lying picture it came down on (the panel's y runs along the
         * long side), until it is lifted - wherever it slides meanwhile. */
        uint16_t ty = 0;
        bool down = touch && gt9886_touched(NULL, &ty);
#ifdef CONFIG_FLOAT_C6_POWER
        down = p4_power_touch(down, gt9886_errors());
#endif
        if (down) {
            if (!finger) {
                finger = ty < FX_W / 2 ? 1 : 2;
            }
            lifted = 0;
        } else if (finger && ++lifted >= RELEASE_POLLS) {
            finger = 0;
        }
        float dt = (float)(f_now - f_prev) * frame_s;
        dt = dt <= 0 ? frame_s : dt > 0.1f ? 0.1f : dt;
        f_prev = f_now;
        fx_input_t in;
        dose_poll(&scale.f);
        const bool on = scale_frame(&scale, esp_timer_get_time(), (float)(f_now - f_fx)*frame_s, dt, finger, &in);
        inputs_sync(&scale);
        const int now = state_of(on, &in);
        if (now != state) {
            if (now == ST_BREW) {
                ESP_LOGI(TAG, "scale: brew (somebody pours; %.1f g of coffee)", (double)in.dose);
            } else if (now == ST_RESULT) {
                ESP_LOGI(TAG, "scale: result - %.0f s, %.1f g of water on %.1f g of coffee, %.1f g came out", (double)in.brew_t,
                         (double)in.water, (double)in.dose, (double)in.out);
            } else if (now == ST_RESULT_TDS) {
                ESP_LOGI(TAG, "scale: result with strength %.2f %%, extraction %.1f %%", (double)in.tds, (double)fx_extraction(&in));
            } else if (now == ST_OFF) {
                ESP_LOGI(TAG, "scale: off - a touch switches it on");
            } else {
                ESP_LOGI(TAG, "scale: idle");
            }
            if (state == ST_OFF) {
                f_fx = f_now; /* the picture comes back: the effect begins anew (fx_black) */
            }
            state = now;
        }
        in.t = (float)(f_now - f_fx) * frame_s;
        in.dt = dt;

        t0 = esp_timer_get_time();
        uint8_t *back = p4_link_panel_back_buffer();
        uint32_t t_update = 0;
        if (on) {
            fx_target(back);
            fx_update(fx, &in);
            t_update = (uint32_t)(esp_timer_get_time() - t0);
            for (int pass = 0; pass < fx_passes(fx); pass++) {
                s_job_fx = fx;
                s_job_pass = pass;
                s_job_fb = back;
                xTaskNotifyGive(s_worker);
                fx_work(fx, pass, 0, 2, back);
                xSemaphoreTake(s_done, portMAX_DELAY);
            }
        } else {
            fx_black(back); /* the scale is off */
        }
        const uint32_t work = (uint32_t)(esp_timer_get_time() - t0);
        if (p4_link_panel_present() != ESP_OK) {
            ESP_LOGE(TAG, "present failed, stopping panel");
            p4_link_panel_stop();
            vTaskDelete(NULL);
        }
#ifdef CONFIG_FLOAT_C6_POWER
        // Both renderers have finished, and at least one black frame was sent.
        // Keep polling the touch controller until the shutdown press is gone.
        if (!on && touch && p4_power_can_stop(&scale.f)) {
            p4_power_finish();
            vTaskDelete(NULL);
        }
#endif
        pictures++;
        slow += work > 14500;
        work_sum += work;
        update_sum += t_update;
        work_max = work > work_max ? work : work_max;

        const int64_t t_now = esp_timer_get_time();
        if (t_now - t_stat >= 5000000) {
            const uint32_t f = p4_link_panel_frame_count(), te = p4_link_panel_te_count();
            const double s = (double)(t_now - t_stat) / 1e6;
            ESP_LOGI(TAG, "%s %s: %.1f pictures/s (panel %.1f Hz, TE %.1f Hz), drawing a picture takes %u us on average, %u us at most "
                          "(of that %u us on one core)", fx_name(fx), s_state_names[state],
                     (double)pictures / s, (double)(f - f_stat) / s,
                     (double)(te - te_stat) / s, (unsigned)(work_sum / pictures), (unsigned)work_max, (unsigned)(update_sum / pictures));
            ESP_LOGI(TAG, "over 14.5ms: %u/%u; min free internal %u; sensors %s%s",
                     (unsigned)slow, (unsigned)pictures,
                     (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL),
                     scale.online ? "online" : "offline", (state==ST_BREW && scale.interrupted) ? " interrupted" : "");
            slow=0;
            if (touch && gt9886_errors()) {
                ESP_LOGW(TAG, "touch controller: %u failed transfers so far", (unsigned)gt9886_errors());
            }
            if (p4_link_panel_host_flags()) {
                ESP_LOGW(TAG, "DSI output error flags so far: %05x", (unsigned)p4_link_panel_host_flags());
            }
            pictures = work_sum = work_max = update_sum = 0;
            f_stat = f;
            te_stat = te;
            t_stat = t_now;
        }
    }
}

void app_main(void)
{
    /* the effects want more stack than the main task has */
    if (xTaskCreatePinnedToCore(run_scale, "fx0", 12288, NULL, 5, NULL, 0) != pdPASS)
        ESP_LOGE(TAG, "not enough internal RAM to start scale");
}
