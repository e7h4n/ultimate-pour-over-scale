/* SPDX-License-Identifier: Apache-2.0
 * Float C5.3 Battery Management (TC4056A + VSENSE ADC1) & Pulsed NTC Temperature (J6 + T_EX).
 */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Safe operating voltage limits (mV on RUN / SYS rail) */
#define C53_NFC_MIN_MV     3450
#define C53_NFC_MAX_MV     4650
#define C53_BATT_WARN_MV   3400
#define C53_BATT_CUTOFF_MV 3280

/* NTC defaults: 10 kOhm @ 25 C, Beta = 3950 K, R80 = 10 kOhm 1%, V_EX = 3330 mV (RY3430 VAON/V33) */
#define C53_NTC_R_SERIES   10000.0f
#define C53_NTC_R25        10000.0f
#define C53_NTC_BETA       3950.0f
#define C53_NTC_VEX_MV     3330

typedef enum {
    C53_CHG_BATTERY = 0,   /* Discharging on Li-ion cell (PG_N=1, CHG_N=1) */
    C53_CHG_CHARGING = 1,  /* TC4056A active charging    (PG_N=1, CHG_N=0) */
    C53_CHG_FULL = 2,      /* TC4056A charge complete    (PG_N=0, CHG_N=1) */
    C53_CHG_FAULT = 3      /* Both active low -> check U8 / wiring         */
} c53_chg_state_t;

typedef struct {
    int32_t vbat_mv;          /* Battery / RUN rail voltage in mV (-1 if invalid) */
    uint8_t soc_pct;          /* Estimated state of charge 0..100% */
    c53_chg_state_t chg;      /* TC4056A charger state */
    bool vbat_valid;
    bool low_battery;         /* < C53_BATT_WARN_MV while on battery */
    bool critical_battery;    /* < C53_BATT_CUTOFF_MV while on battery -> auto shutdown */

    int32_t ntc_ohms;         /* External J6 thermistor resistance (-1 if open/short) */
    float temp_c;             /* Degrees C (NAN if invalid) */
    bool temp_valid;
    int64_t updated_us;
} c53_power_status_t;

/* Pure math helpers (host-testable without ESP-IDF ADC hardware). */
uint8_t c53_mv_to_soc(int32_t mv);
c53_chg_state_t c53_decode_charger(bool pg_n, bool chg_n);
bool c53_ntc_calc(int32_t ntc_mv, int32_t vex_mv, int32_t *ohms_out, float *temp_c_out);

#ifdef ESP_PLATFORM
void c53_power_sense_init(void);
void c53_power_sense_poll(bool force_now);
void c53_power_sense_get(c53_power_status_t *out);
void c53_power_sense_stop(void);

/* Compatibility shim for nfc_reader.c (returns RUN/SYS voltage in mV, or -1). */
int c53_sys_mv(void);
#endif

#ifdef __cplusplus
}
#endif
