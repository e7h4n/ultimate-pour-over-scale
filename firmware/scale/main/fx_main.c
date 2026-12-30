/* SPDX-License-Identifier: Apache-2.0
 * P4 scale. The control task owns all mutable measurement and UI state.
 * Both drawing tasks finish each pass before a new pass or frame begins. */
#include "scale.h"
#include "dose.h"
#include "inputs.h"
#include "link.h"
#include "esp_random.h"
#include <stdbool.h>
#include <stdint.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "sdkconfig.h"
#include "render.h"
#ifdef CONFIG_FLOAT_NFC
#include "nfc_reader.h"
#include <math.h>
#endif
#include "gt9886.h"
#include "p4_link_panel.h"
#ifdef CONFIG_FLOAT_C6_POWER
#include "p4_power.h"
#endif

static const char *TAG = "fx";
static scale_t *scale;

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
    const int64_t t0 = esp_timer_get_time();
    scale = heap_caps_malloc(sizeof(*scale), MALLOC_CAP_SPIRAM);
    if (!scale || !render_init()) {
        ESP_LOGE(TAG, "not enough memory for scale and graphics - powering the panel down");
        p4_link_panel_stop();
        vTaskDelete(NULL);
    }
    ESP_LOGI(TAG, "effects ready after %u ms; %u bytes internal required; internal left %u",
             (unsigned)((esp_timer_get_time() - t0) / 1000), FX_SHARED_BYTES,
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL));
    inputs_init();
#ifdef CONFIG_FLOAT_NFC
    reader_init();
#endif
    scale_init(scale,dose_begin(),esp_random());
    if (!render_start_worker()) {
        ESP_LOGE(TAG, "second drawing task not started - powering the panel down");
        p4_link_panel_stop();
        vTaskDelete(NULL);
    }
    ESP_LOGI(TAG,"ready, internal free %u, largest %u",
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL));
    const float frame_s = (float)p4_link_panel_frame_ns() * 1e-9f;
    render_stage_t state = ST_IDLE;
    uint32_t slow = 0;
    flow_touch_t buttons = {0};
    uint32_t f_start = p4_link_panel_frame_count(), f_prev = f_start, f_fx = f_start;
    uint32_t pictures = 0, work_sum = 0, work_max = 0, update_sum = 0, f_stat = f_start, te_stat = p4_link_panel_te_count();
    int64_t t_stat = esp_timer_get_time();
#if CONFIG_APP_BUILD_TYPE_RAM
    // The RAM validation image stops the AMOLED after 12 hours or on '!'.
    const int64_t t_end = t_stat + 12LL * 3600 * 1000000;
