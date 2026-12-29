/* SPDX-License-Identifier: Apache-2.0
 * RAM-only comparison on a Waveshare ESP32-P4-NANO with P4 Link R1. */
#include "sdkconfig.h"
#include "esp_timer.h"
#include "esp_rom_sys.h"
#include "esp_rom_uart.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "fx_demo.h"
#include "mono.h"
#include "gt9886.h"
#include "p4_link_panel.h"
#include "render.h"

#if !CONFIG_APP_BUILD_TYPE_RAM
#error This demo must run from RAM
#endif

static void run_demo(void)
{
    const bool touch = gt9886_start() == ESP_OK;
    const int64_t init = esp_timer_get_time();
    if (!render_init() || !render_start_worker()) {
        esp_rom_printf("MONO graphics init failed\n");
        return;
    }
    // Open during the second pour. Replay complete brews after the first one.
    fx_demo_start();
    float tour = 0;
    fx_input_t in;
    const float step = 1.0f / 60;
    for (; tour < 26; tour += step) fx_demo_step(step, fx_demo_hand(tour), &in);

    bool bloom = false, held = false, touched = false, sampled = false;
    const float period = (float)p4_link_panel_frame_ns() * 1e-9f;
    const int64_t start = esp_timer_get_time();
    int64_t last = start;
    unsigned scan = p4_link_panel_frame_count(), prev = scan, te = p4_link_panel_te_count();
    unsigned frames = 0, worst = 0, total = 0;
    esp_rom_printf("MONO READY A touch=%d init_ms=%u timeout=1800\n", touch, (unsigned)((start-init)/1000));
    for (;;) {
        const int64_t now = esp_timer_get_time();
        if (now - start >= 1800LL * 1000000) return;

        uint16_t y = 0;
        const bool down = touch && gt9886_touched(NULL, &y);
        bool next = bloom;
        if (down && !held) {
            touched = true;
            next = y >= FX_W / 2;
            esp_rom_printf("MONO TOUCH %c\n", next ? 'B' : 'A');
        }
        held = down;
        uint8_t ch;
        if (esp_rom_output_rx_one_char(&ch) == 0) {
            if (ch == '!') return;
            if (!touched && (ch == 'a' || ch == 'b')) next = ch == 'b';
        }
        if (next != bloom) {
            bloom = next;
            mono_style(bloom);
            esp_rom_printf("MONO STYLE %c\n", bloom ? 'B' : 'A');
        }

        const unsigned count = p4_link_panel_frame_count();
        float dt = (float)(count-prev) * period;
        prev = count;
        dt = dt <= 0 ? period : dt > 0.1f ? 0.1f : dt;
        if (tour >= 96.0f) {
            fx_demo_start();
            tour = 0;
        }
        const bool on = fx_demo_step(dt, fx_demo_hand(tour), &in);
        tour += dt;
        in.t = (float)(now-start)*1e-6f;
        in.dt = dt;
        const unsigned work = render_frame(on ? &in : NULL, NULL);
        // Sample a completed brew frame once, before giving it to the panel.
        if (!sampled && on && in.mode == FX_BREW && now - start >= 3000000) {
            uint8_t *back = p4_link_panel_back_buffer();
            const uint8_t *liquid = fx_column(back, 493) + 3 * (FX_H - 1 - 102);
            const uint8_t *pour = fx_column(back, 480) + 3 * (FX_H - 1 - 42);
            esp_rom_printf("CELADON liquid_rgb=%u,%u,%u pour_rgb=%u,%u,%u\n",
                           (unsigned)liquid[2], (unsigned)liquid[1], (unsigned)liquid[0],
                           (unsigned)pour[2], (unsigned)pour[1], (unsigned)pour[0]);
            sampled = true;
        }
        if (p4_link_panel_present() != ESP_OK) {
            esp_rom_printf("MONO present failed\n");
            return;
        }
        frames++;
        total += work;
        if (work > worst) worst = work;
        const int64_t done = esp_timer_get_time();
        if (done - last >= 4000000) {
            const unsigned f = p4_link_panel_frame_count(), t = p4_link_panel_te_count();
            esp_rom_printf("MONO LIVE %c frames=%u ms=%u scan=%u TE=%u avg_us=%u worst_us=%u flags=%x toucherr=%u\n",
                           bloom ? 'B' : 'A', frames, (unsigned)((done-last)/1000), f-scan, t-te,
                           total/frames, worst, (unsigned)p4_link_panel_host_flags(), (unsigned)gt9886_errors());
            frames = total = worst = 0;
            last = done;
            scan = f;
            te = t;
        }
    }
}

static void display_task(void *arg)
{
    esp_lcd_panel_handle_t panel = NULL;
    uint8_t *front = NULL;
    if (p4_link_panel_start(&panel, &front) == ESP_OK) {
        run_demo();
        const esp_err_t rc = p4_link_panel_stop();
        esp_rom_printf("MONO stopped rc=%d\n", (int)rc);
    } else {
        esp_rom_printf("MONO panel start failed\n");
    }
    vTaskDelete(NULL);
}

void app_main(void)
{
    if (xTaskCreatePinnedToCore(display_task, "mono", 12288, NULL, 5, NULL, 0) != pdPASS)
        esp_rom_printf("MONO task failed\n");
}
