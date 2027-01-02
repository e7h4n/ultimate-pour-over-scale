// SPDX-License-Identifier: Apache-2.0
// On-board PN7160A1HN NFC reader + Promo-Film Multi-Layer Floating Flavor Art Engine for Float C5.3.
#include "nfc_reader.h"
#include "tag.h"
#include "flavor_art.h"
#include "c53_power_sense.h"
#include "c53_audio.h"
#include "fx.h"
#include "../../../pcb/C5.3/Firmware/f33_pins.h"
#include "flavor_index.h"
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "miniz.h"
#include <math.h>
#include <stdatomic.h>
#include <string.h>

extern const uint8_t catalog[] asm("_binary_float_flavor_bin_start");

static uint8_t *raw_scratch;
static float *flt_scratch;
static tinfl_decompressor *inflate_state;
static fl_scene_t scene;
static i2c_master_dev_handle_t device;
static TaskHandle_t worker;

enum { IDLE, SCANNING, READY, DISMISSING, INVALID, CANCEL };
static atomic_int state;
static atomic_uint bound_bean_id;
static int64_t card_start_us, dismiss_start_us, invalid_until_us, release_limit;
static bool pressed, captured;

static void *psram_alloc(size_t bytes)
{
    return heap_caps_malloc(bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
}

static size_t decode_catalog_asset(unsigned asset_id, uint8_t *dst, size_t dst_cap, void *ctx)
{
    (void)ctx;
    if (asset_id < 1u || asset_id > ART_COUNT || !inflate_state || dst_cap < ART_LIMIT) return 0;
    size_t n = art_offsets[asset_id] - art_offsets[asset_id - 1u];
    size_t used = n, out = dst_cap;
    tinfl_init(inflate_state);
    tinfl_status rc = tinfl_decompress(
        inflate_state, catalog + art_offsets[asset_id - 1u], &used, dst, dst, &out,
        TINFL_FLAG_PARSE_ZLIB_HEADER | TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF);
    if (rc != TINFL_STATUS_DONE || used != n || out < 16 || memcmp(dst, "P4FA\1\1", 6) != 0) return 0;
    return out;
}

static bool tx(const uint8_t *data, size_t n)
{
    return atomic_load(&state) == SCANNING && i2c_master_transmit(device, data, n, 40) == ESP_OK;
}

static bool rx(uint8_t *data, unsigned ms)
{
    int64_t end = esp_timer_get_time() + 1000LL * ms;
    while (!gpio_get_level(F33_N_IRQ)) {
        if (atomic_load(&state) != SCANNING || esp_timer_get_time() >= end) return false;
        vTaskDelay(1);
    }
    return atomic_load(&state) == SCANNING && i2c_master_receive(device, data, 3, 40) == ESP_OK &&
           (!data[2] || i2c_master_receive(device, data + 3, data[2], 50) == ESP_OK);
}

static void release_bus(void)
{
    const gpio_config_t pins = {
        .pin_bit_mask = (1ULL << F33_N_IRQ) | (1ULL << F33_N_SDA) | (1ULL << F33_N_SCL),
        .mode = GPIO_MODE_INPUT,
    };
    ESP_ERROR_CHECK(gpio_config(&pins));
}

static unsigned scan_once(void)
{
    const int sys = c53_sys_mv();
    if (sys < C53_NFC_MIN_MV || sys > C53_NFC_MAX_MV) {
        ESP_LOGW("nfc", "SYS %d mV out of [%d..%d], reader left off", sys, C53_NFC_MIN_MV, C53_NFC_MAX_MV);
        return 0;
    }
    if (atomic_load(&state) != SCANNING) return 0;
    const i2c_master_bus_config_t cfg = {
        .i2c_port = -1,
        .sda_io_num = F33_N_SDA,
        .scl_io_num = F33_N_SCL,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
    };
    const i2c_device_config_t dev = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = F33_PN7160_ADDR,
        .scl_speed_hz = 100000,
    };
    i2c_master_bus_handle_t bus = NULL;
    unsigned id = 0;
    if (atomic_load(&state) == SCANNING && i2c_new_master_bus(&cfg, &bus) == ESP_OK) {
        if (i2c_master_bus_add_device(bus, &dev, &device) == ESP_OK) {
            ESP_ERROR_CHECK(gpio_set_level(F33_N_RST, 0));
            vTaskDelay(pdMS_TO_TICKS(12) + 1);
            ESP_ERROR_CHECK(gpio_set_level(F33_N_RST, 1));
            vTaskDelay(pdMS_TO_TICKS(20) + 1);
            id = pn7160_read(tx, rx);
            ESP_ERROR_CHECK(gpio_set_level(F33_N_RST, 0));
            ESP_ERROR_CHECK(i2c_master_bus_rm_device(device));
        }
        ESP_ERROR_CHECK(i2c_del_master_bus(bus));
    }
    release_bus();
    return id;
}

