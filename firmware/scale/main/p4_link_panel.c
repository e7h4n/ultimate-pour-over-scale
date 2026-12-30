/* SPDX-License-Identifier: Apache-2.0
 * P4 Link R1 panel bring-up for ESP-IDF v5.5 (esp_lcd MIPI-DSI, DPI/video mode).
 *
 * Two things this module needs beyond the vendor's init list (both found and verified on the board):
 *   1. Power order. The ELVDD/ELVSS converter (TPS65631W) may only be enabled AFTER Sleep Out and
 *      Display On. With the converter enabled first the RM69330 booster never starts (0Ah reads 18h/1Ch
 *      instead of 98h/9Ch), there is no TE and the screen stays black with a faint glow.
 *   2. Register C2h = 0Bh. The vendor sample does not write C2h; with the reset value 00h the panel runs
 *      on its own timing and ignores the video stream, and 03h locks to the stream but stays black.
 */
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_cpu.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "esp_ldo_regulator.h"
#include "esp_lcd_mipi_dsi.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "driver/gpio.h"
#include "hal/gpio_ll.h"
#include "hal/mipi_dsi_ll.h"
#include "hal/mipi_dsi_phy_ll.h"
#include "soc/gpio_struct.h"
#include "soc/mipi_dsi_host_struct.h"
#include "p4_link_panel.h"
#ifdef CONFIG_FLOAT_A5_R3
#include "f33_r3_pins.h"
#else
#include "f33_pins.h"
#endif

/* MIPI D-PHY supply of the P4: internal LDO channel 3 at 2.5 V (wired on the P4-NANO) */
#define PHY_LDO_CHAN 3
#define PHY_LDO_MV 2500
/* Default timing: one lane at 500 Mbit/s, pixel clock 240 MHz / 13 = 18.46 MHz, the vendor's blanking
 * (4.01code.txt): 311 x 984 pixel clocks per frame, 60.3 frames per second. See p4_link_panel.h for what the
 * board showed at other rates. */
static const p4_link_timing_t s_default_timing = P4_LINK_TIMING_DEFAULT;
/* Diagnostic, set to 1 to check the column mapping: dark red in the unseen columns before the picture, dark blue in
 * those after it. Nothing of it may show on the glass. */
#ifndef P4_LINK_MARGIN_MARKERS
#define P4_LINK_MARGIN_MARKERS 0
#endif
/* Float 33 requires TE, even if a bench Kconfig disables that check. */
static bool f33_ready(uint8_t mode, uint8_t c2, uint32_t fresh_rises)
{
    return mode == 0x98 && c2 == 0x0b && fresh_rises >= 4;
}

static const char *TAG = "p4_link";

static esp_ldo_channel_handle_t s_ldo;
static esp_lcd_dsi_bus_handle_t s_bus;
static esp_lcd_panel_io_handle_t s_io;
static esp_lcd_panel_handle_t s_panel;
static uint8_t *s_fb;
static bool s_isr_installed;
static volatile uint32_t s_te_count;
static portMUX_TYPE s_spin = portMUX_INITIALIZER_UNLOCKED;

static uint8_t *s_other;          /* the frame buffer that is not being shown */
static SemaphoreHandle_t s_frame; /* given at the end of every frame sent to the panel */

static volatile uint32_t s_frame_count;
static uint32_t s_frame_ns;
static uint32_t s_host_flags;
/* TE timing, see p4_link_panel_te_timing() */
static volatile uint32_t s_frame_end_us, s_te_rise_us; /* the low 32 bits of the microsecond clock: differences only */
static volatile uint32_t s_te_high_us, s_te_after_frame_us;

static bool IRAM_ATTR frame_done(esp_lcd_panel_handle_t panel, esp_lcd_dpi_panel_event_data_t *edata, void *ctx)
{
    BaseType_t woken = pdFALSE;
    s_frame_count++;
    s_frame_end_us = (uint32_t)esp_timer_get_time();
    xSemaphoreGiveFromISR(s_frame, &woken);
    return woken == pdTRUE;
}

static void IRAM_ATTR te_isr(void *arg)
{
    const uint32_t now = (uint32_t)esp_timer_get_time();
    if (gpio_ll_get_level(&GPIO, P4_LINK_PIN_TE)) {
        s_te_count++;
        s_te_rise_us = now;
        s_te_after_frame_us = now - s_frame_end_us;
    } else {
        s_te_high_us = now - s_te_rise_us;
    }
}

