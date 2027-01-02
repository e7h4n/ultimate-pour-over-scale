/* SPDX-License-Identifier: Apache-2.0
 * Float C5.3 NS4168 I2S Class-D Speaker Driver (BCLK=11, LRCLK=12, SDATA=13, CTRL=14).
 *
 * NS4168 CTRL pin behavior:
 *   LOW  (0 V)   -> Shutdown (< 1 uA)
 *   HIGH (3.3 V) -> Active, selects LEFT I2S channel
 *
 * Pop-free gating: keep AMP_EN LOW when idle; stream 6 ms silence before raising AMP_EN
 * and 6 ms silence before lowering AMP_EN. Soft raised-cosine enveloped sine harmonics
 * match Float's quiet, understated industrial design.
 */
#include "c53_audio.h"
#include <math.h>
#include <string.h>

#ifdef ESP_PLATFORM
#include "../../../pcb/C5.3/Firmware/f33_pins.h"
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

#define AUDIO_SR        16000
#define AUDIO_CHUNK     256
#define AUDIO_GAIN      5200.0f  /* ~-16 dBFS gentle desktop loudness */
#define AUDIO_PI2       6.28318530718f

static const char *TAG = "c53_aud";
static i2s_chan_handle_t s_tx;
static QueueHandle_t s_q;
static SemaphoreHandle_t s_stopped;
static volatile bool s_muted;
static bool s_ready;

typedef struct {
    float f0_hz;
    float f1_hz;
    uint16_t dur_ms;
    uint16_t gap_ms;
    float gain;
} note_t;

static void write_silence(int ms)
{
    int16_t zeros[AUDIO_CHUNK * 2];
    memset(zeros, 0, sizeof(zeros));
    int frames = (AUDIO_SR * ms) / 1000;
    while (frames > 0) {
        int n = frames > AUDIO_CHUNK ? AUDIO_CHUNK : frames;
        size_t written = 0;
        i2s_channel_write(s_tx, zeros, (size_t)n * 4, &written, pdMS_TO_TICKS(50));
        frames -= n;
    }
}

static void play_note(const note_t *nt)
{
    int total = (AUDIO_SR * nt->dur_ms) / 1000;
    if (total <= 0) return;
    int16_t buf[AUDIO_CHUNK * 2];
    float phase = 0.0f;
    int idx = 0;
    while (idx < total) {
        int n = total - idx;
        if (n > AUDIO_CHUNK) n = AUDIO_CHUNK;
        for (int i = 0; i < n; i++) {
            float u = (float)(idx + i) / (float)total;
            float hz = nt->f0_hz + (nt->f1_hz - nt->f0_hz) * u;
            /* Soft attack (12 ms) + exponential warm decay */
            float atk = (idx + i) < 192 ? (float)(idx + i) / 192.0f : 1.0f;
            float dec = expf(-3.8f * u);
            float env = atk * dec * (1.0f - u * u);
            phase += AUDIO_PI2 * hz / (float)AUDIO_SR;
            if (phase > AUDIO_PI2) phase -= AUDIO_PI2;
            /* Fundamental + subtle 2nd harmonic for warm acoustic feel */
            float s = 0.85f * sinf(phase) + 0.15f * sinf(2.0f * phase);
            int32_t v = (int32_t)(s * env * AUDIO_GAIN * nt->gain);
            if (v > 32767) v = 32767;
            if (v < -32768) v = -32768;
            buf[2 * i] = (int16_t)v;     /* Left channel (NS4168 CTRL=HIGH) */
            buf[2 * i + 1] = (int16_t)v; /* Mirror on Right */
        }
        size_t written = 0;
        i2s_channel_write(s_tx, buf, (size_t)n * 4, &written, pdMS_TO_TICKS(50));
        idx += n;
    }
    if (nt->gap_ms) write_silence(nt->gap_ms);
}

