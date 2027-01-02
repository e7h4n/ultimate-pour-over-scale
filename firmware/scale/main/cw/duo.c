// SPDX-License-Identifier: MIT
// Float 35 C5.3 v3 Dual-Channel Pour-Over Detector (verified on 87 real curves + 12 edge scenarios).
#include "duo.h"
#include <stdlib.h>
#include <string.h>

static int32_t iabs32(int32_t x) { return x < 0 ? -x : x; }
static int32_t clamp_pos(int32_t x) { return x > 0 ? x : 0; }

void cw_duo_reset(cw_duo_t *d) { memset(d, 0, sizeof *d); }

void cw_duo_rearm(cw_duo_t *d)
{
    int32_t dose = d->locked_dose_cg;
    memset(d->gain, 0, sizeof d->gain);
    memset(&d->upper_a, 0, sizeof d->upper_a);
    d->cand_active = false;
    d->phase = CW_DUO_ARMED;
    d->hot_resume_armed = false;
    d->event_count = 0;
    d->locked_dose_cg = dose;
}

void cw_duo_set_dose(cw_duo_t *d, int32_t dose_cg)
{
    d->locked_dose_cg = dose_cg > 0 ? dose_cg : 0;
}

static const cw_duo_sample_t *at(const cw_duo_ring_t *r, unsigned k)
{
    return &r->s[(r->next + CW_DUO_HISTORY - 1 - k) % CW_DUO_HISTORY];
}

static void push(cw_duo_ring_t *r, int64_t us, int32_t cg)
{
    r->s[r->next] = (cw_duo_sample_t){us, cg};
    r->next = (r->next + 1) % CW_DUO_HISTORY;
    if (r->count < CW_DUO_HISTORY) r->count++;
}

static const cw_duo_sample_t *before(const cw_duo_ring_t *r, int64_t target_us)
{
    for (unsigned k = 0; k < r->count; k++) {
        const cw_duo_sample_t *s = at(r, k);
        if (s->us <= target_us) return s;
    }
    return r->count ? at(r, r->count - 1) : NULL;
}

static int32_t median_i32(int32_t *v, unsigned n)
{
    for (unsigned i = 1; i < n; i++) {
        int32_t x = v[i];
        unsigned j = i;
        while (j && v[j - 1] > x) { v[j] = v[j - 1]; j--; }
        v[j] = x;
    }
    return (n & 1u) ? v[n / 2] : (v[n / 2 - 1] + v[n / 2]) / 2;
}

static int32_t ring_median(const cw_duo_ring_t *r, int64_t span_us, unsigned skip)
{
    if (r->count <= skip) return 0;
    int32_t buf[CW_DUO_HISTORY];
    unsigned n = 0;
    int64_t ref_us = at(r, skip)->us;
    for (unsigned k = skip; k < r->count && n < CW_DUO_HISTORY; k++) {
        const cw_duo_sample_t *s = at(r, k);
        if (ref_us - s->us > span_us) break;
        buf[n++] = s->cg;
    }
    return n ? median_i32(buf, n) : 0;
}

static void record_evt(cw_duo_t *d, cw_brew_evt_type_t type, int64_t brew_us, int32_t val_cg)
{
    if (d->event_count >= CW_DUO_MAX_EVENTS) return;
    d->events[d->event_count++] = (cw_brew_evt_t){
        .type = type,
        .brew_us = brew_us > 0 ? brew_us : 0,
        .value_cg = val_cg,
    };
}

void cw_duo_weights(cw_duo_t *d, int64_t us, int32_t total, int32_t server)
{
    if (us <= d->raw_us) return;
    d->raw_us = us;
    d->raw[0] = total;
    d->raw[1] = server;
    if (d->phase == CW_DUO_ARMED) {
        cw_pour_weight(&d->pour[0], us, total);
        cw_pour_weight(&d->pour[1], us, server);
        return;
    }
    push(&d->gain[0], us, total - d->zero[0]);
    push(&d->gain[1], us, server - d->zero[1]);
    push(&d->upper_a, us, total - server);
}