uint32_t p4_link_panel_te_count(void)
{
    return s_te_count;
}

uint32_t p4_link_panel_frame_count(void)
{
    return s_frame_count;
}

void p4_link_panel_te_timing(uint32_t *high_us, uint32_t *after_frame_us)
{
    *high_us = s_te_high_us;
    *after_frame_us = s_te_after_frame_us;
}

void p4_link_panel_lane_watch(uint32_t ms, uint32_t *lp_returns, uint32_t *longest_hs_us)
{
    *lp_returns = 0;
    *longest_hs_us = 0;
    if (!s_panel) {
        return;
    }
    const dsi_host_dev_t *host = MIPI_DSI_LL_GET_HOST(0);
    const uint32_t per_us = esp_rom_get_cpu_ticks_per_us();
    const uint32_t t0 = esp_cpu_get_cycle_count(), span = ms * 1000 * per_us;
    uint32_t now = t0, run_start = t0, longest = 0, returns = 0;
    bool timed = false; /* the start of the current high-speed stretch was seen */
    bool stopped = host->phy_status.phy_stopstate0lane;
    while ((now = esp_cpu_get_cycle_count()) - t0 < span) {
        const bool stop = host->phy_status.phy_stopstate0lane;
        if (stop == stopped) {
            continue;
        }
        stopped = stop;
        if (!stop) {
            run_start = now;
            timed = true;
        } else {
            returns++;
            if (timed && now - run_start > longest) {
                longest = now - run_start;
            }
        }
    }
    if (!stopped && timed && now - run_start > longest) {
        longest = now - run_start; /* still in high-speed mode when the watch ended */
    }
    *lp_returns = returns;
    *longest_hs_us = longest / per_us;
}

uint32_t p4_link_panel_frame_ns(void)
{
    return s_panel ? s_frame_ns : 0;
}

uint32_t p4_link_panel_host_flags(void)
{
    if (s_bus) {
        s_host_flags |= MIPI_DSI_LL_GET_HOST(0)->int_st1.val; /* reading clears the register */
    }
    return s_host_flags;
}

static void delay_ms(uint32_t ms)
{
    vTaskDelay(pdMS_TO_TICKS(ms) + 1);
}

/* ---------- TPS65631W: CTRL high enables ELVDD (+4.6 V) / ELVSS; 15 pulses then select ELVSS = -3.0 V ---------- */
static void IRAM_ATTR bias_pulses(void)
{
    for (int i = 0; i < 30; i++) {
        gpio_ll_set_level(&GPIO, P4_LINK_PIN_CTRL, i & 1);
        esp_rom_delay_us(10);
    }
}

static void bias_on(void)
{
    gpio_set_level(F33_ARM, 1);
    gpio_set_level(P4_LINK_PIN_CTRL, 0);
    esp_rom_delay_us(2000);
    gpio_set_level(P4_LINK_PIN_CTRL, 1);
    esp_rom_delay_us(1000);
    /* the pulse train is timing critical (10 us per edge): keep interrupts away from it */
    portENTER_CRITICAL(&s_spin);
    bias_pulses();
    portEXIT_CRITICAL(&s_spin);
}

static void bias_off(void)
{
    gpio_set_level(F33_ARM, 0);
    gpio_set_level(P4_LINK_PIN_CTRL, 0);
}

/* ---------- DCS helpers ---------- */
static esp_err_t tx(uint8_t cmd, const uint8_t *data, size_t len)
{
    return esp_lcd_panel_io_tx_param(s_io, cmd, data, len);
}

static bool host_idle(dsi_host_dev_t *host)
{
    return mipi_dsi_host_ll_gen_is_cmd_fifo_empty(host) && mipi_dsi_host_ll_gen_is_write_fifo_empty(host) &&
           !mipi_dsi_host_ll_gen_is_read_cmd_busy(host);
}

static bool wait_idle(dsi_host_dev_t *host, uint32_t limit_us)
{
    for (uint32_t t = 0; t < limit_us; t += 10) {
        if (host_idle(host)) {
            return true;
        }
        esp_rom_delay_us(10);
    }
    return false;
}

