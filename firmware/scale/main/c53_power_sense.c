/* SPDX-License-Identifier: Apache-2.0
 * Float C5.3 Battery Management & Pulsed NTC Temperature Driver.
 *
 * Hardware verified against pcb/C5.3/Main/Pins.csv:
 *   VSENSE = GPIO16 (R10=100k from RUN, R11=100k to GND -> exact 1:2 divider)
 *   NTC    = GPIO17 (J6.1 thermistor to GND, R80=10k from T_EX, C93=100nF -> tau=1 ms)
 *   T_EX   = GPIO10 (pulsed high 5 ms only during measurement -> ~0 uA average drain)
 *   PG_N   = GPIO28 (U8.6 TC4056A !STDBY, internal pull-up)
 *   CHG_N  = GPIO29 (U8.7 TC4056A !CHRG, internal pull-up)
 */
#include "c53_power_sense.h"
#include <math.h>
#include <string.h>

uint8_t c53_mv_to_soc(int32_t mv)
{
    /* 1S Li-ion piecewise-linear discharge OCV curve (3.30 V .. 4.18 V). */
    static const int32_t v_tbl[] = {3300, 3450, 3600, 3700, 3760, 3820, 3900, 3980, 4080, 4180};
    static const uint8_t p_tbl[] = {   0,    5,   15,   30,   45,   60,   75,   85,   95,  100};
    const int n = (int)(sizeof(v_tbl) / sizeof(v_tbl[0]));
    if (mv <= v_tbl[0]) return 0;
    if (mv >= v_tbl[n - 1]) return 100;
    for (int i = 1; i < n; i++) {
        if (mv <= v_tbl[i]) {
            int32_t span = v_tbl[i] - v_tbl[i - 1];
            int32_t dp = p_tbl[i] - p_tbl[i - 1];
            return (uint8_t)(p_tbl[i - 1] + ((mv - v_tbl[i - 1]) * dp + span / 2) / span);
        }
    }
    return 100;
}

c53_chg_state_t c53_decode_charger(bool pg_n, bool chg_n)
{
    if (!chg_n && pg_n) return C53_CHG_CHARGING;
    if (chg_n && !pg_n) return C53_CHG_FULL;
    if (!chg_n && !pg_n) return C53_CHG_FAULT;
    return C53_CHG_BATTERY;
}

bool c53_ntc_calc(int32_t ntc_mv, int32_t vex_mv, int32_t *ohms_out, float *temp_c_out)
{
    /* Guard open (ntc_mv ~ vex_mv) and short (ntc_mv ~ 0). */
    if (vex_mv < 2500 || vex_mv > 3600 || ntc_mv < 60 || ntc_mv > vex_mv - 60) {
        if (ohms_out) *ohms_out = -1;
        if (temp_c_out) *temp_c_out = NAN;
        return false;
    }
    float r = C53_NTC_R_SERIES * (float)ntc_mv / (float)(vex_mv - ntc_mv);
    if (r < 200.0f || r > 200000.0f) {
        if (ohms_out) *ohms_out = -1;
        if (temp_c_out) *temp_c_out = NAN;
        return false;
    }
    float inv_t = (1.0f / 298.15f) + logf(r / C53_NTC_R25) / C53_NTC_BETA;
    float tc = (1.0f / inv_t) - 273.15f;
    if (!isfinite(tc) || tc < -30.0f || tc > 125.0f) {
        if (ohms_out) *ohms_out = -1;
        if (temp_c_out) *temp_c_out = NAN;
        return false;
    }
    if (ohms_out) *ohms_out = (int32_t)lroundf(r);
    if (temp_c_out) *temp_c_out = tc;
    return true;
}

#ifdef ESP_PLATFORM
#include "../../../pcb/C5.3/Firmware/f33_pins.h"
#include "driver/gpio.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

static const char *TAG = "c53_pwr";

static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali;
static adc_unit_t s_unit;
static adc_channel_t s_ch_vsense, s_ch_ntc;
static bool s_ready, s_has_cali;
static SemaphoreHandle_t s_lock;
static c53_power_status_t s_status;
static int s_critical_streak;

static int read_channel_mv(adc_channel_t ch)
{
    if (!s_ready) return -1;
    int vals[7];
    int n = 0;
    for (int i = 0; i < 7; i++) {
        int raw = 0;
        if (adc_oneshot_read(s_adc, ch, &raw) != ESP_OK) continue;
        int mv = -1;
        if (s_has_cali) {
            if (adc_cali_raw_to_voltage(s_cali, raw, &mv) != ESP_OK) continue;
        } else {
            /* Fallback linear scaling for 12-bit ADC at 12 dB attenuation (~3100 mV FS) */
            mv = (raw * 3100) / 4095;
        }
        int j = n++;
        while (j > 0 && vals[j - 1] > mv) { vals[j] = vals[j - 1]; j--; }
        vals[j] = mv;
    }
    return n >= 3 ? vals[n / 2] : -1;
}