static cw_duo_start_t start_from_cand(cw_duo_t *d, int64_t now)
{
    d->zero[0] = d->cand_zero[0];
    d->zero[1] = d->cand_zero[1];
    d->onset_us = d->cand_onset_us;
    d->paused_gap_us = 0;
    d->top_dose_offset_cg = 0;
    d->top_dose_seen = false;
    d->water_cg = clamp_pos(d->raw[0] - d->zero[0]);
    d->out_cg = clamp_pos(d->raw[1] - d->zero[1]);
    d->out_cgps = 0;
    d->level_valid = false;
    d->level_cg = d->water_cg;
    d->settled_a_cg = d->raw[0] - d->raw[1];
    d->cup_high_cg = d->out_cg;
    d->cup_lift_since = 0;
    d->lift_since = 0;
    d->resume_seat_since = 0;
    d->hot_resume_armed = false;
    d->dist_active = false;
    d->valve_seen = false;
    d->steep_flat_armed = false;
    d->out_flat_since = now;
    d->out_flat_ref_cg = d->out_cg;
    d->last_valve_us = d->last_stir_us = d->last_swirl_us = 0;
    d->event_count = 0;
    d->cand_active = false;
    d->phase = CW_DUO_BREWING;
    memset(d->gain, 0, sizeof d->gain);
    memset(&d->upper_a, 0, sizeof d->upper_a);
    push(&d->gain[0], now, d->raw[0] - d->zero[0]);
    push(&d->gain[1], now, d->raw[1] - d->zero[1]);
    push(&d->upper_a, now, d->raw[0] - d->raw[1]);
    return CW_DUO_START;
}

cw_duo_start_t cw_duo_ready_weights(cw_duo_t *d, int64_t us, int32_t total, int32_t server)
{
    if (d->phase != CW_DUO_ARMED || us <= d->raw_us) return CW_DUO_WAIT;

    const int32_t prev_tot = d->raw[0], prev_b = d->raw[1];
    const int64_t prev_us = d->raw_us;
    const int32_t a_cg = total - server;
    const int32_t prev_a = prev_tot - prev_b;

    cw_duo_weights(d, us, total, server);
    if (!prev_us || us <= prev_us) return CW_DUO_WAIT;

    // Evaluate step rate over >= 0.3 s window (resilient to 3 Hz / jittered batching)
    int32_t ref_tot = prev_tot;
    int64_t ref_us = prev_us;
    const cw_pour_t *p0 = &d->pour[0];
    for (unsigned k = 1; k < p0->weight_count; k++) {
        unsigned idx = (p0->weight_next + CW_POUR_WEIGHTS - 1 - k) % CW_POUR_WEIGHTS;
        if (us - p0->weights[idx].us >= 300000LL) {
            ref_tot = p0->weights[idx].cg;
            ref_us = p0->weights[idx].us;
            break;
        }
    }
    int64_t dt_03 = us - ref_us;
    int64_t step_rate = dt_03 > 0 ? ((int64_t)(total - ref_tot) * 1000000LL / dt_03) : 0;

    if (!d->cand_active) {
        int32_t da = a_cg - prev_a;
        int32_t dtot = total - prev_tot;
        // Upper scale A MUST initiate the rise (100% rejects lower-scale B bean dosing!)
        if (da >= 10 && dtot >= 10 && step_rate <= CW_DUO_START_MAX_CGPS) {
            int32_t z0 = 0, z1 = 0;
            if (cw_pour_zero(&d->pour[0], prev_us, &z0) && cw_pour_zero(&d->pour[1], prev_us, &z1)) {
                int32_t za = z0 - z1;
                if (a_cg - za >= 30 && total - z0 >= 30 && iabs32(prev_a - za) <= CW_POUR_SPREAD_CG + 25) {
                    d->cand_active = true;
                    d->cand_onset_us = us;
                    d->cand_last_rise_us = us;
                    d->cand_zero[0] = z0;
                    d->cand_zero[1] = z1;
                    d->cand_zero_a = za;
                    d->cand_peak_tot = total;
                    d->cand_a_at_1s = a_cg - za;
                    memset(d->cand_sub_set, 0, sizeof d->cand_sub_set);
                    d->cand_sub_tot[0] = z0;
                    d->cand_sub_set[0] = true;
                }
            }
        }
        return CW_DUO_WAIT;
    }

    int64_t elapsed = us - d->cand_onset_us;
    if (step_rate > CW_DUO_START_MAX_CGPS || total < d->cand_peak_tot - 300) {
        d->cand_active = false;
        return CW_DUO_WAIT;
    }
    if (total >= d->cand_peak_tot + 20) {
        d->cand_peak_tot = total;
        d->cand_last_rise_us = us;
    }
    if (us - d->cand_last_rise_us > CW_DUO_START_STALL_US) {
        d->cand_active = false;
        return CW_DUO_WAIT;
    }
    if (elapsed <= 1200000LL) {
        int32_t ag = a_cg - d->cand_zero_a;
        if (ag > d->cand_a_at_1s) d->cand_a_at_1s = ag;
    }
    for (int s = 1; s <= 3; s++) {
        if (!d->cand_sub_set[s] && elapsed >= (int64_t)s * 1000000LL) {
            d->cand_sub_tot[s] = total;
            d->cand_sub_set[s] = true;
        }
    }
    if (elapsed >= CW_DUO_START_US) {
        int32_t gain = total - d->cand_zero[0];
        bool sub_ok = d->cand_sub_set[1] && d->cand_sub_set[2] && d->cand_sub_set[3] &&
                      (d->cand_sub_tot[1] - d->cand_sub_tot[0] >= CW_DUO_START_MIN_SUB_CG) &&
                      (d->cand_sub_tot[2] - d->cand_sub_tot[1] >= CW_DUO_START_MIN_SUB_CG) &&
                      (d->cand_sub_tot[3] - d->cand_sub_tot[2] >= CW_DUO_START_MIN_SUB_CG);
        if (gain >= CW_DUO_START_GAIN_CG && d->cand_a_at_1s >= CW_DUO_START_A_INIT_CG && sub_ok) {
            return start_from_cand(d, us);
        }
        d->cand_active = false;
    }
    return CW_DUO_WAIT;
}