/* DCS read of 1..4 bytes with a timeout. Command mode only (before the video stream starts).
 * esp_lcd_panel_io_rx_param() is not used here because it waits forever when the panel does not answer. */
static esp_err_t rd(uint8_t cmd, uint8_t *out, size_t len)
{
    dsi_host_dev_t *host = MIPI_DSI_LL_GET_HOST(0);
    mipi_dsi_host_ll_enable_bta(host, true);
    mipi_dsi_host_ll_gen_set_rx_vcid(host, 0);
    while (!mipi_dsi_host_ll_gen_is_read_fifo_empty(host)) {
        (void)mipi_dsi_host_ll_gen_read_payload_fifo(host);
    }
    ESP_RETURN_ON_FALSE(wait_idle(host, 30000), ESP_ERR_TIMEOUT, TAG, "DSI host busy");
    mipi_dsi_host_ll_gen_set_packet_header(host, 0, MIPI_DSI_DT_SET_MAXIMUM_RETURN_PKT, 0, len);
    ESP_RETURN_ON_FALSE(wait_idle(host, 30000), ESP_ERR_TIMEOUT, TAG, "DSI host busy");
    esp_rom_delay_us(150);
    mipi_dsi_host_ll_gen_set_packet_header(host, 0, MIPI_DSI_DT_DCS_READ_0, 0, cmd);
    for (int i = 0; i < 3000; i++) {
        esp_rom_delay_us(10);
        if (!host_idle(host) || mipi_dsi_host_ll_gen_is_read_fifo_empty(host)) {
            continue;
        }
        uint32_t v = mipi_dsi_host_ll_gen_read_payload_fifo(host);
        for (size_t k = 0; k < len && k < 4; k++) {
            out[k] = (uint8_t)(v >> (8 * k));
        }
        esp_rom_delay_us(100);
        return ESP_OK;
    }
    return ESP_ERR_TIMEOUT;
}

static void release_all(void)
{
    if (s_isr_installed) {
        gpio_isr_handler_remove(P4_LINK_PIN_TE);
    }
    if (s_panel) {
        esp_lcd_panel_del(s_panel);
        s_panel = NULL;
        s_fb = NULL;
        s_other = NULL;
    }
    if (s_io) {
        esp_lcd_panel_io_del(s_io);
        s_io = NULL;
    }
    if (s_bus) {
        esp_lcd_del_dsi_bus(s_bus);
        s_bus = NULL;
    }
    gpio_set_level(P4_LINK_PIN_RST, 0);
    if (s_ldo) {
        esp_ldo_release_channel(s_ldo);
        s_ldo = NULL;
    }
    gpio_set_level(F33_VCI_EN, 0);
    delay_ms(20);
    gpio_set_level(F33_IO_EN, 0);
    delay_ms(30);
}

esp_err_t p4_link_panel_start(esp_lcd_panel_handle_t *panel, uint8_t **fb)
{
    return p4_link_panel_start_timing(&s_default_timing, panel, fb);
}

