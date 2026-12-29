/* SPDX-License-Identifier: Apache-2.0 */
#include "fx_demo.h"
#include "flow.h"
#include <math.h>
#include <string.h>

/* ---- the demo: a made-up brew on the real scale logic (flow.c) ---- */
static const struct {
    float t0, t1, w0, w1;
} s_pours[] = {{0, 7, 0, 45}, {14, 30, 45, 150}, {34, 48, 150, 255}};
#define DEMO_DOSE 15.0f   /* grams of ground coffee that lie on the scale */
#define DEMO_LIFT 70.0f   /* seconds after the first water: the dripper is lifted */
#define DEMO_TDS 1.30f    /* percent */
#define DEMO_TDS_AFTER 8.0f
#define DEMO_QUIET 15.0f  /* seconds without a press after which the pour begins anyway */
#define DEMO_AFTER_TARE 1.6f

static float pour_weight(float bt, float *flow)
{
    float w = 0, f = 0;
    for (unsigned i = 0; i < sizeof s_pours / sizeof s_pours[0]; i++) {
        if (bt >= s_pours[i].t1) {
            w = s_pours[i].w1;
        } else if (bt > s_pours[i].t0) {
            const float s = (bt - s_pours[i].t0) / (s_pours[i].t1 - s_pours[i].t0);
            const float d = s_pours[i].w1 - s_pours[i].w0;
            w = s_pours[i].w0 + d * s * s * (3 - 2 * s);
            f = d * 6 * s * (1 - s) / (s_pours[i].t1 - s_pours[i].t0);
            f *= 1 + 0.06f * sinf(bt * 1.9f) + 0.03f * sinf(bt * 4.3f); /* a hand is never steady */
        }
    }
    *flow = f;
    return w;
}

static struct {
    flow_t flow;
    float T;       /* seconds since fx_demo_start() */
    float grounds; /* grams of ground coffee on the scale */
    float put_at;  /* T at which new ground coffee is put on; < 0: it lies there */
    float pour_at; /* T at which the pour begins; < 0: not decided yet */
    bool pouring;
    float bt;      /* seconds since the first water */
    float water, out, in_flow, out_flow;
    int brews;
    int n;
    uint16_t log_water[FX_LOG_MAX], log_out[FX_LOG_MAX];
} s_demo;

void fx_demo_start(void)
{
    memset(&s_demo, 0, sizeof s_demo);
    flow_init(&s_demo.flow, DEMO_DOSE);
    s_demo.grounds = DEMO_DOSE;
    s_demo.put_at = s_demo.pour_at = -1;
}

int fx_demo_hand(float s)
{
    static const struct {
        float t0, t1;
        int side;
    } hand[] = {{1.5f, 1.62f, 1},   /* stopwatch starts */
                {4.75f, 4.87f, 1}, /* ... pauses at 0:03 */
                {6.0f, 7.0f, 1},    /* ... back to 0 */
                {8.3f, 8.42f, 2},   /* tare: the 15 g are the dose */
                {99.0f, 100.0f, 1}, /* from the result back to the idle state */
                {101.5f, 103.8f, 2}}; /* off */
    for (unsigned i = 0; i < sizeof hand / sizeof hand[0]; i++) {
        if (s >= hand[i].t0 && s < hand[i].t1) {
            return hand[i].side;
        }
    }
    return 0;
}

