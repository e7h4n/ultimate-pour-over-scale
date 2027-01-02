/* SPDX-License-Identifier: Apache-2.0
 * P4 scale. The control task owns all mutable measurement and UI state.
 * Both drawing tasks finish each pass before a new pass or frame begins. */
#include "scale.h"
#include "dose.h"
#include "inputs.h"
#include "a5_console.h"
#include "a5_status_bias.h"
#include "a5_unit.h"
#include "c53_audio.h"
#include "c53_power_sense.h"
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
#include "p4_power.h"

static const char *TAG = "fx";
static scale_t *scale;

static void run_scale(void *arg)
{
    (void)arg;
    p4_power_init();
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
    ESP_ERROR_CHECK(inputs_init(&unit_cal) ? ESP_OK : ESP_ERR_INVALID_ARG);
    c53_power_sense_init();
#ifdef CONFIG_FLOAT_AUDIO
    c53_audio_init();
    c53_audio_play(C53_CUE_WAKE);
#endif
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
    bool digit_tap_armed = false;
    int64_t digit_tap_down_us = 0;
    uint32_t f_start = p4_link_panel_frame_count(), f_prev = f_start, f_fx = f_start;
    uint32_t pictures = 0, work_sum = 0, work_max = 0, update_sum = 0, f_stat = f_start, te_stat = p4_link_panel_te_count();
    int64_t t_stat = esp_timer_get_time();
    for (;;) {
        inputs_poll(scale);
        c53_power_sense_poll(false);
        const uint32_t f_now = p4_link_panel_frame_count();
        // Panel Y runs along the long side of the scale.
        uint16_t ty = 0;
        bool down = touch && gt9886_touched(NULL, &ty);
        down = p4_power_touch(down, gt9886_errors());
#ifdef CONFIG_FLOAT_NFC
        /* Right tap while BEAN_CARD is showing glides flavor art away and tares dosing tray. */
        if (down && ty >= FX_W / 2 && reader_showing_card()) {
            reader_dismiss_card();
        }
        scale->bean_id = reader_bean_id();
        const bool free_to_scan = scale->online && scale->f.state == FLOW_IDLE && !scale->f.timer_run &&
            scale->f.timer == 0 && fabsf(scale->f.reading - scale->f.zero) < 0.5f;
        if (reader_touch(down, ty, free_to_scan)) down = false;
#endif
        /* Full-touch digit tap in READY: short-tap on displayed weight [5..40g] locks dose! */
        int finger = 0;
        const int64_t now_us = esp_timer_get_time();
        const float shown_now = scale->f.reading - scale->f.zero;
        const bool in_digit_zone = (ty >= 640 && ty <= 900);
        const bool dose_eligible = scale->online && scale->f.state == FLOW_IDLE &&
            !scale->f.timer_run && scale->f.timer == 0 &&
            shown_now >= FLOW_DOSE_MIN && shown_now <= FLOW_DOSE_MAX &&
            fabsf(shown_now - scale->f.dose) >= 0.15f;
        if (down && !digit_tap_armed && in_digit_zone && dose_eligible) {
            digit_tap_armed = true;
            digit_tap_down_us = now_us;
        }
        if (digit_tap_armed) {
            if (!down) {
                digit_tap_armed = false;
                if (now_us - digit_tap_down_us < 500000LL) {
                    if (flow_event(&scale->f, FLOW_DOSE_TAP, 0)) {
                        ESP_LOGI(TAG, "dose locked by digit tap: %.1f g", (double)scale->f.dose);
                        c53_audio_play(C53_CUE_DOSE_LOCK);
                    }
                }
            } else if (now_us - digit_tap_down_us >= 500000LL) {
                /* Held long -> fall through to normal right long-press (power off). */
                digit_tap_armed = false;
                finger = flow_touch(&buttons, 2);
            }
        } else {
            finger = flow_touch(&buttons, down ? (ty < FX_W / 2 ? 1 : 2) : 0);
        }
        float dt = (float)(f_now - f_prev) * frame_s;
        dt = dt <= 0 ? frame_s : dt > 0.1f ? 0.1f : dt;
        f_prev = f_now;
        fx_input_t in;
        dose_poll(&scale->f);
        const bool on = scale_frame(scale, now_us, (float)(f_now - f_fx)*frame_s, dt, finger, &in);
        if (in.tared) c53_audio_play(C53_CUE_TARE);
        while (scale->seen_events < scale->duo.event_count) {
            const cw_brew_evt_t *ev = &scale->duo.events[scale->seen_events++];
            ESP_LOGI(TAG, "brew event type=%d @ %.1fs val=%.1fg",
                     (int)ev->type, (double)(ev->brew_us * 1e-6), (double)(ev->value_cg / 100.0));
            c53_audio_play(C53_CUE_EVENT_MARK);
        }
        {
            c53_power_status_t pst;
            c53_power_sense_get(&pst);
            in.chg_state = (uint8_t)pst.chg;
            in.batt_soc = pst.soc_pct;
            if (pst.critical_battery && (scale->f.state == FLOW_IDLE || scale->f.state == FLOW_DONE)) {
                ESP_LOGW(TAG, "critical battery %ld mV -> safe shutdown", (long)pst.vbat_mv);
                c53_audio_play(C53_CUE_LOW_BATT);
                flow_event(&scale->f, FLOW_RIGHT_LONG, 0);
            }
        }
        inputs_sync(scale);
#ifdef CONFIG_FLOAT_NFC
        reader_update(on && !in.missing && in.mode==FX_IDLE && !in.timer_run && in.timer==0 && fabsf(in.weight)<0.5f);
#endif
        const render_stage_t now = render_stage(on, &in);
        if (now != state) {
            if (now == ST_BREW) {
                ESP_LOGI(TAG, "scale: brew (somebody pours; %.1f g of coffee)", (double)in.dose);
                c53_audio_play(C53_CUE_BREW_START);
            } else if (now == ST_RESULT) {
                ESP_LOGI(TAG, "scale: result - %.0f s, %.1f g of water on %.1f g of coffee, %.1f g came out", (double)in.brew_t,
                         (double)in.water, (double)in.dose, (double)in.out);
                c53_audio_play(C53_CUE_BREW_DONE);
            } else if (now == ST_RESULT_TDS) {
                if (in.dose>0) {
                    ESP_LOGI(TAG, "scale: result with strength %.2f %%, extraction %.1f %%", (double)in.tds, (double)fx_extraction(&in));
                } else {
                    ESP_LOGI(TAG, "scale: strength %.2f %%, dose unknown", (double)in.tds);
                }
                c53_audio_play(C53_CUE_TDS_OK);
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
        // Both renderers have finished, and at least one black frame was sent.
        // Keep polling the touch controller until the shutdown press is gone.
        static bool blocked;
        if (on) blocked=false;
        if (!on && touch && p4_power_can_stop(&scale->f)) {
            // Gate only this shutdown. A failed I2C write leaves the device reachable.
            if (!blocked && gt9886_allow_doze()!=ESP_OK) {
                ESP_LOGE(TAG,"touch doze rejected, keeping V33 on");
                blocked=true;
            }
            if (!blocked)
            {
                p4_power_finish();
                vTaskDelete(NULL);
            }
        }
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

void app_main(void)
{
    a5_enable_status_bias();
    a5_console_start();
    /* rendering needs more stack than the main task has */
    if (xTaskCreatePinnedToCore(run_scale, "fx0", 12288, NULL, 5, NULL, 0) != pdPASS)
        ESP_LOGE(TAG, "not enough internal RAM to start scale");
}