static bool build_card(unsigned id)
{
    if (id > TAG_RECIPE_BASE && id <= TAG_RECIPE_BASE + FL_RECIPE_COUNT) {
        return flavor_scene_build_recipe(&scene, id - TAG_RECIPE_BASE - 1u,
                                         decode_catalog_asset, NULL,
                                         raw_scratch, ART_LIMIT, flt_scratch);
    }
    if (id >= 1u && id <= ART_COUNT) {
        return flavor_scene_build_single(&scene, id,
                                         decode_catalog_asset, NULL,
                                         raw_scratch, ART_LIMIT, flt_scratch);
    }
    return false;
}

static void scan_task(void *arg)
{
    (void)arg;
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        unsigned id = scan_once();
        bool ok = build_card(id);
        int result = ok ? READY : INVALID;
        if (ok) {
            atomic_store(&bound_bean_id, id);
            card_start_us = esp_timer_get_time();
            c53_audio_play(C53_CUE_NFC_OK);
        } else {
            invalid_until_us = esp_timer_get_time() + 900000LL;
        }
        int expected = SCANNING;
        if (!atomic_compare_exchange_strong(&state, &expected, result)) atomic_store(&state, IDLE);
        ESP_LOGI("nfc", "reader off; tag id=%u layers=%d ok=%d", id, scene.layer_count, ok);
    }
}

void reader_init(void)
{
    const gpio_config_t controls = {
        .pin_bit_mask = 1ULL << F33_N_RST,
        .mode = GPIO_MODE_OUTPUT,
    };
    ESP_ERROR_CHECK(gpio_set_level(F33_N_RST, 0));
    ESP_ERROR_CHECK(gpio_config(&controls));
    release_bus();
    atomic_store(&bound_bean_id, 0);
    raw_scratch = psram_alloc(ART_LIMIT);
    flt_scratch = psram_alloc(480u * 270u * 4u * sizeof(float));
    inflate_state = psram_alloc(sizeof(*inflate_state));
    bool sc_ok = flavor_scene_init(&scene, psram_alloc);
    if (!raw_scratch || !flt_scratch || !inflate_state || !sc_ok ||
        xTaskCreate(scan_task, "bean", 8192, NULL, 2, &worker) != pdPASS) {
        ESP_LOGE("nfc", "scan unavailable (PSRAM/task alloc failed)");
        worker = NULL;
    }
}

bool reader_idle(void) { return atomic_load(&state) == IDLE; }
bool reader_showing_card(void)
{
    int s = atomic_load(&state);
    return s == READY || s == DISMISSING;
}
uint8_t reader_bean_id(void) { return (uint8_t)atomic_load(&bound_bean_id); }

bool reader_dismiss_card(void)
{
    int s = atomic_load(&state);
    if (s == READY) {
        dismiss_start_us = esp_timer_get_time();
        atomic_store(&state, DISMISSING);
        return true;
    }
    if (s == INVALID) {
        invalid_until_us = 0;
        atomic_store(&state, IDLE);
        fx_reader_dirty();
        return true;
    }
    return false;
}