bool fx_demo_step(float dt, int press, fx_input_t *in)
{
    flow_t *f = &s_demo.flow;
    s_demo.T += dt;
    /* the world: ground coffee is put on, somebody pours, the dripper drains */
    if (s_demo.put_at >= 0 && s_demo.T >= s_demo.put_at) {
        s_demo.grounds += DEMO_DOSE * dt / 1.5f;
        if (s_demo.grounds >= DEMO_DOSE) {
            s_demo.grounds = DEMO_DOSE;
            s_demo.put_at = -1;
        }
    }
    if (s_demo.pouring) {
        s_demo.bt += dt;
        s_demo.water = pour_weight(s_demo.bt, &s_demo.in_flow);
        /* the bed keeps twice its weight; what stands above it runs out the faster the more there is */
        const float head = s_demo.water - s_demo.out - 2.0f * DEMO_DOSE;
        s_demo.out_flow = head > 0 ? 0.13f * head : 0;
        s_demo.out += s_demo.out_flow * dt;
    }
    const flow_state_t was = f->state;
    flow_tick(f, dt, s_demo.grounds + s_demo.water, s_demo.out, press);
    if (s_demo.pouring && was == FLOW_BREW && f->state != FLOW_BREW) {
        s_demo.pouring = false; /* a button ended the brew, or said that it is none: nobody pours any more */
        s_demo.in_flow = s_demo.out_flow = 0;
        s_demo.brews += f->state == FLOW_DONE;
    }
    /* what a real scale would notice in its load cells */
    if (f->state == FLOW_IDLE && !s_demo.pouring && s_demo.put_at < 0) {
        if (f->tared && s_demo.pour_at < 0) {
            s_demo.pour_at = s_demo.T + DEMO_AFTER_TARE;
        }
        if ((s_demo.pour_at >= 0 && s_demo.T >= s_demo.pour_at) || f->quiet >= DEMO_QUIET) {
            s_demo.pouring = true;
            s_demo.bt = s_demo.water = s_demo.out = 0;
            s_demo.n = 0;
            s_demo.pour_at = -1;
        }
    }
    if (s_demo.pouring && f->state == FLOW_IDLE && s_demo.bt >= 0.5f && s_demo.water >= 1.5f) {
        flow_event(f, FLOW_POUR, s_demo.bt); /* does nothing while the stopwatch is in use */
    }
    if (s_demo.pouring && s_demo.bt >= DEMO_LIFT) { /* the dripper is lifted */
        s_demo.brews += flow_event(f, FLOW_BREW_END, 0);
        s_demo.pouring = false;
        s_demo.in_flow = s_demo.out_flow = 0;
    }
    if (f->state == FLOW_BREW) {
        while (s_demo.n < FX_LOG_MAX && (float)s_demo.n * FX_LOG_STEP <= f->brew_t) {
            s_demo.log_water[s_demo.n] = (uint16_t)(s_demo.water * 10.0f + 0.5f);
            s_demo.log_out[s_demo.n] = (uint16_t)(s_demo.out * 10.0f + 0.5f);
            s_demo.n++;
        }
    }
    if (f->state == FLOW_DONE && f->tds <= 0 && f->since >= DEMO_TDS_AFTER && (s_demo.brews & 1)) {
        flow_event(f, FLOW_TDS, DEMO_TDS);
    }
    if (was != FLOW_IDLE && f->state == FLOW_IDLE) { /* everything is taken off; new ground coffee comes */
        s_demo.grounds = s_demo.water = s_demo.out = 0;
        f->zero = f->reading = 0;
        s_demo.put_at = s_demo.T + 6.0f;
        s_demo.pour_at = -1;
    }

    memset(in, 0, sizeof *in);
    in->mode = f->state == FLOW_BREW ? FX_BREW : f->state == FLOW_DONE ? FX_DONE : FX_IDLE;
    in->mode_t = f->since;
    in->weight = f->reading - f->zero;
    in->timer = f->timer;
    in->timer_run = f->timer_run;
    in->tared = f->tared;
    in->press = f->press;
    in->press_t = f->press_t;
    in->log_water = s_demo.log_water;
    in->log_out = s_demo.log_out;
    if (in->mode != FX_IDLE) {
        in->brew_t = f->brew_t;
        in->dose = f->dose;
        in->water = s_demo.water;
        in->out = s_demo.out;
        in->flow = s_demo.in_flow;
        in->out_flow = s_demo.out_flow;
        in->log_n = s_demo.n;
        in->tds = f->tds;
        in->tds_t = f->tds_since;
    }
    return f->state != FLOW_OFF;
}
