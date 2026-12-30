// SPDX-License-Identifier: MIT
#include "duo.h"
#include <string.h>
void cw_duo_reset(cw_duo_t *d) {memset(d,0,sizeof *d);}
void cw_duo_rearm(cw_duo_t *d) {
    memset(d->gain,0,sizeof d->gain);
    memset(d->rise,0,sizeof d->rise);
    d->phase=CW_DUO_ARMED;
}
static const cw_duo_sample_t *at(const cw_duo_ring_t *r,unsigned k) {return &r->s[(r->next+CW_DUO_HISTORY-1-k)%CW_DUO_HISTORY];}
static void push(cw_duo_ring_t *r,int64_t us,int32_t cg) {
    r->s[r->next]=(cw_duo_sample_t){us,cg};r->next=(r->next+1)%CW_DUO_HISTORY;if(r->count<CW_DUO_HISTORY)r->count++;
}
static void settle(cw_duo_t *d,int32_t v,int64_t us) {
    // Flag >40 g/s upward impulses (e.g. pressing a Switch valve lever) so transient
    // mechanical presses cannot pollute level_cg; genuine water plateaus still settle.
    if(d->total_prev_valid&&us>d->total_prev_us) {
        int64_t dg=(int64_t)v-d->total_prev_cg,dt=us-d->total_prev_us;
        if(dg>CW_DUO_SETTLE_CG&&dg*1000000/dt>CW_DUO_START_FLOW_MAX_CGPS)d->settle_impulse=true;
    }
    d->total_prev_valid=true;d->total_prev_cg=v;d->total_prev_us=us;
    if(d->settle_impulse&&d->level_valid&&v<=d->level_cg+CW_DUO_SERVER_DROP_CG)d->settle_impulse=false;
    int32_t lo=v<d->settle_min?v:d->settle_min,hi=v>d->settle_max?v:d->settle_max;
    if(!d->settling||hi-lo>CW_DUO_SETTLE_CG) {
        d->settling=true;d->settle_min=d->settle_max=v;d->settle_first=d->settle_last=us;return;
    }
    d->settle_min=lo;d->settle_max=hi;d->settle_last=us;
}
static bool settled(const cw_duo_t *d,int64_t now) {
    int64_t req=d->settle_impulse?CW_DUO_IMPULSE_SETTLE_US:CW_DUO_SETTLE_US;
    return d->settling&&now-d->settle_first>=req;
}
static void track_cup_high(cw_duo_t *d,int32_t g_cup,int64_t us) {
    bool smooth=true;
    if(d->cup_prev_valid&&us>d->cup_prev_us) {
        int64_t dg=(int64_t)g_cup-d->cup_prev_cg,dt=us-d->cup_prev_us;
        if(dg>CW_DUO_SETTLE_CG&&dg*1000000/dt>CW_DUO_CUP_MAX_CGPS)smooth=false;
        if(dg>=-CW_DUO_SETTLE_CG&&dg<=CW_DUO_SETTLE_CG) {
            if(!d->cup_flat_since)d->cup_flat_since=d->cup_prev_us;
        } else d->cup_flat_since=0;
    } else d->cup_flat_since=0;
    d->cup_prev_valid=true;d->cup_prev_cg=g_cup;d->cup_prev_us=us;
    bool settled_cup=d->cup_flat_since&&us-d->cup_flat_since>=500000;
    if((smooth||settled_cup)&&g_cup>d->cup_high_cg)d->cup_high_cg=g_cup;
}
static int32_t value_at(const cw_duo_ring_t *r,int64_t t) {
    for(unsigned k=0;k<r->count;k++)if(at(r,k)->us<=t)return at(r,k)->cg;
    return r->count?at(r,r->count-1)->cg:0;
}
void cw_duo_weights(cw_duo_t *d,int64_t us,int32_t total,int32_t server) {
    if(us<=d->raw_us)return;
    d->raw_us=us;
    d->raw[0]=total;
    d->raw[1]=server;
    if(d->phase==CW_DUO_ARMED) {
        cw_pour_weight(&d->pour[0],us,total);
        cw_pour_weight(&d->pour[1],us,server);
        return;
    }
    d->water_cg=total-d->zero[0];
    d->out_cg=server-d->zero[1];
    push(&d->gain[0],us,d->water_cg);
    push(&d->gain[1],us,d->out_cg);
    settle(d,d->water_cg,us);
    track_cup_high(d,d->out_cg,us);
}

static void out_flow(cw_duo_t *d,int64_t now) {
    const cw_duo_ring_t *r=&d->gain[1];
    if(!r->count)return;
    int32_t old=value_at(r,now-CW_DUO_FLOW_US);
    int64_t rate=(int64_t)(d->out_cg-old)*1000000/CW_DUO_FLOW_US;
    d->out_cgps=rate>0?(int32_t)rate:0;
}

