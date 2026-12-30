// SPDX-License-Identifier: MIT
#pragma once
#include "pour.h"
// Channel 0 is total weight, channel 1 is the server. Calibration maps
// the two physical supports before they enter this detector.
#define CW_DUO_SCALES 2
#define CW_DUO_HISTORY 128
#define CW_DUO_FLOW_US 2000000        // out flow: beverage change over the last 2 s
#define CW_DUO_SERVER_DROP_CG 500     // 5 g beverage drop tags a total drop as server handling
#define CW_DUO_LIFT_CG 3000           // 30 g drop: dripper lift (total) or server lift (cup)
#define CW_DUO_SETTLE_US 1000000      // settled: 1 s within 0.2 g
#define CW_DUO_IMPULSE_SETTLE_US 3000000 // >40 g/s upward impulse (e.g. Switch press) needs 3 s flat
#define CW_DUO_SETTLE_CG 20
#define CW_DUO_CUP_LIFT_MIN_CG 1500   // >= 15 g beverage before server lift can end brew
#define CW_DUO_CUP_LIFT_US 1200000    // server must stay off scale >= 1.2 s to confirm end
#define CW_DUO_CUP_MAX_CGPS 2500      // max physical cup flow: 25 g/s (covers AeroPress press)
#define CW_DUO_CUP_MIN_CGPS (-200)    // downward slope < -2 g/s is disturbance / lift start
#define CW_DUO_CUP_SPIKE_MIN_CGPS 300 // minimum jump (3 g/s) above 3x prior drip rate
#define CW_DUO_CUP_BASE_US 1500000    // prior drip-rate baseline window: 1.5 s
#define CW_DUO_CUP_CLEAN_US 600000    // 0.6 s of contiguous clean curve stops anomaly walk
#define CW_DUO_CUP_LOOKBACK_US 2000000 // max 2 s backward disturbance window before lift
#define CW_DUO_START_FLOW_MIN_CGPS 30    // start bandpass lower bound: 0.3 g/s (blocks drift)
#define CW_DUO_START_FLOW_MAX_CGPS 4000  // start bandpass upper bound: 40.0 g/s (blocks bumps/placement)
#define CW_DUO_START_FRAMES 4            // minimum consecutive in-band rising frames (including onset)
#define CW_DUO_START_US 500000           // minimum sustained flow duration: 0.5 s from onset
#define CW_DUO_START_GAIN_CG 150         // minimum cumulative water gain: 1.5 g above zero
#define CW_DUO_START_STALL_US 300000     // flat reading >= 0.3 s resets start candidate
typedef struct {int64_t us;int32_t cg;} cw_duo_sample_t;
typedef struct {cw_duo_sample_t s[CW_DUO_HISTORY];unsigned count,next;} cw_duo_ring_t;
typedef struct {int64_t onset_us,last_us;int32_t last_cg,zero[CW_DUO_SCALES];unsigned frames;} cw_duo_rise_t;
typedef enum {CW_DUO_ARMED,CW_DUO_BREWING,CW_DUO_ENDED} cw_duo_phase_t;
typedef enum {CW_DUO_WAIT,CW_DUO_START} cw_duo_start_t;
typedef enum {CW_DUO_NONE,CW_DUO_LIFTED} cw_duo_event_t;
typedef struct {
    cw_pour_t pour[CW_DUO_SCALES];
    cw_duo_rise_t rise[CW_DUO_SCALES];
    int32_t raw[CW_DUO_SCALES];int64_t raw_us;
    cw_duo_phase_t phase;
    int32_t zero[CW_DUO_SCALES];int64_t onset_us;
    cw_duo_ring_t gain[CW_DUO_SCALES];
    int32_t water_cg,out_cg;
    int32_t out_cgps;
    bool level_valid,lift_server;int32_t level_cg,lift_out_cg;int64_t lift_since;
    bool settling,settle_impulse;int32_t settle_min,settle_max;int64_t settle_first,settle_last;
    bool total_prev_valid,cup_prev_valid;int32_t total_prev_cg,cup_prev_cg;int64_t total_prev_us,cup_prev_us;
    int32_t cup_high_cg;int64_t cup_lift_since,cup_flat_since;
    int64_t end_us;int32_t end_water,end_out;
} cw_duo_t;
void cw_duo_reset(cw_duo_t *d);
// Keep the paired weight history when taring.
void cw_duo_rearm(cw_duo_t *d);
cw_duo_start_t cw_duo_ready_weights(cw_duo_t *d,int64_t us,int32_t total,int32_t server);
void cw_duo_weights(cw_duo_t *d,int64_t us,int32_t total,int32_t server);
cw_duo_event_t cw_duo_step(cw_duo_t *d,int64_t now);
