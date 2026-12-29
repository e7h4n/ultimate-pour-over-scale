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

// Standalone dual-core RAM benchmark. No flash build, no CPU changes outside IDF PM.
#include "scenario.h"
#include "bench_clock.h"
void fx_bench_reset(void);
#include "stats.h"
#include "esp_pm.h"
#include "esp_rom_sys.h"
#include "soc/rtc.h"

#if !CONFIG_APP_BUILD_TYPE_RAM || !CONFIG_PM_ENABLE || CONFIG_PM_DFS_INIT_AUTO || defined(CONFIG_FLOAT_UART1)
#error Requires RAM profile, explicit PM and console only
#endif
#if CONFIG_SPIRAM_SPEED == 200
static const unsigned levels[] = {400, 200};
#elif CONFIG_SPIRAM_SPEED == 80
static const unsigned levels[] = {200, 100};
#else
#error Unsupported PSRAM profile
#endif
#define RELEASE_POLLS 3   /* pictures without a finger before its button counts as let go */
_Static_assert(FX_H == P4_LINK_H_RES && FX_W == P4_LINK_V_RES && FX_LINE_BYTES == P4_LINK_LINE_PIXELS * 3 &&
                   P4_LINK_X0 == 24, "fx.h and p4_link_panel.h describe the same frame buffer");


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

static EXT_RAM_BSS_ATTR stats_t phases[ST_OFF + 1];

