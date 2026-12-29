// SPDX-License-Identifier: Apache-2.0
#include <stdatomic.h>
#include <stdbool.h>
#include "esp_heap_caps.h"
#include "esp_rom_sys.h"
#include "esp_rom_crc.h"
#include "esp_timer.h"
#include "miniz.h"
#include "driver/uart.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "p4_link_panel.h"
#include "gt9886.h"
#include "motion.h"
#if !CONFIG_APP_BUILD_TYPE_RAM
#error This is a RAM demo only.
#endif
_Static_assert(W == P4_LINK_V_RES && H == P4_LINK_H_RES && P4_LINK_BYTES_PER_PIXEL == 3, "panel layout");
enum { FIRST = 9 };
static Scene *scenes;
static atomic_uint ready;
static uint8_t *wire;
static tinfl_decompressor *dec;
static TaskHandle_t painter, owner;
static SemaphoreHandle_t logs;
static Picture pose;
static uint8_t *back;
static bool active;
#define LOG(...)                                                                                             \
    do {                                                                                                     \
        xSemaphoreTake(logs, portMAX_DELAY);                                                                 \
        esp_rom_printf(__VA_ARGS__);                                                                         \
        xSemaphoreGive(logs);                                                                                \
    } while (0)
static bool readn(void *p, int size)
{
    uint8_t *buf = p;
    while (size > 0) {
        int r = uart_read_bytes(UART_NUM_0, buf, size > 4096 ? 4096 : size, pdMS_TO_TICKS(5000));
        if (r <= 0) {
            LOG("ART FAIL rx %d left\n", size);
            return false;
        }
        buf += r;
        size -= r;
    }
    return true;
}

static bool receive(int i)
{
    uint32_t h[4];
    LOG("\nART GET %d\n", i);
    if (!readn(h, sizeof h) || h[0] != i || !h[1] || h[1] > MAX_WIRE || !h[2] || h[2] > MAX_SCENE) {
        return false;
    }
    uint8_t *d = heap_caps_malloc(h[2], MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!d || !readn(wire, h[1])) {
        return false;
    }
    tinfl_init(dec);
    size_t n = h[1], out = h[2];
    tinfl_status st = tinfl_decompress(
        dec, wire, &n, d, d, &out, TINFL_FLAG_PARSE_ZLIB_HEADER | TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF);
    if (st != TINFL_STATUS_DONE || n != h[1] || out != h[2] || esp_rom_crc32_le(0, d, out) != h[3] ||
        !bind_scene(&scenes[i], d, out)) {
        return false;
    }
    atomic_fetch_or(&ready, 1U << i);
    LOG("ART OK %d layers=%d\n", i, scenes[i].count);
    return true;
}

static void load_rest(void *unused)
{
    for (int n = 1; n < COUNT; n++) {
        int i = (FIRST + n) % COUNT;
        if (!receive(i)) {
            LOG("ART FAIL load %d\n", i);
            break;
        }
    }
    free(wire);
    free(dec);
    LOG("ART BANK mask=%x free_psram=%u\n", atomic_load(&ready),
        (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    vTaskDelete(NULL);
}

static void worker(void *unused)
{
    while (true) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        render(&pose, back, 1, 2);
        xTaskNotifyGive(owner);
    }
}

static bool animate(int i, bool enter)
{
    const int duration = enter ? ENTER : EXIT;
    const int64_t start = esp_timer_get_time();
    unsigned frames = 0, max_us = 0;
    int ms;
    do {
        int64_t before = esp_timer_get_time();
        ms = (int)((before - start) / 1000);
        if (ms > duration) {
            ms = duration;
        }
        int tick = enter ? ms : ENTER - ENTER * ms / EXIT;
        position(&pose, scenes + i, tick);
        back = p4_link_panel_back_buffer();
        xTaskNotifyGive(painter);
        render(&pose, back, 0, 2);
        if (!ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(500))) {
            return false;
        }
        unsigned us = (unsigned)(esp_timer_get_time() - before);
        if (us > max_us) {
            max_us = us;
        }
        if (p4_link_panel_present() != ESP_OK) {
            return false;
        }
        frames++;
    } while (ms < duration);
    uint32_t crc = 0;
    for (int x = 0; x < W; x++) {
        crc = esp_rom_crc32_le(crc, P4_LINK_PIXEL(back, 0, x), ROW);
    }
    LOG("ART %s %d crc=%08x frames=%u ms=%u max_us=%u TE=%u scan=%u flags=%x\n", enter ? "IN" : "OUT", i,
        (unsigned)crc, frames, (unsigned)((esp_timer_get_time() - start) / 1000), max_us,
        (unsigned)p4_link_panel_te_count(), (unsigned)p4_link_panel_frame_count(),
        (unsigned)p4_link_panel_host_flags());
    return true;
}