static void sample_locked(void)
{
    const bool pg_n = gpio_get_level(F33_PG_N) != 0;
    const bool chg_n = gpio_get_level(F33_CHG_N) != 0;
    s_status.chg = c53_decode_charger(pg_n, chg_n);

    int vs_mv = read_channel_mv(s_ch_vsense);
    if (vs_mv >= 1000 && vs_mv <= 2800) {
        int32_t vbat = vs_mv * 2; /* R10=100k, R11=100k exact 1:2 divider */
        s_status.vbat_mv = vbat;
        s_status.vbat_valid = true;
        s_status.soc_pct = c53_mv_to_soc(vbat);
        bool on_batt = (s_status.chg == C53_CHG_BATTERY);
        s_status.low_battery = on_batt && (vbat < C53_BATT_WARN_MV);
        if (on_batt && vbat < C53_BATT_CUTOFF_MV) {
            if (++s_critical_streak >= 3) s_status.critical_battery = true;
        } else {
            s_critical_streak = 0;
            s_status.critical_battery = false;
        }
    } else {
        s_status.vbat_mv = -1;
        s_status.vbat_valid = false;
    }

    /* Pulsed NTC read: drive T_EX high 5 ms (5 * R80*C93), sample, immediately drive low. */
    gpio_set_level(F33_T_EX, 1);
    vTaskDelay(pdMS_TO_TICKS(5) + 1);
    int ntc_mv = read_channel_mv(s_ch_ntc);
    gpio_set_level(F33_T_EX, 0);

    s_status.temp_valid = c53_ntc_calc(ntc_mv, C53_NTC_VEX_MV, &s_status.ntc_ohms, &s_status.temp_c);
    s_status.updated_us = esp_timer_get_time();
}

void c53_power_sense_init(void)
{
    memset(&s_status, 0, sizeof(s_status));
    s_status.vbat_mv = -1;
    s_status.ntc_ohms = -1;
    s_status.temp_c = NAN;
    s_critical_streak = 0;
    s_lock = xSemaphoreCreateMutex();
    ESP_ERROR_CHECK(s_lock ? ESP_OK : ESP_ERR_NO_MEM);

    /* T_EX low by default; PG_N / CHG_N open-drain active-low inputs with internal pull-up. */
    const gpio_config_t tex = {.pin_bit_mask = 1ULL << F33_T_EX, .mode = GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_set_level(F33_T_EX, 0));
    ESP_ERROR_CHECK(gpio_config(&tex));

    const gpio_config_t chg = {
        .pin_bit_mask = (1ULL << F33_PG_N) | (1ULL << F33_CHG_N),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&chg));

    adc_unit_t u1 = ADC_UNIT_1, u2 = ADC_UNIT_1;
    if (adc_oneshot_io_to_channel(F33_VSENSE_GPIO, &u1, &s_ch_vsense) != ESP_OK ||
        adc_oneshot_io_to_channel(F33_NTC_GPIO, &u2, &s_ch_ntc) != ESP_OK || u1 != u2) {
        ESP_LOGE(TAG, "ADC channel map failed (GPIO%d, GPIO%d)", F33_VSENSE_GPIO, F33_NTC_GPIO);
        return;
    }
    s_unit = u1;
    const adc_oneshot_unit_init_cfg_t ucfg = {.unit_id = s_unit};
    if (adc_oneshot_new_unit(&ucfg, &s_adc) != ESP_OK) {
        ESP_LOGE(TAG, "ADC unit init failed");
        return;
    }
    const adc_oneshot_chan_cfg_t ccfg = {.bitwidth = ADC_BITWIDTH_DEFAULT, .atten = ADC_ATTEN_DB_12};
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, s_ch_vsense, &ccfg));
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, s_ch_ntc, &ccfg));

#if ADC_CALI_SCHEME_CURVE_FITTING_SUPPORTED
    const adc_cali_curve_fitting_config_t cal_cfg = {
        .unit_id = s_unit, .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    if (adc_cali_create_scheme_curve_fitting(&cal_cfg, &s_cali) == ESP_OK) {
        s_has_cali = true;
    }
#endif
    s_ready = true;
    c53_power_sense_poll(true);
    ESP_LOGI(TAG, "VBAT=%ld mV (%u%%) chg=%d NTC=%ld ohm (%.1f C) cali=%d",
             (long)s_status.vbat_mv, s_status.soc_pct, (int)s_status.chg,
             (long)s_status.ntc_ohms, (double)(s_status.temp_valid ? s_status.temp_c : -99.0f),
             s_has_cali);
}

void c53_power_sense_poll(bool force_now)
{
    if (!s_ready || !s_lock) return;
    int64_t now = esp_timer_get_time();
    if (!force_now && s_status.updated_us && (now - s_status.updated_us < 2000000LL)) return;
    if (xSemaphoreTake(s_lock, pdMS_TO_TICKS(20)) == pdTRUE) {
        sample_locked();
        xSemaphoreGive(s_lock);
    }
}

void c53_power_sense_get(c53_power_status_t *out)
{
    if (!out) return;
    if (s_lock && xSemaphoreTake(s_lock, pdMS_TO_TICKS(10)) == pdTRUE) {
        *out = s_status;
        xSemaphoreGive(s_lock);
    } else {
        *out = s_status;
    }
}

int c53_sys_mv(void)
{
    c53_power_sense_poll(true);
    c53_power_status_t st;
    c53_power_sense_get(&st);
    return st.vbat_valid ? (int)st.vbat_mv : -1;
}

void c53_power_sense_stop(void)
{
    gpio_set_level(F33_T_EX, 0);
    if (s_cali) {
#if ADC_CALI_SCHEME_CURVE_FITTING_SUPPORTED
        adc_cali_delete_scheme_curve_fitting(s_cali);
#endif
        s_cali = NULL;
        s_has_cali = false;
    }
    if (s_adc) {
        adc_oneshot_del_unit(s_adc);
        s_adc = NULL;
    }
    s_ready = false;
}
#endif