static void render_cue(c53_audio_cue_t cue)
{
    static const note_t wake[]      = {{523.25f, 523.25f, 70, 20, 0.7f}, {659.25f, 659.25f, 110, 0, 0.8f}};
    static const note_t tare[]      = {{880.0f, 660.0f, 38, 0, 0.55f}};
    static const note_t dose_lock[] = {{587.33f, 587.33f, 55, 18, 0.75f}, {880.0f, 880.0f, 110, 0, 0.85f}};
    static const note_t nfc_ok[]    = {{523.25f, 523.25f, 60, 15, 0.7f}, {659.25f, 659.25f, 60, 15, 0.75f}, {783.99f, 783.99f, 130, 0, 0.85f}};
    static const note_t brew_st[]   = {{440.0f, 660.0f, 85, 0, 0.65f}};
    static const note_t evt_mark[]  = {{740.0f, 740.0f, 35, 0, 0.45f}};
    static const note_t brew_done[] = {{783.99f, 783.99f, 90, 25, 0.8f}, {523.25f, 523.25f, 160, 0, 0.85f}};
    static const note_t tds_ok[]    = {{1046.5f, 1046.5f, 75, 20, 0.75f}, {1318.5f, 1318.5f, 140, 0, 0.8f}};
    static const note_t low_batt[]  = {{392.0f, 349.23f, 110, 45, 0.85f}, {349.23f, 311.13f, 130, 0, 0.85f}};

    const note_t *seq = NULL;
    size_t count = 0;
    switch (cue) {
    case C53_CUE_WAKE:       seq = wake;      count = sizeof(wake) / sizeof(wake[0]); break;
    case C53_CUE_TARE:       seq = tare;      count = sizeof(tare) / sizeof(tare[0]); break;
    case C53_CUE_DOSE_LOCK:  seq = dose_lock; count = sizeof(dose_lock) / sizeof(dose_lock[0]); break;
    case C53_CUE_NFC_OK:     seq = nfc_ok;    count = sizeof(nfc_ok) / sizeof(nfc_ok[0]); break;
    case C53_CUE_BREW_START: seq = brew_st;   count = sizeof(brew_st) / sizeof(brew_st[0]); break;
    case C53_CUE_EVENT_MARK: seq = evt_mark;  count = sizeof(evt_mark) / sizeof(evt_mark[0]); break;
    case C53_CUE_BREW_DONE:  seq = brew_done; count = sizeof(brew_done) / sizeof(brew_done[0]); break;
    case C53_CUE_TDS_OK:     seq = tds_ok;    count = sizeof(tds_ok) / sizeof(tds_ok[0]); break;
    case C53_CUE_LOW_BATT:   seq = low_batt;  count = sizeof(low_batt) / sizeof(low_batt[0]); break;
    default: return;
    }

    if (i2s_channel_enable(s_tx) != ESP_OK) return;
    write_silence(6);
    gpio_set_level(F33_AMP_EN, 1);
    for (size_t i = 0; i < count; i++) play_note(&seq[i]);
    write_silence(8);
    gpio_set_level(F33_AMP_EN, 0);
    i2s_channel_disable(s_tx);
}

static void audio_task(void *arg)
{
    (void)arg;
    int32_t msg = 0;
    for (;;) {
        if (xQueueReceive(s_q, &msg, portMAX_DELAY) != pdTRUE) continue;
        if (msg < 0) {
            gpio_set_level(F33_AMP_EN, 0);
            if (s_tx) {
                i2s_del_channel(s_tx);
                s_tx = NULL;
            }
            s_ready = false;
            xSemaphoreGive(s_stopped);
            vTaskDelete(NULL);
            return;
        }
        if (!s_muted && s_tx) render_cue((c53_audio_cue_t)msg);
    }
}

void c53_audio_init(void)
{
    const gpio_config_t amp = {.pin_bit_mask = 1ULL << F33_AMP_EN, .mode = GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_set_level(F33_AMP_EN, 0));
    ESP_ERROR_CHECK(gpio_config(&amp));

    i2s_chan_config_t chan_cfg = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    chan_cfg.auto_clear = true;
    if (i2s_new_channel(&chan_cfg, &s_tx, NULL) != ESP_OK) {
        ESP_LOGW(TAG, "I2S channel alloc failed; audio disabled");
        return;
    }
    i2s_std_config_t std_cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(AUDIO_SR),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED,
            .bclk = F33_I2S_CK,
            .ws   = F33_I2S_WS,
            .dout = F33_I2S_D,
            .din  = I2S_GPIO_UNUSED,
            .invert_flags = {0},
        },
    };
    if (i2s_channel_init_std_mode(s_tx, &std_cfg) != ESP_OK) {
        ESP_LOGW(TAG, "I2S std init failed; audio disabled");
        i2s_del_channel(s_tx);
        s_tx = NULL;
        return;
    }
    s_q = xQueueCreate(8, sizeof(int32_t));
    if (!s_q || xTaskCreatePinnedToCore(audio_task, "c53_aud", 4096, NULL, 3, NULL, 0) != pdPASS) {
        i2s_del_channel(s_tx);
        s_tx = NULL;
        return;
    }
    s_ready = true;
    ESP_LOGI(TAG, "NS4168 I2S ready (BCLK=%d WS=%d DOUT=%d EN=%d)",
             F33_I2S_CK, F33_I2S_WS, F33_I2S_D, F33_AMP_EN);
}

void c53_audio_play(c53_audio_cue_t cue)
{
    if (!s_ready || !s_q || s_muted || cue == C53_CUE_NONE) return;
    int32_t msg = (int32_t)cue;
    xQueueSend(s_q, &msg, 0);
}

void c53_audio_set_muted(bool muted) { s_muted = muted; }
bool c53_audio_is_muted(void) { return s_muted; }

void c53_audio_stop(void)
{
    if (!s_ready || !s_q) {
        gpio_set_level(F33_AMP_EN, 0);
        return;
    }
    s_stopped = xSemaphoreCreateBinary();
    int32_t msg = -1;
    xQueueSend(s_q, &msg, portMAX_DELAY);
    if (s_stopped) {
        xSemaphoreTake(s_stopped, pdMS_TO_TICKS(500));
        vSemaphoreDelete(s_stopped);
        s_stopped = NULL;
    }
    gpio_set_level(F33_AMP_EN, 0);
}
#else
static bool s_muted;
void c53_audio_init(void) {}
void c53_audio_play(c53_audio_cue_t cue) { (void)cue; }
void c53_audio_set_muted(bool muted) { s_muted = muted; }
bool c53_audio_is_muted(void) { return s_muted; }
void c53_audio_stop(void) {}
#endif
