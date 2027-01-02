// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "flow.h"
#include "fx.h"
#include "duo.h"
#include "sdio_slot.h"

#define SCALE_MAX_AGE_US 350000

typedef struct {
    flow_t f;
    cw_duo_t duo;
    int64_t seen_us, stable_us, last_us, onset_us;
    int32_t min[2], max[2], raw[2];
    int32_t water, out;                    // 0.01 g, frozen on finish
    float rate, out_rate;
    uint16_t log_water[FX_LOG_MAX], log_out[FX_LOG_MAX];
    int n;
    uint32_t cup;
    uint8_t bean_id;
    unsigned seen_events;
    bool interrupted, online;
    // A5 full-rate display, kept out of the 10 Hz state machine.
    int32_t gross_cg;
    float live_g, shown_g, reference_g;
    int64_t digit_since;
    int digit_dir;
    bool have_live;
} scale_t;

// All functions are serialized by the display/control task. Decimated, synchronized
// pairs at 10 Hz. Host timestamps in microseconds, strictly increasing and positive.
void scale_init(scale_t *s, uint16_t saved_dg, uint32_t seed);
bool scale_sample(scale_t *s, int64_t us, int32_t filter_cg, int32_t server_cg);
bool scale_frame(scale_t *s, int64_t now, float t, float dt, int press, fx_input_t *in);
void scale_sensor_lost(scale_t *s);
uint32_t scale_waiting(const scale_t *s);
bool scale_tds(scale_t *s, packet_t p);
