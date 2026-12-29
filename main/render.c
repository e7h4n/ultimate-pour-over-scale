/* SPDX-License-Identifier: Apache-2.0
 * Shared by the scale and the RAM benchmarks. Each pass ends at a barrier
 * so the next pass sees the complete output of both cores. */
#include "render.h"
#include "p4_link_panel.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

_Static_assert(FX_H == P4_LINK_H_RES && FX_W == P4_LINK_V_RES && FX_LINE_BYTES == P4_LINK_LINE_PIXELS * 3 &&
                   P4_LINK_X0 == 24, "fx.h and p4_link_panel.h describe the same frame buffer");

static TaskHandle_t s_worker;
static SemaphoreHandle_t s_done;
static volatile int s_job_pass;
static uint8_t *volatile s_job_fb;
static _Alignas(16) uint8_t draw_arena[FX_SHARED_BYTES];

static void worker(void *arg)
{
    (void)arg;
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        fx_work(s_job_pass, 1, 2, s_job_fb);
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

const char *const render_stage_names[] = {"idle", "brew", "result", "result+tds", "off"};

render_stage_t render_stage(bool on, const fx_input_t *in)
{
    if (!on) {
        return ST_OFF;
    }
    return in->mode == FX_BREW ? ST_BREW : in->mode == FX_DONE ? (in->tds > 0 ? ST_RESULT_TDS : ST_RESULT) : ST_IDLE;
}

bool render_init(void)
{
    const fx_alloc_t alloc = {get_fast, get_big};
    return fx_init(&alloc);
}

bool render_start_worker(void)
{
    s_done = xSemaphoreCreateBinary();
    if (!s_done) return false;
    return xTaskCreatePinnedToCore(worker, "fx1", 6144, NULL, uxTaskPriorityGet(NULL), &s_worker, 1) == pdPASS;
}

uint32_t render_frame(const fx_input_t *in, uint32_t *update_us)
{
    const int64_t start = esp_timer_get_time();
    uint8_t *back = p4_link_panel_back_buffer();
    if (in) {
        fx_target(back);
        fx_update(in);
        if (update_us) *update_us = (uint32_t)(esp_timer_get_time() - start);
        for (int pass = 0; pass < FX_PASSES; ++pass) {
            s_job_pass = pass;
            s_job_fb = back;
            xTaskNotifyGive(s_worker);
            fx_work(pass, 0, 2, back);
            xSemaphoreTake(s_done, portMAX_DELAY);
        }
    } else {
        fx_black(back);
        if (update_us) *update_us = 0;
    }
    return (uint32_t)(esp_timer_get_time() - start);
}