esp_err_t p4_link_panel_start_timing(const p4_link_timing_t *t, esp_lcd_panel_handle_t *panel, uint8_t **fb)
{
    esp_err_t ret = ESP_OK;
    ESP_RETURN_ON_FALSE(!s_panel, ESP_ERR_INVALID_STATE, TAG, "already started");
    ESP_RETURN_ON_FALSE(t && t->clk_div && t->lane_mbps, ESP_ERR_INVALID_ARG, TAG, "timing");
    /* pixel clocks per frame * clk_div / 240 MHz */
    s_frame_ns = (uint32_t)((uint64_t)(P4_LINK_LINE_PIXELS + t->hsw + t->hbp + t->hfp) *
                            (P4_LINK_V_RES + t->vsw + t->vbp + t->vfp) * t->clk_div * 25 / 6);
    s_host_flags = 0;
    ESP_LOGI(TAG, "video timing: lane %u Mbit/s, pixel clock 240/%u MHz, %u.%02u frames per second", t->lane_mbps,
             t->clk_div, (unsigned)(1000000000 / s_frame_ns), (unsigned)(100000000000ULL / s_frame_ns % 100));

    /* Converter off and panel in reset first, and long enough for ELVDD/ELVSS to discharge after a warm restart. */
    gpio_set_level(P4_LINK_PIN_CTRL, 0);
    gpio_set_level(P4_LINK_PIN_RST, 0);
    gpio_set_level(F33_ARM, 0);
    gpio_set_level(F33_IO_EN, 0);
    gpio_set_level(F33_VCI_EN, 0);
    const gpio_config_t out = {
        .pin_bit_mask = BIT64(P4_LINK_PIN_CTRL) | BIT64(P4_LINK_PIN_RST) |
                        BIT64(F33_ARM) | BIT64(F33_IO_EN) | BIT64(F33_VCI_EN),
        .mode = GPIO_MODE_OUTPUT,
    };
    ESP_RETURN_ON_ERROR(gpio_config(&out), TAG, "output pins");
    gpio_set_level(P4_LINK_PIN_CTRL, 0);
    gpio_set_level(P4_LINK_PIN_RST, 0);
    bias_off();
    gpio_set_level(F33_VCI_EN, 0);
    gpio_set_level(F33_IO_EN, 0);
    const gpio_config_t in = {
        .pin_bit_mask = BIT64(P4_LINK_PIN_TE),
        .mode = GPIO_MODE_INPUT,
        .pull_down_en = GPIO_PULLDOWN_ENABLE,
        .intr_type = GPIO_INTR_ANYEDGE,
    };
    ESP_RETURN_ON_ERROR(gpio_config(&in), TAG, "TE pin");
    if (!s_isr_installed) {
        esp_err_t e = gpio_install_isr_service(0);
        ESP_RETURN_ON_FALSE(e == ESP_OK || e == ESP_ERR_INVALID_STATE, e, TAG, "GPIO ISR service");
        s_isr_installed = true;
    }
    ESP_RETURN_ON_ERROR(gpio_isr_handler_add(P4_LINK_PIN_TE, te_isr, NULL), TAG, "TE interrupt");
    delay_ms(100);

    ESP_GOTO_ON_ERROR(gpio_set_level(F33_IO_EN, 1), err, TAG, "panel IO");
    delay_ms(20);
    ESP_GOTO_ON_ERROR(gpio_set_level(F33_VCI_EN, 1), err, TAG, "panel analog");
    delay_ms(20);
    const esp_ldo_channel_config_t ldo = {.chan_id = PHY_LDO_CHAN, .voltage_mv = PHY_LDO_MV};
    ESP_GOTO_ON_ERROR(esp_ldo_acquire_channel(&ldo, &s_ldo), err, TAG, "PHY LDO");

    const esp_lcd_dsi_bus_config_t bus = {
        .bus_id = 0,
        .num_data_lanes = 1,
        .lane_bit_rate_mbps = t->lane_mbps,
    };
    ESP_GOTO_ON_ERROR(esp_lcd_new_dsi_bus(&bus, &s_bus), err, TAG, "DSI bus");
    if (t->hs2lp && t->lp2hs) {
        /* the clock lane keeps esp_lcd's values */
        mipi_dsi_phy_ll_set_switch_time(MIPI_DSI_LL_GET_HOST(0), t->hs2lp, t->lp2hs, 46, 128);
    }
    const esp_lcd_dbi_io_config_t dbi = {.virtual_channel = 0, .lcd_cmd_bits = 8, .lcd_param_bits = 8};
    ESP_GOTO_ON_ERROR(esp_lcd_new_panel_io_dbi(s_bus, &dbi, &s_io), err, TAG, "DBI IO");
    const esp_lcd_dpi_panel_config_t dpi = {
        .virtual_channel = 0,
        .dpi_clk_src = MIPI_DSI_DPI_CLK_SRC_DEFAULT,
        .dpi_clock_freq_mhz = 240.0f / (float)t->clk_div,
        .in_color_format = LCD_COLOR_FMT_RGB888,
        .out_color_format = LCD_COLOR_FMT_RGB888,
        .num_fbs = 2,
        .video_timing = {
            .h_size = P4_LINK_LINE_PIXELS,
            .v_size = P4_LINK_V_RES,
            .hsync_pulse_width = t->hsw,
            .hsync_back_porch = t->hbp,
            .hsync_front_porch = t->hfp,
            .vsync_pulse_width = t->vsw,
            .vsync_back_porch = t->vbp,
            .vsync_front_porch = t->vfp,
        },
    };
    ESP_GOTO_ON_ERROR(esp_lcd_new_panel_dpi(s_bus, &dpi, &s_panel), err, TAG, "DPI panel");
    void *fb0 = NULL, *fb1 = NULL;
    ESP_GOTO_ON_ERROR(esp_lcd_dpi_panel_get_frame_buffer(s_panel, 2, &fb0, &fb1), err, TAG, "frame buffer");
    s_fb = fb0;
    s_other = fb1;
#if P4_LINK_MARGIN_MARKERS
    for (int k = 0; k < 2; k++) {
        uint8_t *b = k ? fb1 : fb0;
        for (int y = 0; y < P4_LINK_V_RES; y++) {
            uint8_t *line = b + (size_t)y * P4_LINK_LINE_PIXELS * P4_LINK_BYTES_PER_PIXEL;
            for (int x = 0; x < P4_LINK_X0; x++) {
                line[x * 3 + 2] = 0x60; /* red */
            }
            for (int x = P4_LINK_X0 + P4_LINK_H_RES; x < P4_LINK_LINE_PIXELS; x++) {
                line[x * 3] = 0x60; /* blue */
            }
        }
    }
#endif
    if (!s_frame) {
        s_frame = xSemaphoreCreateBinary();
    }
    ESP_GOTO_ON_FALSE(s_frame, ESP_ERR_NO_MEM, err, TAG, "semaphore");
    const esp_lcd_dpi_panel_event_callbacks_t cbs = {.on_frame_buf_complete = frame_done};
    ESP_GOTO_ON_ERROR(esp_lcd_dpi_panel_register_event_callbacks(s_panel, &cbs, NULL), err, TAG, "frame event");

    /* Reset */
    gpio_set_level(P4_LINK_PIN_RST, 0);
    delay_ms(20);
    gpio_set_level(P4_LINK_PIN_RST, 1);
    delay_ms(150);

    /* Identify: RM69330 answers 04h with 00 80 00 and 0Ah with 08h after reset */
    uint8_t id[3] = {0}, st = 0, dm = 0;
    ESP_GOTO_ON_ERROR(rd(0x04, id, 3), err, TAG, "no answer from the panel (check F33 J1 seating, VIO and VCI)");
    rd(0x0a, &st, 1);
    ESP_LOGI(TAG, "panel ID %02X %02X %02X, power mode %02X after reset", id[0], id[1], id[2], st);
    ESP_GOTO_ON_FALSE(id[0] == 0x00 && id[1] == 0x80 && id[2] == 0x00, ESP_ERR_NOT_FOUND, err, TAG, "unexpected panel ID");

    /* Init: C2h = 0Bh, then the vendor list (4.01code.txt), TE on, Sleep Out */
    ESP_GOTO_ON_ERROR(tx(0xc2, (const uint8_t[]){0x0b}, 1), err, TAG, "panel transaction");
    ESP_GOTO_ON_ERROR(tx(0x2a, (const uint8_t[]){0x00, 0x18, 0x00, 0xd7}, 4), err, TAG, "panel transaction");
    ESP_GOTO_ON_ERROR(tx(0x2b, (const uint8_t[]){0x00, 0x00, 0x03, 0xbf}, 4), err, TAG, "panel transaction");
    ESP_GOTO_ON_ERROR(tx(0x53, (const uint8_t[]){0x20}, 1), err, TAG, "panel transaction");
    ESP_GOTO_ON_ERROR(tx(0x51, (const uint8_t[]){0xff}, 1), err, TAG, "panel transaction");
    ESP_GOTO_ON_ERROR(tx(0x35, (const uint8_t[]){0x00}, 1), err, TAG, "panel transaction");
    ESP_GOTO_ON_ERROR(tx(0x11, NULL, 0), err, TAG, "panel transaction");
    delay_ms(120);
    ESP_GOTO_ON_ERROR(rd(0x0a, &st, 1), err, TAG, "panel transaction");
    ESP_GOTO_ON_ERROR(rd(0xc2, &dm, 1), err, TAG, "panel transaction");
    ESP_LOGI(TAG, "after Sleep Out: power mode %02X (expect 98), C2 %02X (expect 0B)", st, dm);
    ESP_GOTO_ON_FALSE(st == 0x98 && dm == 0x0b, ESP_ERR_INVALID_RESPONSE, err, TAG,
                      "booster did not start - was the OLED supply already on before Sleep Out?");

    /* Video stream, then Display On (sent as a low-power command inside the stream) */
    ESP_GOTO_ON_ERROR(esp_lcd_panel_init(s_panel), err, TAG, "start video");
    delay_ms(115);
    ESP_GOTO_ON_ERROR(tx(0x29, NULL, 0), err, TAG, "panel transaction");
    const uint32_t te0 = s_te_count;
    uint32_t te = 0;
    for (int i = 0; i < 50 && te < 4; i++) {
        vTaskDelay(pdMS_TO_TICKS(10) + 1);
        te = s_te_count - te0;
    }
    ESP_LOGI(TAG, "Display On sent, %u TE pulses seen", (unsigned)te);
    ESP_GOTO_ON_FALSE(f33_ready(st, dm, te), ESP_ERR_INVALID_RESPONSE, err, TAG, "panel is not scanning (no TE) - OLED supply stays off");

    /* Only now the OLED supply */
    bias_on();
    ESP_LOGI(TAG, "OLED supply on (ELVDD +4.6 V, ELVSS -3.0 V)");
    *panel = s_panel;
    *fb = s_fb;
    return ESP_OK;
err:
    bias_off();
    release_all();
    return ret;
}

