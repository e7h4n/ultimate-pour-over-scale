/* SPDX-License-Identifier: Apache-2.0 */
#include "flow.h"
#include <string.h>
#include <math.h>

static void cancel(flow_t *f)
{
    f->pending_dg = 0;
    f->feedback = 0;
}

void flow_quality(flow_t *f, bool valid, bool stable)
{
    f->valid = valid;
    f->stable = valid && stable;
    if (!f->stable) cancel(f);
}

static void reset_dose(flow_t *f)
{
    f->dose = f->saved_dg ? f->saved_dg / 10.f : 0.f;  // No measured or saved dose.
}

void flow_saved(flow_t *f, uint16_t dg, bool success)
{
    if (!dg || dg != f->writing_dg) return;
    f->writing_dg = 0;
    f->save_requested = false;
    if (success) f->saved_dg = dg;
    if (f->pending_dg == dg && f->state == FLOW_IDLE) {
        f->feedback = success ? 1.5f : -1.5f;
        if (success) f->pending_dg = 0;
    }
}

static void enter(flow_t *f, flow_state_t s)
{
    cancel(f);
    f->state = s;
    f->since = 0;
    f->quiet = 0;
    if (s == FLOW_IDLE) {
        f->timer = 0;
        f->timer_run = false;
    }
}

static bool tare(flow_t *f, bool coffee)
{
    const float shown = f->reading - f->zero;
    if (!f->valid) return false;
    if (coffee && f->pending_dg && f->stable && fabsf(shown) < 0.05f) {
        if (f->writing_dg) return false;
        f->writing_dg = f->pending_dg;
        f->save_requested = true;
        f->feedback = 0;
        return true;
    }
    cancel(f);
    if (coffee && shown >= FLOW_DOSE_MIN && shown <= FLOW_DOSE_MAX) {
        uint16_t dg = (uint16_t)(shown * 10.f + 0.5f);
        f->dose = dg / 10.f;
        if (f->stable && !f->writing_dg && dg != f->saved_dg) f->pending_dg = dg;
    }
    f->zero = f->reading;
    f->tared = true;
    return true;
}

void flow_init(flow_t *f, float dose)
{
    memset(f, 0, sizeof *f);
    if (dose >= FLOW_DOSE_MIN && dose <= FLOW_DOSE_MAX)
        f->saved_dg = (uint16_t)(dose * 10.f + 0.5f);
    reset_dose(f);
    flow_quality(f, true, true);
}