static bool present_frame(bool on, const fx_input_t *in, unsigned *draw, unsigned prev)
{
    const int fx = 0;
    const int64_t t0 = esp_timer_get_time();
    uint8_t *back = p4_link_panel_back_buffer();
    if (on) {
        fx_target(back);
        fx_update(fx, in);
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
    *draw = (unsigned)(esp_timer_get_time() - t0);
    // For the optional 30 fps comparison the display continues at 60.3 Hz.
    // Present at the second boundary, unless the first passed during drawing.
    if (TARGET_STRIDE == 2 && in && p4_link_panel_frame_count()==prev) {
        if (!p4_link_panel_wait_frame(100) || p4_link_panel_frame_count()==prev) return false;
    }
    return p4_link_panel_present() == ESP_OK;
}

static unsigned cpu_mhz(void)
{
    rtc_cpu_freq_config_t cur;
    rtc_clk_cpu_freq_get_config(&cur);
    return cur.freq_mhz;
}

static bool lock_clock(unsigned mhz)
{
    const esp_pm_config_t cfg = {
        .min_freq_mhz = mhz, .max_freq_mhz = mhz, .light_sleep_enable = false
    };
    return esp_pm_configure(&cfg) == ESP_OK && cpu_mhz() == mhz;
}

static bool run_window(unsigned mhz)
{
    fx_bench_reset();
    memset(phases, 0, sizeof phases);
    scale_init(&scale, dose_begin(), 123);
    unsigned io_errors = gt9886_errors(), pairs = 0, late = 0, worst_lag = 0;
    unsigned frames = 0, flags = 0, bad_clock = 0, missed = 0;
    unsigned black_at = 0;
    bool got_tds = false, events_ok = true, physical_contact = false, tared = false;
    int finger = 0, up = 0;
    const float period = p4_link_panel_frame_ns() * 1e-9f;
    // Prime both buffers. Counting begins at the end of a real frame.
    unsigned unused;
    for (int i=0; i<12; i++) {
        if (!present_frame(false, NULL, &unused, 0)) return false;
    }
    esp_rom_printf("FLOAT BEGIN cpu=%u psram=%u stride=%u budget_us=%u length_ms=105000\n", mhz, CONFIG_SPIRAM_SPEED, TARGET_STRIDE, BUDGET_US);
    if (!present_frame(false, NULL, &unused, 0)) return false;
    const unsigned f0 = p4_link_panel_frame_count(), te0 = p4_link_panel_te_count();
    unsigned prev = f0, stride = TARGET_STRIDE;
    const int64_t start = esp_timer_get_time();
    int64_t last = start;
    while (last - start < RUN_US) {
        const unsigned us = (unsigned)(last - start);
        while (pairs < PAIRS && pairs * PERIOD_US <= us) {
            unsigned lag = us - pairs * PERIOD_US;
            if (lag > worst_lag) worst_lag = lag;
            if (lag >= PERIOD_US) late++;
            if (!sample_at(start, (int)pairs)) return false;
            pairs++;
        }
        inputs_poll(&scale);
        if (link_stop()) return false;
        if (us >= 88000000 && !got_tds) {
            got_tds = scale_tds(&scale, (packet_t){TDS, scale_waiting(&scale), 1300, 0});
            if (!got_tds || scale.water != 25500 || scale.out != 22220) events_ok = false;
        }
        uint16_t ty;
        if (gt9886_touched(NULL, &ty)) physical_contact = true;
        const int side = hand((int)(us / 1000));
        if (side) {
            if (!finger) finger = side;
            up = 0;
        } else if (finger && ++up >= RELEASE_POLLS) finger = 0;
        float dt = stride * period;
        if (dt > 0.1f) dt = 0.1f;
        dose_poll(&scale.f);
        fx_input_t in;
        const bool on = scale_frame(&scale, esp_timer_get_time(), (prev-f0)*period, dt, finger, &in);
        inputs_sync(&scale);
        if (in.tared && us < 10000000 && scale.f.zero == 15.f) tared = true;
        if (!scale.online || scale.interrupted) events_ok = false;
        const int stage = state_of(on, &in);
        if (!on && !black_at) black_at = us;
        if ((us >= 12000000 && us < 80000000 && stage != ST_BREW) ||
            (us >= 82500000 && us < 88000000 && stage != ST_RESULT) ||
            (us >= 89000000 && us < 97000000 && stage != ST_RESULT_TDS) ||
            (us >= 102000000 && stage != ST_OFF)) events_ok = false;
        const int64_t t = esp_timer_get_time();
        unsigned draw;
        if (!present_frame(on, &in, &draw, prev)) return false;
        const int64_t now = esp_timer_get_time();
        const unsigned f = p4_link_panel_frame_count();
        stride = f - prev;
        if (stride < TARGET_STRIDE || now - last > 250000) return false;
        record_frame(&phases[stage], draw, (unsigned)(t-last)+draw, stride);
        missed += stride - TARGET_STRIDE;
        frames++;
        prev = f;
        last = now;
        if (!(frames % 30)) {
            if (cpu_mhz() != mhz || psram_mhz() != CONFIG_SPIRAM_SPEED) bad_clock++;
            flags |= p4_link_panel_host_flags();
        }
    }
    const unsigned te = p4_link_panel_te_count() - te0, panel = prev - f0;
    flags |= p4_link_panel_host_flags();
    const unsigned span = (unsigned)(last-start);
    const unsigned touch_err = gt9886_errors() - io_errors;
    const unsigned rate = (unsigned)((uint64_t)frames * 1000000000ULL / span);
    const unsigned readback = cpu_mhz(), memory = psram_mhz();
    bool sound = events_ok && tared && got_tds && pairs == PAIRS && !late &&
                 !touch_err && !physical_contact && !bad_clock && readback == mhz &&
                 memory == CONFIG_SPIRAM_SPEED && !flags && te <= panel+1 && panel <= te+1;
    bool smooth = !missed && rate >= 60000 / TARGET_STRIDE;
    esp_rom_printf("\nFLOAT END cpu=%u psram=%u span_us=%u frames=%u fps_milli=%u panel=%u te=%u missed=%u\n",
                   mhz, CONFIG_SPIRAM_SPEED, span, frames, rate, panel, te, missed);
    for (int i=0; i<=ST_OFF; ++i) {
        const stats_t *s = &phases[i];
        unsigned d = p99(s->draw,s->frames,s->max_draw);
        if (!s->frames) sound = false;
        if (i != ST_OFF && d > BUDGET_US) smooth = false;
        esp_rom_printf("FLOAT STAGE name=%s frames=%u missed=%u worst_stride=%u draw99_us=%u draw_max_us=%u over_budget=%u ready99_us=%u ready_max_us=%u\n",
                       s_state_names[i],s->frames,s->missed,s->worst_stride,d,s->max_draw,s->slow,
                       p99(s->ready,s->frames,s->max_ready),s->max_ready);
    }
    esp_rom_printf("FLOAT CHECK readback=%u ps_readback=%u bad_clk=%u flags=%u touch_err=%u contact=%u pairs=%u late=%u lag_max_us=%u events=%u tare=%u tds=%u black_us=%u min_internal=%u\n",
                   readback, memory, bad_clock, flags, touch_err, (unsigned)physical_contact, pairs, late, worst_lag,
                   (unsigned)events_ok, (unsigned)tared, (unsigned)got_tds, black_at,
                   (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL));
    esp_rom_printf("FLOAT SCORE cpu=%u psram=%u stride=%u status=%s\n",mhz, CONFIG_SPIRAM_SPEED,TARGET_STRIDE,
                   !sound ? "INVALID" : smooth ? "PASS" : "SLOW");
    return true;
}

static bool sweep(void)
{
    const fx_alloc_t alloc = {get_fast, get_big};
    if (!fx_init(&alloc)) return false;
    inputs_init();
    s_done = xSemaphoreCreateBinary();
    if (!s_done || xTaskCreatePinnedToCore(worker,"fx1",6144,NULL,uxTaskPriorityGet(NULL),&s_worker,1) != pdPASS)
        return false;
    for (unsigned i=0; i<sizeof levels/sizeof levels[0]; ++i) {
        unsigned mhz = levels[i];
        if (!lock_clock(mhz) || psram_mhz()!=CONFIG_SPIRAM_SPEED) {
            esp_rom_printf("FLOAT CLOCK_FAIL target=%u got=%u ps_readback=%u\n",mhz,cpu_mhz(),psram_mhz());
            return false;
        }
        esp_lcd_panel_handle_t panel = NULL;
        uint8_t *fb = NULL;
        if (p4_link_panel_start(&panel,&fb) != ESP_OK) return false;
        bool ok = (i || gt9886_start()==ESP_OK) && cpu_mhz()==mhz && run_window(mhz);
        // Release DSI and its frequency lock before changing the PM configuration.
        if (p4_link_panel_stop()!=ESP_OK || !ok) return false;
        // Separate externally measurable reference. CPU awake, no display or touch polling.
        esp_rom_printf("FLOAT REST cpu=%u psram=%u panel=stopped sleep=0 length_ms=8000\n",
                       mhz, CONFIG_SPIRAM_SPEED);
        for (int j=0; j<80; ++j) {
            vTaskDelay(pdMS_TO_TICKS(100));
            inputs_poll(&scale);
            if (link_stop()) return false;
        }
        esp_rom_printf("FLOAT REST_END cpu=%u\n", mhz);
    }
    return true;
}

static void run_scale(void *arg)
{
    (void)arg;
    bool ok = sweep();
    esp_rom_printf("FLOAT %s\n", ok ? "COMPLETE" : "ABORT");
    vTaskDelete(NULL);
}

void app_main(void)
{
    if (xTaskCreatePinnedToCore(run_scale,"fx0",12288,NULL,5,NULL,0)!=pdPASS)
        esp_rom_printf("FLOAT ABORT no task memory\n");
}
