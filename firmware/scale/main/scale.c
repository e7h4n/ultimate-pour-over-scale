// SPDX-License-Identifier: Apache-2.0
#include "scale.h"
#include <string.h>
#include <math.h>

#define STABLE_US 300000
#define LIMIT_CG 1000000

static int32_t rounded(int32_t v) { return ((v >= 0 ? v + 5 : v - 5) / 10) * 10; }
static int32_t positive(int32_t v) { return v > 0 ? v : 0; }
static uint16_t dg(int32_t v) { return v > 655350 ? 65535 : (uint16_t)((positive(v) + 5) / 10); }

void scale_init(scale_t *s, uint16_t saved_dg, uint32_t seed)
{
    memset(s, 0, sizeof *s);
    flow_init(&s->f, saved_dg / 10.f);
    flow_quality(&s->f, false, false);
    s->cup = seed;
    cw_duo_reset(&s->duo);
}

void scale_sensor_lost(scale_t *s)
{
    s->online = false;
    s->have_live = false;
    s->digit_dir = 0;
    s->stable_us = 0;
    flow_quality(&s->f, false, false);
    if (s->f.state == FLOW_BREW) {
        // Never interpret unplugging, a device reset, or an unobserved interval as a lift.
        s->interrupted = true;
        s->rate = s->out_rate = 0;
    } else {
        cw_duo_reset(&s->duo);
    }
}

static void quality(scale_t *s, int64_t us)
{
    bool reset = !s->stable_us;
    for (int k=0; k<2; k++) {
        if (s->raw[k] < s->min[k]) s->min[k] = s->raw[k];
        if (s->raw[k] > s->max[k]) s->max[k] = s->raw[k];
        if (s->max[k] - s->min[k] > CW_POUR_SPREAD_CG) reset = true;
    }
    if (reset) {
        s->stable_us = us;
        for (int k=0; k<2; k++) s->min[k] = s->max[k] = s->raw[k];
    }
    flow_quality(&s->f, true, us - s->stable_us >= STABLE_US);
}

// Resample the two channels on the same clock, including the detection latency.
// Convert to decigrams only after interpolation. Saturate instead of wrapping.
static int32_t lerp(int32_t a, int32_t b, int64_t t, int64_t span)
{
    if (span <= 0) return b;
    return (int32_t)(((span-t)*a + t*b + span/2) / span);
}

static void record(scale_t *s, int64_t us, int32_t water, int32_t out)
{
    water = positive(water);
    out = positive(out);
    while (s->n < FX_LOG_MAX) {
        int64_t at = s->onset_us + s->n * (int64_t)FX_LOG_STEP_US;
        if (at > us) break;
        s->log_water[s->n] = dg(lerp(s->water,water,at-s->last_us,us-s->last_us));
        s->log_out[s->n] = dg(lerp(s->out,out,at-s->last_us,us-s->last_us));
        s->n++;
    }
    s->water = water;
    s->out = out;
    s->last_us = us;
    if (out >= FLOW_OUT_LOCK_CG) s->f.out_locked = true;
}

static void start(scale_t *s, int64_t us)
{
    cw_duo_t *d = &s->duo;
    cw_duo_set_dose(d, (int32_t)llround(s->f.dose * 100.0));
    if (!flow_event(&s->f, FLOW_POUR, (us-d->onset_us)*1e-6f)) {
        cw_duo_reset(d);
        return;
    }
    if (++s->cup == 0) ++s->cup;
    s->interrupted = false;
    s->seen_events = 0;
    s->n = s->water = s->out = 0;
    s->onset_us = s->last_us = d->onset_us;
    // Both histories use the same 10 Hz timestamps.
    const cw_pour_t *h = &d->pour[0];
    for (unsigned j=h->weight_count; j>0; --j) {
        unsigned i = (h->weight_next + CW_POUR_WEIGHTS - j) % CW_POUR_WEIGHTS;
        const cw_pour_weight_t *w = &h->weights[i], *b = &d->pour[1].weights[i];
        if (w->us >= s->onset_us) record(s,w->us,w->cg-d->zero[0],b->cg-d->zero[1]);
    }
    s->rate = us > s->onset_us ? s->water * 10000.f / (us - s->onset_us) : 0;
    if (s->rate > 40) s->rate = 40;
    s->out_rate = 0;
}