#endif
    for (;;) {
        inputs_poll(scale);
#if CONFIG_APP_BUILD_TYPE_RAM
        if (link_stop() || esp_timer_get_time() >= t_end) {
            p4_link_panel_stop();
            ESP_LOGI(TAG, "panel off (OLED supply off, Sleep In, reset low)");
            vTaskDelete(NULL);
        }
#endif
        const uint32_t f_now = p4_link_panel_frame_count();
        // Panel Y runs along the long side of the scale.
        uint16_t ty = 0;
        bool down = touch && gt9886_touched(NULL, &ty);
#ifdef CONFIG_FLOAT_C6_POWER
        down = p4_power_touch(down, gt9886_errors());
#endif
#ifdef CONFIG_FLOAT_NFC
        const bool free_to_scan=scale->online && scale->f.state==FLOW_IDLE && !scale->f.timer_run &&
            scale->f.timer==0 && fabsf(scale->f.reading-scale->f.zero)<0.5f;
        if (reader_touch(down,ty,free_to_scan)) down=false;
#endif
        const int finger = flow_touch(&buttons, down ? (ty < FX_W / 2 ? 1 : 2) : 0);
        float dt = (float)(f_now - f_prev) * frame_s;
        dt = dt <= 0 ? frame_s : dt > 0.1f ? 0.1f : dt;
        f_prev = f_now;
        fx_input_t in;
        dose_poll(&scale->f);
        const bool on = scale_frame(scale, esp_timer_get_time(), (float)(f_now - f_fx)*frame_s, dt, finger, &in);
        inputs_sync(scale);
#ifdef CONFIG_FLOAT_NFC
        reader_update(on && !in.missing && in.mode==FX_IDLE && !in.timer_run && in.timer==0 && fabsf(in.weight)<0.5f);
#endif
        const render_stage_t now = render_stage(on, &in);
        if (now != state) {
            if (now == ST_BREW) {
                ESP_LOGI(TAG, "scale: brew (somebody pours; %.1f g of coffee)", (double)in.dose);
            } else if (now == ST_RESULT) {
                ESP_LOGI(TAG, "scale: result - %.0f s, %.1f g of water on %.1f g of coffee, %.1f g came out", (double)in.brew_t,
                         (double)in.water, (double)in.dose, (double)in.out);
            } else if (now == ST_RESULT_TDS) {
                if (in.dose>0) {
                    ESP_LOGI(TAG, "scale: result with strength %.2f %%, extraction %.1f %%", (double)in.tds, (double)fx_extraction(&in));
                } else {
                    ESP_LOGI(TAG, "scale: strength %.2f %%, dose unknown", (double)in.tds);
                }
            } else if (now == ST_OFF) {
                ESP_LOGI(TAG, "scale: off - a touch switches it on");
            } else {
                ESP_LOGI(TAG, "scale: idle");
            }
            if (state == ST_OFF) {
                f_fx = f_now;
                in.t = 0;  // Restart animation time on wake.
            }
            state = now;
        }

        uint32_t t_update;
        const uint32_t work = render_frame(on ? &in : NULL, &t_update);
#ifdef CONFIG_FLOAT_NFC
        if (on) reader_overlay(p4_link_panel_back_buffer());
#endif
        if (p4_link_panel_present() != ESP_OK) {
            ESP_LOGE(TAG, "present failed, stopping panel");
            p4_link_panel_stop();
            vTaskDelete(NULL);
        }
#ifdef CONFIG_FLOAT_C6_POWER
        // Both renderers have finished, and at least one black frame was sent.
        // Keep polling the touch controller until the shutdown press is gone.
#ifdef CONFIG_FLOAT_A5_R3
        static bool blocked;
        if (on) blocked=false;
#endif
        if (!on && touch && p4_power_can_stop(&scale->f)) {
#ifdef CONFIG_FLOAT_A5_R3
            // Gate only this shutdown. A failed I2C write leaves the device reachable.
            if (!blocked && gt9886_allow_doze()!=ESP_OK) {
                ESP_LOGE(TAG,"touch doze rejected, keeping V33 on");
                blocked=true;
            }
            if (!blocked)
#endif
            {
                p4_power_finish();
                vTaskDelete(NULL);
            }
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
            ESP_LOGI(TAG, "neon %s: %.1f pictures/s (panel %.1f Hz, TE %.1f Hz), drawing a picture takes %u us on average, %u us at most "
                          "(of that %u us on one core)", render_stage_names[state],
                     (double)pictures / s, (double)(f - f_stat) / s,
                     (double)(te - te_stat) / s, (unsigned)(work_sum / pictures), (unsigned)work_max, (unsigned)(update_sum / pictures));
            ESP_LOGI(TAG, "over 14.5ms: %u/%u; min free internal %u; sensors %s%s",
                     (unsigned)slow, (unsigned)pictures,
                     (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL),
                     scale->online ? "online" : "offline", (state==ST_BREW && scale->interrupted) ? " interrupted" : "");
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

void a5_console_start(void);
void app_main(void)
{
    a5_console_start();
#if defined(CONFIG_FLOAT_A5_BRIDGE) && !defined(CONFIG_FLOAT_A5_CALIBRATED)
    extern void bridge_raw_run(void);
    bridge_raw_run();
    return;
#endif
    /* rendering needs more stack than the main task has */
    if (xTaskCreatePinnedToCore(run_scale, "fx0", 12288, NULL, 5, NULL, 0) != pdPASS)
        ESP_LOGE(TAG, "not enough internal RAM to start scale");
}