esp_err_t p4_link_panel_flush(int y0, int y1)
{
    ESP_RETURN_ON_FALSE(s_panel, ESP_ERR_INVALID_STATE, TAG, "not started");
    return esp_lcd_panel_draw_bitmap(s_panel, 0, y0, P4_LINK_LINE_PIXELS, y1, s_fb);
}

uint8_t *p4_link_panel_back_buffer(void)
{
    return s_other;
}

bool p4_link_panel_wait_frame(uint32_t ms)
{
    return s_frame && xSemaphoreTake(s_frame, pdMS_TO_TICKS(ms)) == pdTRUE;
}

esp_err_t p4_link_panel_present(void)
{
    ESP_RETURN_ON_FALSE(s_panel, ESP_ERR_INVALID_STATE, TAG, "not started");
    /* a pointer to one of the driver's own buffers: cache write-back, and the stream reads it from the next frame on */
    ESP_RETURN_ON_ERROR(esp_lcd_panel_draw_bitmap(s_panel, 0, 0, P4_LINK_LINE_PIXELS, P4_LINK_V_RES, s_other), TAG, "present");
    uint8_t *shown = s_other;
    s_other = s_fb;
    s_fb = shown;
    /* the buffer shown until now is free only after the next frame boundary */
    xSemaphoreTake(s_frame, 0);
    xSemaphoreTake(s_frame, pdMS_TO_TICKS(100));
    return ESP_OK;
}

