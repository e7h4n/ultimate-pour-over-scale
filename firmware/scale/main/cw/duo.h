// SPDX-License-Identifier: MIT
// Float 35 C5.3 v3 Dual-Channel Pour-Over Detector
// Channel 0 = total (A+B), channel 1 = server (B). Upper dripper A = total - server.
#pragma once
#include "pour.h"
#include <stdbool.h>
#include <stdint.h>

#define CW_DUO_SCALES 2
#define CW_DUO_HISTORY 160            // 16 s at 10 Hz
#define CW_DUO_MAX_EVENTS 32

#define CW_DUO_FLOW_US 1500000LL      // out flow: beverage change over last 1.5 s
#define CW_DUO_SERVER_DROP_CG 500     // 5 g beverage drop tags a total drop as server handling
#define CW_DUO_LIFT_CG 3000           // 30 g drop: dripper lift (A & A+B) or server lift (B)
#define CW_DUO_LIFT_CONFIRM_US 400000LL // 0.4 s sustained dripper drop -> LIFT_HOLD
#define CW_DUO_LIFT_HOLD_US 6000000LL // 6.0 s swirl buffer before confirming SUMMARY
#define CW_DUO_SETTLE_US 1000000LL    // 1.0 s full-window flat settle
#define CW_DUO_SETTLE_CG 150          // 1.5 g full-window spread for settled baseline
#define CW_DUO_CUP_LIFT_MIN_CG 1500   // >= 15 g beverage before server lift ends brew
#define CW_DUO_CUP_LIFT_US 1200000LL  // server must stay off >= 1.2 s to confirm end
#define CW_DUO_HOT_RESUME_MAX_US 60000000LL // 60 s window to put dripper back from SUMMARY
#define CW_DUO_HOT_RESUME_SETTLE_US 600000LL

// Upper-scale A sustained pour-start (rejects lower-scale dosing & 1.2 s grounds dumping)
#define CW_DUO_START_US 3000000LL     // 3.0 s sustained smooth pour confirmation
#define CW_DUO_START_GAIN_CG 350      // >= 3.5 g over 3.0 s (covers gentle 1.2 g/s bloom)
#define CW_DUO_START_A_INIT_CG 100    // upper scale A must rise >= 1.0 g in first 1.2 s
#define CW_DUO_START_STALL_US 900000LL // > 0.9 s stall cancels candidate
#define CW_DUO_START_MAX_CGPS 4500    // > 45 g/s over 0.3 s rejected as impact/placement
#define CW_DUO_START_MIN_SUB_CG 45    // each 1 s sub-window gains >= 0.45 g

// In-brew event thresholds (empirically verified on 87 real curves: 45/45 Switch valve, 0/87 false ends)
#define CW_DUO_VALVE_FLAT_US 10000000LL // >= 10 s flat B-channel steep (supports two-stage Switch)
#define CW_DUO_VALVE_HOLD_MIN_CG 4000   // >= 40 g held in dripper
#define CW_DUO_VALVE_OUT_JUMP_CG 600    // >= 6.0 g burst above flat baseline
#define CW_DUO_VALVE_OUT_RATE_CGPS 500  // >= 5.0 g/s sudden outflow burst
#define CW_DUO_STIR_DEV_CG 1200         // >= 12.0 g deviation from 2.0 s median
#define CW_DUO_STIR_NET_MAX_CG 700      // |net change| < 7.0 g after disturbance settles
#define CW_DUO_INPLACE_SWIRL_CG 2500    // >= 25.0 g quick negative dip that recovers
#define CW_DUO_TOP_DOSE_MIN_CG 1000     // 10.0 .. 35.0 g sharp dump
#define CW_DUO_TOP_DOSE_MAX_CG 3500
#define CW_DUO_TOP_DOSE_DUR_US 1500000LL
#define CW_DUO_TOP_DOSE_RATE_CGPS 1500  // >= 15.0 g/s peak dump rate (rejects 6 g/s top-up pours)