static void finish(scale_t *s)
{
    const cw_duo_t *d = &s->duo;
    int64_t elapsed = d->end_us - s->onset_us;
    s->f.brew_t = elapsed * 1e-6f;
    s->water = positive(d->end_water);
    s->out = positive(d->end_out);
    // Discard the confirmation tail. Never rewrite point 719 on a longer brew.
    while (s->n && (s->n-1)*(int64_t)FX_LOG_STEP_US > elapsed) --s->n;
    if (s->n && (s->n-1)*(int64_t)FX_LOG_STEP_US == elapsed) {
        s->log_water[s->n-1] = dg(s->water);
        s->log_out[s->n-1] = dg(s->out);
    }
    flow_event(&s->f, FLOW_BREW_END, 0);
}

bool scale_sample(scale_t *s, int64_t us, int32_t a, int32_t b)
{
    if (us <= s->seen_us) return false;
    if (s->online && us-s->seen_us > SCALE_MAX_AGE_US) scale_sensor_lost(s);
    s->seen_us = us;
    if (a < -LIMIT_CG || a > LIMIT_CG || b < -LIMIT_CG || b > LIMIT_CG) {
        scale_sensor_lost(s);
        return false;
    }
    s->online = true;
    // Keep the brew detector and log zero fields on the 0.1 g grid.
    // Never let their rounding leak back into the high-resolution tare.
    s->gross_cg = a+b;
    s->raw[0] = rounded(s->gross_cg);
    s->raw[1] = rounded(b);
    quality(s,us);
    cw_duo_t *d = &s->duo;
    flow_t *f = &s->f;
    if (f->state == FLOW_IDLE && !f->timer_run && !f->timer) {
        cw_duo_set_dose(d, (int32_t)llround(f->dose * 100.0));
        if (cw_duo_ready_weights(d,us,s->raw[0],s->raw[1]) == CW_DUO_START) start(s,us);
    } else if (f->state == FLOW_BREW && !s->interrupted) {
        cw_duo_weights(d,us,s->raw[0],s->raw[1]);
        cw_duo_event_t ev = cw_duo_step(d,us);
        if (ev == CW_DUO_LIFTED) {
            finish(s);
        } else if (d->phase == CW_DUO_BREWING && !d->lift_since && !d->cup_lift_since) {
            const int64_t span = us - s->last_us;
            const float rate = span > 0 ? positive(d->water_cg-s->water)*10000.f / span : 0;
            s->rate += 0.35f * ((rate > 40 ? 40 : rate)-s->rate);
            s->out_rate = positive(d->out_cgps) / 100.f;
            record(s,us,d->water_cg,d->out_cg);
        } else {
            s->rate = s->out_rate = 0; // hold the clean values through LIFT_HOLD / possible lift
        }
    } else if (f->state == FLOW_DONE && !s->interrupted && d->hot_resume_armed) {
        /* Reversible SUMMARY: keep feeding samples so returning the dripper triggers Hot Resume! */
        cw_duo_weights(d,us,s->raw[0],s->raw[1]);
        if (cw_duo_step(d,us) == CW_DUO_RESUMED) {
            flow_event(f, FLOW_HOT_RESUME, 0);
            s->last_us = us;
        }
    }
    return true;
}

uint32_t scale_waiting(const scale_t *s)
{
    return s->f.state == FLOW_DONE && !s->f.tds ? s->cup : 0;
}

bool scale_tds(scale_t *s, packet_t p)
{
    return p.type == TDS && p.id && p.id == scale_waiting(s) &&
           p.tds_milli > 0 && p.tds_milli < 100000 && flow_event(&s->f, FLOW_TDS, p.tds_milli / 1000.f);
}