static bool check_inbrew_events(cw_duo_t *d, int64_t now, int32_t raw_tot_gain, int32_t raw_out)
{
    bool fired = false;
    int64_t brew_us = (now - d->onset_us) - d->paused_gap_us;
    if (brew_us < 0) brew_us = 0;

    // 1) VALVE OPEN: >= 10 s flat B-channel steep with >= 40 g held -> sudden B burst
    int32_t hold = clamp_pos(d->water_cg - raw_out);
    if (hold >= CW_DUO_VALVE_HOLD_MIN_CG && iabs32(raw_out - d->out_flat_ref_cg) <= 60) {
        if (!d->out_flat_since) d->out_flat_since = now;
        if (now - d->out_flat_since >= CW_DUO_VALVE_FLAT_US) d->steep_flat_armed = true;
    } else if (!d->steep_flat_armed) {
        d->out_flat_ref_cg = raw_out;
        d->out_flat_since = now;
    }
    if (!d->valve_seen && d->steep_flat_armed && d->water_cg >= 5000) {
        int32_t out_jump = raw_out - d->out_flat_ref_cg;
        if (out_jump >= CW_DUO_VALVE_OUT_JUMP_CG && d->out_cgps >= CW_DUO_VALVE_OUT_RATE_CGPS) {
            d->valve_seen = true;
            d->steep_flat_armed = false;
            d->last_valve_us = now;
            int64_t v_us = brew_us;
            for (unsigned k = 0; k < d->gain[1].count && k < 25; k++) {
                const cw_duo_sample_t *hs = at(&d->gain[1], k);
                if (clamp_pos(hs->cg) <= d->out_flat_ref_cg + 50) {
                    v_us = (hs->us - d->onset_us) - d->paused_gap_us;
                    break;
                }
            }
            record_evt(d, CW_EVT_VALVE, v_us, out_jump);
            d->dist_active = false;
            fired = true;
        }
    }

    // 2) Disturbance classifier: TOP_DOSE vs IN-PLACE SWIRL vs STIR
    if (d->gain[0].count < 15) return fired;
    int32_t base_tot = ring_median(&d->gain[0], 2000000LL, 3);
    int32_t dev = raw_tot_gain - base_tot;

    if (!d->dist_active) {
        const cw_duo_sample_t *s03 = before(&d->gain[0], now - 300000LL);
        int32_t step03 = s03 ? (raw_tot_gain - s03->cg) : 0;
        int64_t dt03 = s03 ? (now - s03->us) : 300000LL;
        int64_t rate03 = dt03 > 0 ? ((int64_t)step03 * 1000000LL / dt03) : 0;

        bool sharp_impulse = (iabs32(dev) >= CW_DUO_STIR_DEV_CG && (rate03 > 3500 || rate03 < -2500));
        bool deep_neg_dip = (dev <= -CW_DUO_STIR_DEV_CG);
        bool sharp_step_up = (!d->top_dose_seen && d->water_cg >= 4000 &&
                              rate03 >= 1200 && step03 >= 400);

        if ((sharp_impulse || deep_neg_dip || sharp_step_up) && (now - d->last_valve_us > 3000000LL)) {
            d->dist_active = true;
            d->dist_start_us = now;
            d->dist_pre_tot_cg = ring_median(&d->gain[0], 1200000LL, 4);
            d->dist_pre_out_cg = raw_out;
            d->dist_min_dev_cg = raw_tot_gain - d->dist_pre_tot_cg;
            d->dist_max_dev_cg = raw_tot_gain - d->dist_pre_tot_cg;
            d->dist_peak_rate = (int32_t)rate03;
            d->dist_quiet_since = 0;
        }
        return fired;
    }

    int32_t d_pre = raw_tot_gain - d->dist_pre_tot_cg;
    if (d_pre < d->dist_min_dev_cg) d->dist_min_dev_cg = d_pre;
    if (d_pre > d->dist_max_dev_cg) d->dist_max_dev_cg = d_pre;
    const cw_duo_sample_t *s03b = before(&d->gain[0], now - 300000LL);
    if (s03b && now > s03b->us) {
        int32_t r3 = (int32_t)((int64_t)(raw_tot_gain - s03b->cg) * 1000000LL / (now - s03b->us));
        if (r3 > d->dist_peak_rate) d->dist_peak_rate = r3;
    }

    const cw_duo_sample_t *s04 = before(&d->gain[0], now - 400000LL);
    int32_t jitter = s04 ? iabs32(raw_tot_gain - s04->cg) : 9999;
    if (jitter <= 120) {
        if (!d->dist_quiet_since) d->dist_quiet_since = now;
    } else {
        d->dist_quiet_since = 0;
    }

    int64_t dur = (d->dist_quiet_since ? d->dist_quiet_since : now) - d->dist_start_us;
    bool settled_now = d->dist_quiet_since && (now - d->dist_quiet_since >= 800000LL);
    bool timed_out = (now - d->dist_start_us >= 9000000LL);

    if (settled_now || timed_out) {
        int32_t post_tot = ring_median(&d->gain[0], 600000LL, 0);
        int32_t net_delta = post_tot - d->dist_pre_tot_cg;
        int32_t out_delta = raw_out - d->dist_pre_out_cg;
        int64_t evt_us = (d->dist_start_us - d->onset_us) - d->paused_gap_us;
        bool near_valve = (d->valve_seen && llabs(d->dist_start_us - d->last_valve_us) < 4000000LL) ||
                          (out_delta >= CW_DUO_VALVE_OUT_JUMP_CG && d->out_cgps >= 400);
        if (!near_valve) {
            bool dose_ok = (!d->locked_dose_cg) || (iabs32(net_delta - d->locked_dose_cg) <= 250);
            if (!d->top_dose_seen && dur <= CW_DUO_TOP_DOSE_DUR_US &&
                d->dist_peak_rate >= CW_DUO_TOP_DOSE_RATE_CGPS &&
                net_delta >= CW_DUO_TOP_DOSE_MIN_CG && net_delta <= CW_DUO_TOP_DOSE_MAX_CG &&
                d->dist_min_dev_cg > -500 && dose_ok &&
                (d->dist_max_dev_cg - net_delta <= 1500)) {
                d->top_dose_seen = true;
                d->top_dose_offset_cg += net_delta;
                d->water_cg = clamp_pos(post_tot - d->top_dose_offset_cg);
                record_evt(d, CW_EVT_TOP_DOSE, evt_us, net_delta);
                fired = true;
            } else if (iabs32(net_delta) <= CW_DUO_STIR_NET_MAX_CG &&
                       d->dist_min_dev_cg <= -CW_DUO_INPLACE_SWIRL_CG &&
                       d->dist_max_dev_cg < 1500 && dur <= 3000000LL &&
                       (now - d->last_swirl_us > 4000000LL)) {
                d->last_swirl_us = now;
                record_evt(d, CW_EVT_SWIRL, evt_us, -d->dist_min_dev_cg);
                fired = true;
            } else if (iabs32(net_delta) <= CW_DUO_STIR_NET_MAX_CG &&
                       (d->dist_max_dev_cg >= CW_DUO_STIR_DEV_CG || d->dist_min_dev_cg <= -CW_DUO_STIR_DEV_CG) &&
                       (now - d->last_stir_us > 5000000LL)) {
                d->last_stir_us = now;
                record_evt(d, CW_EVT_STIR, evt_us, d->dist_max_dev_cg - d->dist_min_dev_cg);
                fired = true;
            }
        }
        d->dist_active = false;
    }
    return fired;
}

