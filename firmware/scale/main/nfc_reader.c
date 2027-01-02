// SPDX-License-Identifier: Apache-2.0
// On-board PN7160A1HN NFC reader driver for Float C5.3 (U16, I2C=0x28, VEN=GPIO5, no N_PWR_EN).
#include "nfc_reader.h"
#include "tag.h"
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
#include <stdatomic.h>
#include <string.h>

extern const uint8_t catalog[] asm("_binary_float_flavor_bin_start");
static uint8_t *picture;
static tinfl_decompressor *inflate_state;
static i2c_master_dev_handle_t device;
static TaskHandle_t worker;
enum { IDLE, SCANNING, READY, INVALID, CANCEL };
static atomic_int state;
static atomic_uint bound_bean_id;
static int64_t expires, release_limit;
static bool pressed, captured;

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
    // PN7160 supports separate NCI header and payload reads.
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
    // C5.3 U16 has external 2k pull-ups R164/R165 to V33 and no separate power switch; VEN gates RF/core.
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
            /* Clean VEN low->high reset pulse per PN7160 datasheet (>= 10 ms low, >= 10 ms high). */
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
static bool unpack(unsigned id)
{
    if (id < 1 || id > 73) return false;
    size_t n = art_offsets[id] - art_offsets[id - 1], used = n, out = ART_LIMIT;
    tinfl_init(inflate_state);
    tinfl_status rc = tinfl_decompress(inflate_state, catalog + art_offsets[id - 1], &used, picture, picture, &out,
          TINFL_FLAG_PARSE_ZLIB_HEADER | TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF);
    if (rc != TINFL_STATUS_DONE || used != n || out < 16 || memcmp(picture, "P4FA\1\1", 6)) return false;
    size_t w = picture[8] + 256u * picture[9], h = picture[10] + 256u * picture[11];
    return w && h && w <= 1024 && h <= 1024 && 16 + 4 * w * h == out;
}
static void scan_task(void *arg)
{
    (void)arg;
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        unsigned id = scan_once();
        bool ok = unpack(id);
        int result = ok ? READY : INVALID;
        if (ok) {
            atomic_store(&bound_bean_id, id);
            c53_audio_play(C53_CUE_NFC_OK);
        }
        int expected = SCANNING;
        if (!atomic_compare_exchange_strong(&state, &expected, result)) atomic_store(&state, IDLE);
        ESP_LOGI("nfc", "reader off; catalog id %u (ok=%d)", id, ok);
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
    picture = heap_caps_malloc(ART_LIMIT, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    inflate_state = heap_caps_malloc(sizeof(*inflate_state), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!picture || !inflate_state || xTaskCreate(scan_task, "bean", 6144, NULL, 2, &worker) != pdPASS) {
        ESP_LOGE("nfc", "scan unavailable");
        worker = NULL;
    }
}
bool reader_idle(void) { return atomic_load(&state) == IDLE; }
bool reader_showing_card(void) { return atomic_load(&state) == READY; }
uint8_t reader_bean_id(void) { return (uint8_t)atomic_load(&bound_bean_id); }

bool reader_dismiss_card(void)
{
    int s = atomic_load(&state);
    if (s == READY || s == INVALID) {
        expires = 0;
        atomic_store(&state, IDLE);
        fx_reader_dirty();
        return true;
    }
    return false;
}

void reader_update(bool free_to_scan)
{
    int s = atomic_load(&state);
    if (release_limit && s == IDLE) {
        if (esp_timer_get_time() >= release_limit) release_limit = 0;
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
    if (s == READY || s == INVALID) {
        if (!expires) expires = esp_timer_get_time() + (s == READY ? 6000000 : 900000);
        if (!free_to_scan || esp_timer_get_time() >= expires) {
            expires = 0;
            atomic_store(&state, IDLE);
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
    if (s != READY && s != SCANNING && s != INVALID) return;
    fx_reader_dirty();
    if (s != READY) {
        int cx = FX_W / 2;
        for (int x = -40; x <= 40; x++)
            for (int y = 7; y < 11; y++) {
                uint8_t *p = fx_column(frame, cx + x) + 3 * y;
                p[0] = s == SCANNING ? 135 : 35;
                p[1] = s == SCANNING ? 204 : 60;
                p[2] = s == SCANNING ? 76 : 237;
            }
        return;
    }
    unsigned w = picture[8] + 256u * picture[9], h = picture[10] + 256u * picture[11];
    unsigned height = FX_H - 4, width = (w * height + h / 2) / h;
    if (width > FX_W) { width = FX_W; height = h * width / w; }
    for (unsigned x = 0; x < FX_W; x++) {
        uint8_t *p = fx_column(frame, x);
        memset(p, 0, 3 * FX_H);
        unsigned u = x - (FX_W - width) / 2;
        if (u >= width) continue;
        for (unsigned y = 0; y < height; y++) {
            const uint8_t *q = picture + 16 + 4 * ((y * h / height) * w + u * w / width);
            uint8_t *v = p + 3 * ((FX_H + height) / 2 - 1 - y);
            for (unsigned c = 0; c < 3; c++) v[c] = (q[c] * q[3] + 127) / 255;
        }
    }
}