bool scale_frame(scale_t *s, int64_t now, float t, float dt, int press, fx_input_t *in)
{
    if (s->online && now - s->seen_us > SCALE_MAX_AGE_US) scale_sensor_lost(s);
    flow_t *f = &s->f;
    flow_state_t old = f->state;
    bool timer = f->timer_run;
    if (old == FLOW_BREW) f->brew_t = ((now-s->onset_us) - s->duo.paused_gap_us)*1e-6f - dt;
    const bool broken = old == FLOW_BREW && s->interrupted;
    if (broken) flow_quality(f, false, false);
    flow_tick(f,dt,s->have_live ? s->reference_g : s->gross_cg/100.f,old == FLOW_IDLE ? 0 : s->out/100.f,press);
    // Dismissing an interrupted A5 brew must not publish a stale cup for TDS.
    if (broken && f->state == FLOW_DONE) flow_event(f, FLOW_LEFT_LONG, 0);
    if (f->state == FLOW_IDLE) {
        if (broken) s->interrupted = false;
        if (old != FLOW_IDLE || timer != f->timer_run) cw_duo_reset(&s->duo);
        else if (f->tared) cw_duo_rearm(&s->duo);
    }
    *in = (fx_input_t){
        .t=t, .dt=dt, .mode_t=f->since,
        .mode=f->state == FLOW_BREW ? FX_BREW : f->state == FLOW_DONE ? FX_DONE : FX_IDLE,
        .weight=f->reading-f->zero, .timer=f->timer, .timer_run=f->timer_run, .tared=f->tared,
        .dose_feedback=(f->feedback>0)-(f->feedback<0),
        .press=f->press, .press_t=f->press_t, .log_water=s->log_water, .log_out=s->log_out
    };
    if (in->mode != FX_IDLE) {
        in->brew_t=f->brew_t;
        in->dose=f->dose;
        in->water=s->water/100.f;
        in->out=s->out/100.f;
        if (in->mode == FX_BREW) {
            in->flow=s->rate;
            in->out_flow=s->out_rate;
            if (s->duo.phase == CW_DUO_LIFT_HOLD && s->duo.lift_since > 0) {
                int64_t held_us = now - s->duo.lift_since;
                float rem = 1.0f - (float)held_us / (float)CW_DUO_LIFT_HOLD_US;
                in->lift_hold_frac = rem < 0.001f ? 0.001f : (rem > 1.0f ? 1.0f : rem);
            }
            if (s->duo.event_count > 0) {
                const cw_brew_evt_t *ev = &s->duo.events[s->duo.event_count - 1];
                float age = in->brew_t - (float)(ev->brew_us * 1e-6);
                if (age >= 0.0f && age < 2.0f) {
                    in->evt_type = (uint8_t)ev->type;
                    in->evt_age = age;
                }
            }
        }
        in->log_n=s->n;
        in->tds=f->tds;
        in->tds_t=f->tds_since;
    }
    in->missing = (!s->online || (in->mode == FX_BREW && s->interrupted));
    if (s->have_live && !in->missing && in->mode != FX_DONE) {
        float g = f->tared ? 0 : s->live_g - f->zero;
        if (in->mode == FX_BREW) {
            g = s->live_g - (s->duo.zero[0] + s->duo.top_dose_offset_cg)/100.f;
            // Avoid previewing a lifted dripper or disturbance spike while the slower event path catches up.
            if (s->duo.phase == CW_DUO_LIFT_HOLD || s->duo.lift_since || s->duo.cup_lift_since ||
                s->duo.dist_active || g < in->water-5.f) g = in->water;
            if (g < 0) g = 0;
        }
        // Large changes are immediate. Confirm a small shift across several
        // frames so the last digit neither latches on a spike nor sticks at zero.
        float gap = fabsf(g-s->shown_g);
        int dir = gap < .068f ? 0 : (g > s->shown_g ? 1 : -1);
        if (dir != s->digit_dir) {
            s->digit_since = now;
            s->digit_dir = dir;
        }
        int64_t held = now - s->digit_since;
        if (old != f->state || f->tared || gap >= .14f ||
            (gap >= .08f && held >= 16000) || (dir && held >= 100000)) {
            s->shown_g = roundf(g*10.f)*.1f;
            s->digit_dir = 0;
        }
        if (in->mode == FX_IDLE) in->weight = s->shown_g;
        else in->water = s->shown_g;
    }
    return f->state != FLOW_OFF;
}