static cw_duo_start_t start_brew(cw_duo_t *d, unsigned trigger, int64_t now) {
    const cw_duo_rise_t *rise = &d->rise[trigger];
    memcpy(d->zero, rise->zero, sizeof d->zero);
    d->water_cg = d->raw[0] - d->zero[0];
    d->out_cg = d->raw[1] - d->zero[1];
    // A server rise alone cannot start a brew. The total must corroborate it.
    if (trigger == 1 && (d->water_cg < CW_DUO_START_GAIN_CG || d->water_cg < d->out_cg)) {
        cw_duo_reset(d);
        return CW_DUO_WAIT;
    }
    d->onset_us = rise->onset_us;
    d->phase = CW_DUO_BREWING;
    push(&d->gain[0], now, d->water_cg);
    push(&d->gain[1], now, d->out_cg);
    return CW_DUO_START;
}

static bool in_start_band(int64_t dg, int64_t dt) {
    if (dg <= 0 || dt <= 0) return false;
    int64_t flow = dg * 1000000 / dt;
    return flow >= CW_DUO_START_FLOW_MIN_CGPS && flow <= CW_DUO_START_FLOW_MAX_CGPS;
}
static bool weight_confirms_pour(cw_duo_t *d, unsigned scale, int64_t us, int32_t cg) {
    cw_duo_rise_t *rise = &d->rise[scale];
    if (!d->raw_us) return false;

    if (rise->frames) {
        int64_t dt = us - rise->last_us;
        int64_t dg = (int64_t)cg - rise->last_cg;
        if (dt <= 0) return false;
        if (dg == 0) {
            if (dt >= CW_DUO_START_STALL_US) rise->frames = 0;
            return false;
        }
        if (dt <= CW_POUR_GAP_US && in_start_band(dg, dt)) {
            rise->last_us = us;
            rise->last_cg = cg;
            rise->frames++;
            return rise->frames >= CW_DUO_START_FRAMES &&
                   us - rise->onset_us >= CW_DUO_START_US &&
                   (int64_t)cg - rise->zero[scale] >= CW_DUO_START_GAIN_CG;
        }
        // Any out-of-band step (drop, >40 g/s impact, <0.3 g/s drift, or >1 s gap) resets.
        rise->frames = 0;
        if (dt <= CW_POUR_GAP_US) return false;
    }

    // Freeze both zeros at the first in-band rise above the pre-pour plateau.
    int64_t step_dg = (int64_t)cg - d->raw[scale];
    int64_t step_dt = us - d->raw_us;
    if (step_dt > CW_POUR_GAP_US || !in_start_band(step_dg,step_dt)) return false;

    unsigned other = 1 - scale;
    if (!cw_pour_zero(&d->pour[scale], us, &rise->zero[scale])) return false;
    int64_t previous = (int64_t)d->raw[scale] - rise->zero[scale];
    int64_t delta = (int64_t)cg - rise->zero[scale];
    if (previous >= -CW_POUR_SPREAD_CG && previous <= CW_POUR_SPREAD_CG &&
        delta >= CW_POUR_ONSET_CG &&
        cw_pour_zero(&d->pour[other], us, &rise->zero[other])) {
        rise->onset_us = us;
        rise->last_us = us;
        rise->last_cg = cg;
        rise->frames = 1;
    }
    return false;
}
cw_duo_start_t cw_duo_ready_weights(cw_duo_t *d, int64_t us, int32_t cg0, int32_t cg1) {
    if (d->phase != CW_DUO_ARMED) return CW_DUO_WAIT;
    if (us <= d->raw_us) return CW_DUO_WAIT;
    bool p0 = weight_confirms_pour(d, 0, us, cg0);
    bool p1 = weight_confirms_pour(d, 1, us, cg1);
    cw_duo_weights(d, us, cg0, cg1);
    if (!p0 && !p1) return CW_DUO_WAIT;
    unsigned trigger = p0 && p1
        ? ((int64_t)cg1 - d->rise[1].zero[1] > (int64_t)cg0 - d->rise[0].zero[0] ? 1 : 0)
        : (p0 ? 0 : 1);
    return start_brew(d, trigger, us);
}
static int32_t prior_cup_rate(const cw_duo_ring_t *r, unsigned prev_k) {
    const cw_duo_sample_t *prev = at(r, prev_k);
    const cw_duo_sample_t *old = prev;
    for (unsigned j = prev_k + 1; j < r->count; j++) {
        old = at(r, j);
        if (prev->us - old->us >= CW_DUO_CUP_BASE_US) break;
    }
    int64_t span = prev->us - old->us;
    if (span < 400000) return 0;
    int64_t rate = ((int64_t)prev->cg - old->cg) * 1000000 / span;
    return rate > 0 ? (int32_t)rate : 0;
}
// Walk backward from lift_us along the cup curve, stripping any trailing grab/press
// spikes or vibration without using a fixed time offset. Stops once 0.6 s of
// contiguous smooth/flat readings is seen before the lift or disturbance.
static bool clean_cup_before(const cw_duo_ring_t *r, int64_t lift_us, int32_t *out_cg, int64_t *end_us) {
    unsigned pre = r->count;
    for (unsigned k = 0; k < r->count; k++) {
        if (at(r, k)->us < lift_us) { pre = k; break; }
    }
    if (pre >= r->count) return false;
    unsigned clean = pre;
    int64_t clean_span_end = at(r, pre)->us;
    for (unsigned k = pre; k + 1 < r->count; k++) {
        const cw_duo_sample_t *cur = at(r, k);
        const cw_duo_sample_t *prev = at(r, k + 1);
        if (lift_us - cur->us > CW_DUO_CUP_LOOKBACK_US) break;
        int64_t dt = cur->us - prev->us;
        int64_t dg = (int64_t)cur->cg - prev->cg;
        bool anomaly = false;
        if (dt > 0) {
            int64_t rate = dg * 1000000 / dt;
            int32_t base = prior_cup_rate(r, k + 1);
            int64_t spike_lim = (int64_t)base * 3;
            if (spike_lim < CW_DUO_CUP_SPIKE_MIN_CGPS) spike_lim = CW_DUO_CUP_SPIKE_MIN_CGPS;
            if (rate > CW_DUO_CUP_MAX_CGPS || rate < CW_DUO_CUP_MIN_CGPS || dg < -CW_DUO_SETTLE_CG ||
                (dg > CW_DUO_SETTLE_CG && rate > spike_lim)) {
                anomaly = true;
            }
        }
        if (anomaly) {
            clean = k + 1;
            clean_span_end = prev->us;
        } else if (clean_span_end - prev->us >= CW_DUO_CUP_CLEAN_US) {
            break;
        }
    }
    *out_cg = at(r, clean)->cg;
    int64_t start_us = clean > 0 ? at(r, clean - 1)->us : lift_us;
    *end_us = start_us < lift_us ? start_us : lift_us;
    return true;
}
// A5: the first decimated sample on an otherwise constant plateau may
// straddle the stop. Do not let that single extremum bias the recorded mass.
static int32_t plateau_median(const cw_duo_t *d) {
    const cw_duo_ring_t *r=&d->gain[0];
    int32_t v[CW_DUO_HISTORY];
    unsigned n=0;
    for(unsigned k=0;k<r->count;k++) {
        const cw_duo_sample_t *p=at(r,k);
        if(p->us<d->settle_first || d->settle_last-p->us>CW_DUO_SETTLE_US) break;
        unsigned j=n++;
        while(j && v[j-1]>p->cg) {v[j]=v[j-1]; j--;}
        v[j]=p->cg;
    }
    if(n<3) return (d->settle_min+d->settle_max)/2;
    return (v[n/2]+v[(n-1)/2])/2;
}
cw_duo_event_t cw_duo_step(cw_duo_t *d,int64_t now) {
    if(d->phase!=CW_DUO_BREWING)return CW_DUO_NONE;
    out_flow(d,now);
    // Path B: lifting the server (or whole setup) after >= 15 g beverage ends the brew
    // once the cup stays >= 30 g below its clean high for 1.2 s.
    if(d->cup_high_cg>=CW_DUO_CUP_LIFT_MIN_CG&&d->out_cg<=d->cup_high_cg-CW_DUO_LIFT_CG) {
        if(!d->cup_lift_since)d->cup_lift_since=d->raw_us;
        else if(now-d->cup_lift_since>=CW_DUO_CUP_LIFT_US) {
            int32_t clean_out=d->cup_high_cg;
            int64_t end_us=d->cup_lift_since;
            clean_cup_before(&d->gain[1],d->cup_lift_since,&clean_out,&end_us);
            int32_t end_water=d->level_valid?d->level_cg:value_at(&d->gain[0],end_us);
            d->phase=CW_DUO_ENDED;d->end_us=end_us;d->end_water=end_water;d->end_out=clean_out;
            return CW_DUO_LIFTED;
        }
    } else d->cup_lift_since=0;
    // Path A: lifting the dripper only (total drops >= 30 g and settles for 1 s while
    // the server remains on the cup scale).
    if(d->level_valid&&d->water_cg<=d->level_cg-CW_DUO_LIFT_CG) {
        if(!d->lift_since) {d->lift_since=d->raw_us;d->lift_out_cg=value_at(&d->gain[1],d->lift_since-1000000);d->lift_server=false;}
        // Latch a correlated server fall until the total mass recovers; server removal
        // settles via Path B above rather than ending with a negative cup reading.
        if(d->out_cg<d->lift_out_cg-CW_DUO_SERVER_DROP_CG)d->lift_server=true;
    } else {d->lift_since=0;d->lift_server=false;}
    if(settled(d,now)) {
        int32_t v=plateau_median(d);
        if(d->level_valid&&d->lift_since&&v<=d->level_cg-CW_DUO_LIFT_CG) {
            if(d->lift_server)return CW_DUO_NONE;
            d->phase=CW_DUO_ENDED;d->end_us=d->lift_since;d->end_water=d->level_cg;d->end_out=d->out_cg;
            return CW_DUO_LIFTED;
        }
        if(!d->level_valid||v>d->level_cg-CW_DUO_LIFT_CG) {
            d->level_cg=v;d->level_valid=true;d->settle_impulse=false;
        }
    }
    return CW_DUO_NONE;
}