static void run(void)
{
    scenes = heap_caps_malloc(COUNT * sizeof(Scene), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    wire = heap_caps_malloc(MAX_WIRE, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    dec = heap_caps_malloc(sizeof(*dec), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    logs = xSemaphoreCreateMutex();
    if (!scenes || !wire || !dec || !logs) {
        return;
    }
    owner = xTaskGetCurrentTaskHandle();
    if (xTaskCreatePinnedToCore(worker, "odd_cols", 6144, NULL, 5, &painter, 1) != pdPASS) {
        return;
    }
    if (uart_driver_install(UART_NUM_0, 32768, 0, 0, NULL, 0) != ESP_OK) {
        return;
    }
    LOG("\nART READY\n");
    vTaskDelay(pdMS_TO_TICKS(250));
    if (uart_set_baudrate(UART_NUM_0, 921600) != ESP_OK) {
        return;
    }
    vTaskDelay(pdMS_TO_TICKS(300));
    if (!receive(FIRST)) {
        return;
    }
    esp_lcd_panel_handle_t panel;
    uint8_t *front;
    if (p4_link_panel_start(&panel, &front) != ESP_OK) {
        return;
    }
    if ((((uintptr_t)front | (uintptr_t)p4_link_panel_back_buffer()) & 3) != 0) {
        p4_link_panel_stop();
        return;
    }
    active = true;
    bool touch = gt9886_start() == ESP_OK;
    LOG("\nART PLAY touch=%d TE=%u scan=%u\n", touch, (unsigned)p4_link_panel_te_count(),
        (unsigned)p4_link_panel_frame_count());
    int at = FIRST, up = 3;
    bool paused = false;
    if (!animate(at, true)) {
        return;
    }
    if (xTaskCreatePinnedToCore(load_rest, "assets", 8192, NULL, 4, NULL, 0) != pdPASS) {
        return;
    }
    int64_t deadline = esp_timer_get_time() + 30LL * 60 * 1000000;
    int64_t next = esp_timer_get_time() + REST * 1000;
    while (esp_timer_get_time() < deadline) {
        uint8_t stop = 0;
        if (atomic_load(&ready) == ((1U << COUNT) - 1) && uart_read_bytes(UART_NUM_0, &stop, 1, 0) == 1 &&
            stop == '!') {
            break;
        }
        uint16_t y = 0;
        bool pressed = touch && gt9886_touched(NULL, &y);
        int dir = 0;
        if (pressed) {
            if (up >= 3) {
                if (y < W / 3) {
                    dir = -1;
                } else if (y >= 2 * W / 3) {
                    dir = 1;
                } else {
                    paused = !paused;
                    next = esp_timer_get_time() + REST * 1000;
                }
                LOG("ART TOUCH x=%u dir=%d paused=%d\n", y, dir, paused);
            }
            up = 0;
        } else if (up < 3) {
            up++;
        }
        if (!paused && !dir && !pressed && esp_timer_get_time() >= next) {
            dir = 1;
        }
        if (dir) {
            int target = at;
            unsigned mask = atomic_load(&ready);
            do {
                target = (target + dir + COUNT) % COUNT;
            } while (!(mask & (1U << target)));
            if (target == at) {
                vTaskDelay(pdMS_TO_TICKS(20));
                continue;
            }
            if (!animate(at, false)) {
                return;
            }
            vTaskDelay(pdMS_TO_TICKS(80));
            at = target;
            if (!animate(at, true)) {
                return;
            }
            next = esp_timer_get_time() + REST * 1000;
        }
        vTaskDelay(pdMS_TO_TICKS(20));
    }
    animate(at, false);
    LOG("ART END\n");
}

static void art_task(void *unused)
{
    run();
    if (active) {
        p4_link_panel_stop();
    }
    esp_rom_printf("ART EXIT\n");
    vTaskDelete(NULL);
}

void app_main(void)
{
    if (xTaskCreatePinnedToCore(art_task, "cards", 12288, NULL, 5, NULL, 0) != pdPASS) {
        esp_rom_printf("ART FAIL task\n");
    }
}