void reader_update(bool free_to_scan)
{
    int s = atomic_load(&state);
    const int64_t now = esp_timer_get_time();
    if (release_limit && s == IDLE) {
        if (now >= release_limit) release_limit = 0;
        else if (free_to_scan) {
            release_limit = 0;
            atomic_store(&state, SCANNING);
            xTaskNotifyGive(worker);
        }
        return;
    }
    if (s == SCANNING && !free_to_scan) {
        if (atomic_compare_exchange_strong(&state, &s, CANCEL)) return;
    }
    if (s == INVALID) {
        if (!free_to_scan || now >= invalid_until_us) {
            invalid_until_us = 0;
            atomic_store(&state, IDLE);
            fx_reader_dirty();
        }
    } else if (s == READY) {
        int total_ms = (int)((now - card_start_us) / 1000LL);
        if (!free_to_scan) {
            dismiss_start_us = now;
            atomic_store(&state, DISMISSING);
        } else if (total_ms >= FL_ENTER_MS + FL_HOLD_MS + FL_EXIT_MS) {
            atomic_store(&state, IDLE);
            fx_reader_dirty();
        }
    } else if (s == DISMISSING) {
        if ((now - dismiss_start_us) >= (int64_t)FL_DISMISS_MS * 1000LL) {
            atomic_store(&state, IDLE);
            fx_reader_dirty();
        }
    }
}

bool reader_touch(bool down, uint16_t y, bool free_to_scan)
{
    if (down && !pressed) {
        release_limit = 0;
        captured = worker && free_to_scan && reader_idle() &&
                   y >= FX_W / 2 - 60 && y < FX_W / 2 + 60;
        if (!captured) reader_update(false);
    }
    if (!down && pressed && captured) {
        captured = false;
        release_limit = esp_timer_get_time() + 400000;
    }
    pressed = down;
    return captured;
}

void reader_overlay(uint8_t *frame)
{
    int s = atomic_load(&state);
    if (s != READY && s != DISMISSING && s != SCANNING && s != INVALID) return;
    fx_reader_dirty();

    const int64_t now = esp_timer_get_time();
    if (s == SCANNING || s == INVALID) {
        /* Refined Celadon breathing hairline while polling NFC (warm rose on invalid tag) */
        float pulse = 0.55f + 0.45f * sinf((float)(now * 1e-6) * 7.5f);
        int cx = FX_W / 2;
        int hw = (s == SCANNING) ? (int)(32 + 24 * pulse) : 36;
        for (int x = -hw; x <= hw; x++) {
            float edge = 1.0f - (float)(x < 0 ? -x : x) / (float)(hw + 1);
            float k = (edge * edge) * (s == SCANNING ? pulse : 0.85f);
            for (int y = 7; y < 10; y++) {
                uint8_t *p = fx_column(frame, cx + x) + 3 * (FX_H - 1 - y);
                p[0] = (uint8_t)((s == SCANNING ? 210 : 88) * k);
                p[1] = (uint8_t)((s == SCANNING ? 221 : 96) * k);
                p[2] = (uint8_t)((s == SCANNING ? 158 : 235) * k);
            }
        }
        return;
    }

    int total_ms = (int)((now - card_start_us) / 1000LL);
    if (s == DISMISSING) {
        int dms = (int)((now - dismiss_start_us) / 1000LL);
        flavor_render_strip(&scene, FL_PHASE_DISMISS, dms, total_ms, frame, 0, 1);
        return;
    }

    if (total_ms < FL_ENTER_MS) {
        flavor_render_strip(&scene, FL_PHASE_ENTER, total_ms, total_ms, frame, 0, 1);
    } else if (total_ms < FL_ENTER_MS + FL_HOLD_MS) {
        flavor_render_strip(&scene, FL_PHASE_HOLD, total_ms - FL_ENTER_MS, total_ms, frame, 0, 1);
    } else {
        flavor_render_strip(&scene, FL_PHASE_EXIT, total_ms - FL_ENTER_MS - FL_HOLD_MS, total_ms, frame, 0, 1);
    }
}