esp_err_t p4_link_panel_set_brightness(uint8_t level)
{
    ESP_RETURN_ON_FALSE(s_panel, ESP_ERR_INVALID_STATE, TAG, "not started");
    return tx(0x51, &level, 1);
}

esp_err_t p4_link_panel_link_report(p4_link_report_t *r)
{
    ESP_RETURN_ON_FALSE(s_panel && r, ESP_ERR_INVALID_STATE, TAG, "not started");
    dsi_host_dev_t *host = MIPI_DSI_LL_GET_HOST(0);
    memset(r, 0, sizeof *r);
    bias_off();
    delay_ms(60);
    /* reads need the host in command mode (esp_lcd's own read does the same): the stream ends here */
    mipi_dsi_host_ll_enable_video_mode(host, false);
    delay_ms(30);
    r->ack_before = host->int_st0.val; /* reading clears it */
    const esp_err_t e1 = rd(0x0e, &r->signal, 1);
    const esp_err_t e2 = rd(0x05, &r->errors, 1);
    const esp_err_t e3 = rd(0x0a, &r->power, 1);
    r->ack = host->int_st0.val;
    r->host = p4_link_panel_host_flags();
    r->answered = e1 == ESP_OK && e2 == ESP_OK && e3 == ESP_OK;
    return ESP_OK;
}

esp_err_t p4_link_panel_stop(void)
{
    ESP_RETURN_ON_FALSE(s_panel, ESP_ERR_INVALID_STATE, TAG, "not started");
    bias_off();
    delay_ms(60);
    tx(0x28, NULL, 0);
    delay_ms(40);
    tx(0x10, NULL, 0);
    delay_ms(120);
    release_all();
    return ESP_OK;
}