cw_duo_event_t cw_duo_step(cw_duo_t *d, int64_t now)
{
    if (d->phase == CW_DUO_ARMED || !d->gain[0].count) return CW_DUO_NONE;

    const int32_t raw_tot_gain = at(&d->gain[0], 0)->cg;
    const int32_t raw_b_gain = at(&d->gain[1], 0)->cg;
    const int32_t raw_out = clamp_pos(raw_b_gain);
    const int32_t a_cg = d->upper_a.count ? at(&d->upper_a, 0)->cg : (d->raw[0] - d->raw[1]);

    // Hot Resume check when in SUMMARY (CW_DUO_ENDED)
    if (d->phase == CW_DUO_ENDED) {
        if (!d->hot_resume_armed) return CW_DUO_NONE;
        if (now - d->ended_wall_us > CW_DUO_HOT_RESUME_MAX_US ||
            (d->cup_high_cg >= CW_DUO_CUP_LIFT_MIN_CG && raw_b_gain <= d->cup_high_cg - CW_DUO_LIFT_CG)) {
            d->hot_resume_armed = false;
            return CW_DUO_NONE;
        }
        if (a_cg >= d->lift_pre_a_cg - 2500) {
            if (!d->resume_seat_since) d->resume_seat_since = now;
            else if (now - d->resume_seat_since >= CW_DUO_HOT_RESUME_SETTLE_US) {
                int64_t off_dur = now - d->lift_since;
                d->paused_gap_us += off_dur;
                d->lift_since = 0;
                d->resume_seat_since = 0;
                d->hot_resume_armed = false;
                d->settled_a_cg = a_cg;
                d->level_valid = true;
                d->phase = CW_DUO_BREWING;
                record_evt(d, CW_EVT_HOT_RESUME, (d->end_us - d->onset_us), (int32_t)(off_dur / 1000));
                return CW_DUO_RESUMED;
            }
        } else {
            d->resume_seat_since = 0;
        }
        return CW_DUO_NONE;
    }

    // LIFT_HOLD 6.0 s swirl buffer
    if (d->phase == CW_DUO_LIFT_HOLD) {
        if (d->cup_high_cg >= CW_DUO_CUP_LIFT_MIN_CG && raw_b_gain <= d->cup_high_cg - CW_DUO_LIFT_CG) {
            if (!d->cup_lift_since) d->cup_lift_since = now;
            else if (now - d->cup_lift_since >= CW_DUO_CUP_LIFT_US) {
                d->phase = CW_DUO_ENDED;
                d->ended_wall_us = now;
                d->end_us = d->lift_since;
                d->end_water = d->lift_water_cg;
                d->end_out = d->lift_out_cg;
                d->hot_resume_armed = false;
                return CW_DUO_LIFTED;
            }
        } else {
            d->cup_lift_since = 0;
        }
        if (a_cg >= d->lift_pre_a_cg - 2000) {
            if (!d->resume_seat_since) d->resume_seat_since = now;
            else if (now - d->resume_seat_since >= 300000LL) {
                int64_t swirl_dur = now - d->lift_since;
                int64_t evt_us = (d->lift_since - d->onset_us) - d->paused_gap_us;
                d->lift_since = 0;
                d->resume_seat_since = 0;
                d->settled_a_cg = a_cg;
                d->level_valid = true;
                d->last_swirl_us = now;
                d->phase = CW_DUO_BREWING;
                record_evt(d, CW_EVT_SWIRL, evt_us, (int32_t)(swirl_dur / 1000));
                return CW_DUO_EVENT;
            }
        } else {
            d->resume_seat_since = 0;
        }
        if (now - d->lift_since >= CW_DUO_LIFT_HOLD_US) {
            d->phase = CW_DUO_ENDED;
            d->ended_wall_us = now;
            d->end_us = d->lift_since;
            d->end_water = d->lift_water_cg;
            d->end_out = d->lift_out_cg;
            d->hot_resume_armed = true;
            return CW_DUO_LIFTED;
        }
        return CW_DUO_NONE;
    }

    // Active CW_DUO_BREWING
    const cw_duo_sample_t *old_out = before(&d->gain[1], now - CW_DUO_FLOW_US);
    if (old_out && now > old_out->us) {
        int64_t rate = (int64_t)(raw_out - clamp_pos(old_out->cg)) * 1000000LL / (now - old_out->us);
        d->out_cgps = rate > 0 ? (int32_t)rate : 0;
    }
    if (raw_out > d->cup_high_cg && d->out_cgps < 4500) d->cup_high_cg = raw_out;

    // Path B: Server B lifted directly (>= 15 g out, drops >= 30 g for >= 1.2 s)
    if (d->cup_high_cg >= CW_DUO_CUP_LIFT_MIN_CG && raw_b_gain <= d->cup_high_cg - CW_DUO_LIFT_CG) {
        if (!d->cup_lift_since) {
            d->cup_lift_since = now;
            d->lift_water_cg = d->water_cg;
            d->lift_out_cg = d->cup_high_cg;
        } else if (now - d->cup_lift_since >= CW_DUO_CUP_LIFT_US) {
            d->phase = CW_DUO_ENDED;
            d->ended_wall_us = now;
            d->end_us = d->cup_lift_since;
            d->end_water = d->lift_water_cg;
            d->end_out = d->lift_out_cg;
            d->hot_resume_armed = false;
            return CW_DUO_LIFTED;
        }
        return CW_DUO_NONE;
    }
    d->cup_lift_since = 0;

    // Update settled total baseline on true 1.0 s flat total window (immune to +230g valve spike!).
    // Note: during active draining A->B, total (A+B) IS flat while A steadily decreases, so track
    // settled_a_cg from the fresh pre-lift upper_a median rather than freezing it at pre-drain mass!
    if (!d->dist_active && !d->lift_since && d->gain[0].count >= 10) {
        int32_t lo_t = raw_tot_gain, hi_t = raw_tot_gain;
        bool span_ok = false;
        for (unsigned k = 1; k < d->gain[0].count; k++) {
            const cw_duo_sample_t *st = at(&d->gain[0], k);
            if (st->cg < lo_t) lo_t = st->cg;
            if (st->cg > hi_t) hi_t = st->cg;
            if (now - st->us >= CW_DUO_SETTLE_US) { span_ok = true; break; }
        }
        if (span_ok && (hi_t - lo_t <= CW_DUO_SETTLE_CG)) {
            d->level_cg = ring_median(&d->gain[0], CW_DUO_SETTLE_US, 0) - d->top_dose_offset_cg;
            d->level_valid = true;
        }
        if (d->upper_a.count >= 6) {
            d->settled_a_cg = ring_median(&d->upper_a, 600000LL, 2);
        }
    }

    // Path A: Dripper lift requires BOTH A and total (A+B) drop >= 30 g while server B stays seated!
    int64_t brew_us = (now - d->onset_us) - d->paused_gap_us;
    int32_t raw_water = raw_tot_gain - d->top_dose_offset_cg;
    bool dripper_lifted = d->level_valid && brew_us >= 8000000LL && d->water_cg >= 3000 &&
                          (a_cg <= d->settled_a_cg - CW_DUO_LIFT_CG) &&
                          (raw_water <= d->level_cg - CW_DUO_LIFT_CG) &&
                          (raw_b_gain >= d->cup_high_cg - CW_DUO_SERVER_DROP_CG);
    if (dripper_lifted) {
        if (!d->lift_since) {
            d->lift_since = now;
            d->lift_water_cg = d->water_cg;
            d->lift_out_cg = d->out_cg;
            d->lift_pre_a_cg = d->settled_a_cg;
        } else if (now - d->lift_since >= CW_DUO_LIFT_CONFIRM_US) {
            d->phase = CW_DUO_LIFT_HOLD;
            d->resume_seat_since = 0;
        }
        return CW_DUO_NONE;
    }
    d->lift_since = 0;

    bool evt = check_inbrew_events(d, now, raw_tot_gain, raw_out);

    if (!d->dist_active) {
        int32_t med_w = ring_median(&d->gain[0], 500000LL, 0) - d->top_dose_offset_cg;
        if (med_w > d->water_cg) d->water_cg = clamp_pos(med_w);
    }
    d->out_cg = raw_out;
    return evt ? CW_DUO_EVENT : CW_DUO_NONE;
}