typedef struct { int64_t us; int32_t cg; } cw_duo_sample_t;
typedef struct { cw_duo_sample_t s[CW_DUO_HISTORY]; unsigned count, next; } cw_duo_ring_t;

typedef enum {
    CW_DUO_ARMED = 0,
    CW_DUO_BREWING = 1,
    CW_DUO_LIFT_HOLD = 2,
    CW_DUO_ENDED = 3
} cw_duo_phase_t;

typedef enum { CW_DUO_WAIT = 0, CW_DUO_START = 1 } cw_duo_start_t;
typedef enum {
    CW_DUO_NONE = 0,
    CW_DUO_LIFTED = 1,
    CW_DUO_RESUMED = 2,
    CW_DUO_EVENT = 3
} cw_duo_event_t;

typedef enum {
    CW_EVT_NONE = 0,
    CW_EVT_SWIRL = 1,
    CW_EVT_STIR = 2,
    CW_EVT_VALVE = 3,
    CW_EVT_TOP_DOSE = 4,
    CW_EVT_HOT_RESUME = 5
} cw_brew_evt_type_t;

typedef struct {
    cw_brew_evt_type_t type;
    int64_t brew_us;
    int32_t value_cg;
} cw_brew_evt_t;

typedef struct {
    cw_pour_t pour[CW_DUO_SCALES];
    int32_t raw[CW_DUO_SCALES];   // [0]=total, [1]=server
    int64_t raw_us;
    cw_duo_phase_t phase;

    // Sustained A-initiated pour candidate
    bool cand_active;
    int64_t cand_onset_us, cand_last_rise_us;
    int32_t cand_zero[CW_DUO_SCALES], cand_zero_a, cand_peak_tot, cand_a_at_1s;
    int32_t cand_sub_tot[4];
    bool cand_sub_set[4];

    // Active brew state
    int32_t zero[CW_DUO_SCALES];
    int64_t onset_us, paused_gap_us;
    int32_t top_dose_offset_cg;
    bool top_dose_seen;
    int32_t locked_dose_cg;       // optional user-locked dose for TOP_DOSE matching
    cw_duo_ring_t gain[CW_DUO_SCALES]; // [0]=raw total - zero[0], [1]=server - zero[1]
    cw_duo_ring_t upper_a;             // absolute upper-scale A history
    int32_t water_cg, out_cg, out_cgps;

    // Settled levels (updated only on true 1 s flat window)
    bool level_valid;
    int32_t level_cg, settled_a_cg;

    // Lift & Hot Resume state
    int32_t cup_high_cg;
    int64_t cup_lift_since, lift_since, resume_seat_since, ended_wall_us;
    int32_t lift_pre_a_cg, lift_water_cg, lift_out_cg;
    bool hot_resume_armed;
    int64_t end_us;
    int32_t end_water, end_out;

    // Disturbance & 4-class event detector
    bool dist_active, valve_seen, steep_flat_armed;
    int64_t dist_start_us, dist_quiet_since, last_valve_us, last_stir_us, last_swirl_us;
    int64_t out_flat_since;
    int32_t out_flat_ref_cg;
    int32_t dist_pre_tot_cg, dist_pre_out_cg, dist_min_dev_cg, dist_max_dev_cg, dist_peak_rate;

    cw_brew_evt_t events[CW_DUO_MAX_EVENTS];
    unsigned event_count;
} cw_duo_t;

void cw_duo_reset(cw_duo_t *d);
void cw_duo_rearm(cw_duo_t *d);
void cw_duo_set_dose(cw_duo_t *d, int32_t dose_cg);
cw_duo_start_t cw_duo_ready_weights(cw_duo_t *d, int64_t us, int32_t total, int32_t server);
void cw_duo_weights(cw_duo_t *d, int64_t us, int32_t total, int32_t server);
cw_duo_event_t cw_duo_step(cw_duo_t *d, int64_t now);