bool flow_event(flow_t *f, flow_event_t e, float value)
{
    if (e == FLOW_LEFT || e == FLOW_LEFT_LONG || e == FLOW_RIGHT || e == FLOW_RIGHT_LONG) {
        f->quiet = 0;
    }
    if (e == FLOW_LEFT || e == FLOW_LEFT_LONG) cancel(f);
    switch (f->state) {
    case FLOW_IDLE:
        switch (e) {
        case FLOW_LEFT:
            f->timer_run = !f->timer_run;
            return true;
        case FLOW_LEFT_LONG:
            f->timer = 0;
            f->timer_run = false;
            return true;
        case FLOW_RIGHT:
            return tare(f, !f->timer_run && !f->timer);
        case FLOW_DOSE_TAP: {
            /* Full-touch digit tap in READY: lock current weight as cup dose without zeroing. */
            if (f->timer_run || f->timer > 0 || !f->valid) return false;
            const float shown = f->reading - f->zero;
            if (shown < FLOW_DOSE_MIN || shown > FLOW_DOSE_MAX) return false;
            uint16_t dg = (uint16_t)(shown * 10.f + 0.5f);
            f->dose = dg / 10.f;
            if (f->stable && !f->writing_dg && dg != f->saved_dg) {
                f->writing_dg = dg;
                f->save_requested = true;
            }
            f->feedback = 1.5f;
            return true;
        }
        case FLOW_RIGHT_LONG:
            enter(f, FLOW_OFF);
            return true;
        case FLOW_POUR:
            if (f->timer_run || f->timer > 0) {
                return false; /* the stopwatch is in use: a plain scale */
            }
            enter(f, FLOW_BREW);
            f->out_locked = false;
            f->brew_t = value;
            f->tds = 0;
            return true;
        default:
            return false;
        }
    case FLOW_BREW:
        switch (e) {
        case FLOW_LEFT:
        case FLOW_BREW_END:
            enter(f, FLOW_DONE);
            return true;
        case FLOW_LEFT_LONG:
            enter(f, FLOW_IDLE);
            return true;
        case FLOW_RIGHT:
            if (!f->valid || f->out_locked || f->out >= FLOW_OUT_LOCK) {
                return false; /* coffee is coming out: this is a brew, the tare would spoil it */
            }
            enter(f, FLOW_IDLE);
            return tare(f, true);
        case FLOW_RIGHT_LONG:
            enter(f, FLOW_OFF);
            return true;
        default:
            return false;
        }
    case FLOW_DONE:
        switch (e) {
        case FLOW_HOT_RESUME:
            /* Reversible summary: dripper returned before clearing -> resume live brew! */
            enter(f, FLOW_BREW);
            f->tds = 0;
            return true;
        case FLOW_TDS:
            if (f->tds > 0 || !(value > 0 && value < 100)) {
                return false;
            }
            f->tds = value;
            f->tds_since = 0;
            return true;
        case FLOW_LEFT_LONG:
            reset_dose(f);
            if (f->valid) f->zero = f->reading;
            enter(f, FLOW_IDLE);
            return true;
        case FLOW_RIGHT_LONG:
            enter(f, FLOW_OFF);
            return true;
        default:
            return false;
        }
    case FLOW_OFF:
        if (e == FLOW_LEFT || e == FLOW_LEFT_LONG || e == FLOW_RIGHT || e == FLOW_RIGHT_LONG) {
            reset_dose(f);
            if (f->valid) f->zero = f->reading;
            enter(f, FLOW_IDLE);
            return true;
        }
        return false;
    }
    return false;
}

void flow_tick(flow_t *f, float dt, float reading, float out, int press)
{
    f->tared = false;
    if (press == 1 || fabsf(reading - f->zero) >= 0.05f) cancel(f);
    if (f->feedback > 0) f->feedback = fmaxf(0, f->feedback - dt);
    if (f->feedback < 0) f->feedback = fminf(0, f->feedback + dt);
    if (f->state == FLOW_BREW && out >= FLOW_OUT_LOCK) f->out_locked = true;
    f->reading = reading;
    f->out = out;
    f->since += dt;
    f->quiet += dt;
    if (f->state == FLOW_IDLE && f->timer_run) {
        f->timer += dt;
    } else if (f->state == FLOW_BREW) {
        f->brew_t += dt;
    } else if (f->state == FLOW_DONE && f->tds > 0) {
        f->tds_since += dt;
    }
    if (press != f->press) {
        const int was = f->press;
        const bool shortly = was && !f->press_done && f->press_t < FLOW_LONG_PRESS;
        f->press = press;
        f->press_t = 0;
        f->press_done = false;
        if (press && f->state == FLOW_OFF) { /* switching on is all this press does */
            flow_event(f, press == 1 ? FLOW_LEFT : FLOW_RIGHT, 0);
            f->press_done = true;
        } else if (shortly && !press) { /* let go soon enough: a short press */
            flow_event(f, was == 1 ? FLOW_LEFT : FLOW_RIGHT, 0);
        }
    } else if (press) {
        f->press_t += dt;
        f->quiet = 0;
        if (!f->press_done && f->press_t >= (press == 1 ? FLOW_LONG_PRESS : FLOW_OFF_PRESS)) {
            flow_event(f, press == 1 ? FLOW_LEFT_LONG : FLOW_RIGHT_LONG, 0);
            f->press_done = true;
        }
    }
    if ((f->state == FLOW_IDLE || f->state == FLOW_DONE) && f->quiet >= FLOW_IDLE_OFF) {
        enter(f, FLOW_OFF);
    }
}
