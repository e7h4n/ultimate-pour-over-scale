/* PC run of the look of the scale (main/fx_*.c and main/flow.c, the same code the firmware uses):
 *   fx_sim 0 <from> <seconds> [pictures per second, default 60]
 * Shows the made-up brew with its made-up hand (fx_demo_step, fx_demo_hand) from second <from> on:
 *     0 the idle state (stopwatch started, paused, reset; tare)      10 somebody pours: the brew
 *    80 the brew is over, no strength measured yet                    88 the strength is there
 *   100 back in the idle state, then off                             105 the end
 * Writes the pictures as the panel shows them lying on its long side: 960 x 192, RGB24, to stdout. A grey spot marks
 * the button that is pressed (only here, the panel does not show it).
 *   fx_sim check : see check()
 *   fx_sim flow  : the scale logic alone, see flow_check() */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "flow.h"
#include "fx.h"

#define FB_BYTES ((size_t)240 * 960 * 3)
static uint8_t s_fb[2][240 * 960 * 3];

static void *get(size_t n)
{
    return malloc(n);
}

/* Before the first picture every pixel of both frame buffers holds a colour that no effect produces. */
static void mark(void)
{
    for (size_t i = 0; i < sizeof s_fb; i += 3) {
        ((uint8_t *)s_fb)[i] = 0x01;
        ((uint8_t *)s_fb)[i + 1] = 0xFE;
        ((uint8_t *)s_fb)[i + 2] = 0x03;
    }
}

static void draw(int fx, const fx_input_t *in, uint8_t *fb)
{
    fx_target(fb);
    fx_update(fx, in);
    for (int pass = 0; pass < fx_passes(fx); pass++) {
        for (int part = 0; part < 2; part++) {
            fx_work(fx, pass, part, 2, fb);
        }
    }
}

/* fx_sim check: every effect twice (so that each one has to come back after the other had the shared memory)
 * through the whole made-up brew at 20 pictures per second: idle, brew, result without and with the strength, idle
 * again, off. Drawn in two parts into two frame buffers that take turns, like the firmware does. Checks that only
 * the visible columns of the frame buffers are written, that all of them are written, that every state shows
 * something, and that the picture does not stand still while somebody pours. */
static int check(void)
{
    const fx_alloc_t alloc = {get, get};
    if (!fx_init(&alloc)) {
        printf("FAIL  fx_init\n");
        return 1;
    }
    int bad = 0;
    for (int round = 0; round < 2 * FX_COUNT; round++) {
        const int fx = round % FX_COUNT;
        mark();
        static uint8_t before[240 * 960 * 3];
        unsigned long lit[4] = {0}, pictures[4] = {0}, changed = 0, brewed = 0;
        int black_wrong = 0;
        fx_demo_start();
        const float dt = 1.0f / 20.0f;
        for (int f = 0; (float)f * dt < FX_TOUR_SECONDS; f++) {
            fx_input_t in;
            const bool on = fx_demo_step(dt, fx_demo_hand((float)f * dt), &in);
            in.t = (float)f * dt;
            in.dt = dt;
            uint8_t *fb = s_fb[f & 1];
            memcpy(before, fb, FB_BYTES);
            if (!on) {
                fx_black(fb);
                for (int x = 0; x < FX_W; x++) {
                    const uint8_t *col = fx_column(fb, x);
                    for (int i = 0; i < FX_H * 3; i++) {
                        black_wrong += col[i] != 0;
                    }
                }
                continue;
            }
            draw(fx, &in, fb);
            const int state = in.mode == FX_DONE ? (in.tds > 0 ? 3 : 2) : (int)in.mode;
            unsigned long n = 0;
            for (int x = 0; x < FX_W; x++) {
                const uint8_t *col = fx_column(fb, x);
                for (int y = 0; y < FX_H; y++) {
                    n += col[y * 3] > 40 || col[y * 3 + 1] > 40 || col[y * 3 + 2] > 40;
                }
            }
            lit[state] += n;
            pictures[state]++;
            if (in.mode == FX_BREW && f >= 2) {
                brewed++;
                changed += memcmp(before, fb, FB_BYTES) != 0;
            }
        }
        int outside = 0, unwritten = 0;
        for (int b = 0; b < 2; b++) {
            for (int line = 0; line < 960; line++) {
                const uint8_t *p = s_fb[b] + (size_t)line * 240 * 3;
                for (int x = 0; x < 240; x++, p += 3) {
                    const int marked = p[0] == 0x01 && p[1] == 0xFE && p[2] == 0x03;
                    if (x < 24 || x >= 216) {
                        outside += !marked;
                    } else {
                        unwritten += marked;
                    }
                }
            }
        }
        int dark = 0;
        for (int s = 0; s < 4; s++) {
            dark += !pictures[s] || lit[s] / pictures[s] < 1500;
        }
        const int ok = !outside && !unwritten && !black_wrong && !dark && brewed > 1000 && changed * 100 >= brewed * 95;
        printf("%s  effect %d (%s)%s: %d bytes outside the visible columns, %d visible pixels never written, lit pixels per "
               "picture: idle %lu, brew %lu, result %lu, result with strength %lu; %lu of %lu pictures of the brew differ from "
               "the one before in the same buffer; %d bytes not black while off\n",
               ok ? "PASS" : "FAIL", fx + 1, fx_name(fx), round < FX_COUNT ? "" : " again", outside, unwritten,
               pictures[0] ? lit[0] / pictures[0] : 0, pictures[1] ? lit[1] / pictures[1] : 0,
               pictures[2] ? lit[2] / pictures[2] : 0, pictures[3] ? lit[3] / pictures[3] : 0, changed, brewed, black_wrong);
        bad += !ok;
    }
    return bad;
}

/* fx_sim flow: the scale logic (flow.c) against what it has to do. */
static int s_bad;
static void expect(bool ok, const char *what)
{
    printf("%s  flow: %s\n", ok ? "PASS" : "FAIL", what);
    s_bad += !ok;
}

static void hold(flow_t *f, int side, float seconds, float reading, float out)
{
    for (float s = 0; s < seconds; s += 0.01f) {
        flow_tick(f, 0.01f, reading, out, side);
    }
    flow_tick(f, 0.01f, reading, out, 0);
}

static int flow_check(void)
{
    flow_t f;
    flow_init(&f, 15.0f);
    hold(&f, 1, 0.1f, 0, 0);
    hold(&f, 0, 2.0f, 0, 0);
    expect(f.state == FLOW_IDLE && f.timer_run && f.timer > 1.9f && f.timer < 2.2f, "idle, left short: the stopwatch runs");
    hold(&f, 1, 0.1f, 0, 0);
    const float paused = f.timer;
    hold(&f, 0, 1.0f, 0, 0);
    expect(!f.timer_run && f.timer == paused, "idle, left short again: the stopwatch pauses");
    expect(!flow_event(&f, FLOW_POUR, 0.7f) && f.state == FLOW_IDLE, "idle, stopwatch in use: pouring leaves it a plain scale");
    hold(&f, 1, 1.0f, 0, 0);
    expect(f.timer == 0 && !f.timer_run && f.state == FLOW_IDLE, "idle, left long: the stopwatch is back at 0, once");
    hold(&f, 2, 0.1f, 418.0f, 0);
    expect(f.zero == 418.0f && f.dose == 15.0f && f.tared, "idle, right short: tare; 418 g are no dose");
    hold(&f, 2, 0.1f, 418.0f + 16.5f, 0);
    expect(f.zero == 434.5f && f.dose > 16.49f && f.dose < 16.51f, "idle, right short with 16.5 g on: tare, and that is the dose");
    hold(&f, 2, 1.2f, 434.5f, 0);
    expect(f.state == FLOW_IDLE && f.zero == 434.5f, "idle, right held 1.2 s and let go: nothing");
    expect(flow_event(&f, FLOW_POUR, 0.7f) && f.state == FLOW_BREW && f.brew_t == 0.7f, "idle, stopwatch at 0, somebody pours: the brew, its clock set back to the first water");
    hold(&f, 2, 0.1f, 440.0f, 0.2f);
    expect(f.state == FLOW_IDLE && f.zero == 440.0f && f.dose > 5.49f && f.dose < 5.51f, "brew, right short before anything came out: it was ground coffee - tare, dose, idle");
    flow_event(&f, FLOW_POUR, 0.7f);
    hold(&f, 2, 0.1f, 500.0f, 12.0f);
    expect(f.state == FLOW_BREW && f.zero == 440.0f, "brew, right short while coffee comes out: nothing");
    hold(&f, 1, 1.0f, 500.0f, 12.0f);
    expect(f.state == FLOW_IDLE, "brew, left long: no brew, idle");
    flow_event(&f, FLOW_POUR, 0.7f);
    hold(&f, 0, 30.0f, 600.0f, 100.0f);
    expect(f.state == FLOW_BREW && f.brew_t > 30.6f && f.brew_t < 30.8f, "brew: the clock runs");
    expect(flow_event(&f, FLOW_BREW_END, 0) && f.state == FLOW_DONE, "brew, dripper lifted: the result");
    const float bt = f.brew_t;
    hold(&f, 1, 0.1f, 300.0f, 100.0f);
    hold(&f, 2, 0.1f, 300.0f, 100.0f);
    expect(f.state == FLOW_DONE && f.brew_t == bt && f.tds == 0, "result: short presses do nothing, the clock stands");
    expect(flow_event(&f, FLOW_TDS, 1.3f) && f.tds == 1.3f && f.state == FLOW_DONE, "result: the strength comes in");
    hold(&f, 1, 1.0f, 300.0f, 100.0f);
    expect(f.state == FLOW_IDLE && f.timer == 0 && !f.timer_run && f.zero == 300.0f, "result, left long: idle, stopwatch 0, scale 0");
    flow_event(&f, FLOW_POUR, 0.7f);
    hold(&f, 1, 0.1f, 300.0f, 50.0f);
    expect(f.state == FLOW_DONE && f.tds == 0, "brew, left short: ended by hand; the old strength is gone");
    hold(&f, 2, 2.2f, 300.0f, 50.0f);
    expect(f.state == FLOW_OFF, "right held 2 s: off");
    hold(&f, 1, 1.5f, 300.0f, 0);
    expect(f.state == FLOW_IDLE && !f.timer_run && f.timer == 0, "off, a press of any length: on, and nothing else");
    hold(&f, 0, 599.0f, 300.0f, 0);
    const bool still = f.state == FLOW_IDLE;
    hold(&f, 0, 2.0f, 300.0f, 0);
    expect(still && f.state == FLOW_OFF, "idle for 10 minutes without a press: off");
    hold(&f, 2, 0.1f, 300.0f, 0);
    flow_event(&f, FLOW_POUR, 0.7f);
    hold(&f, 0, 700.0f, 300.0f, 0);
    expect(f.state == FLOW_BREW, "a brew is never switched off for being quiet");
    return s_bad;
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "check")) {
        return check();
    }
    if (argc == 2 && !strcmp(argv[1], "flow")) {
        return flow_check();
    }
    if (argc < 4) {
        fprintf(stderr, "usage: fx_sim 0 <from second> <seconds> [fps] | fx_sim check | fx_sim flow\n");
        return 2;
    }
    const int fx = atoi(argv[1]);
    const float start = (float)atof(argv[2]), seconds = (float)atof(argv[3]);
    const int fps = argc > 4 ? atoi(argv[4]) : 60;
    const fx_alloc_t alloc = {get, get};
    if (fx < 0 || fx >= FX_COUNT || !fx_init(&alloc)) {
        fprintf(stderr, "fx_init failed\n");
        return 1;
    }
    mark(); /* whatever is in the buffers before must not show */
    static uint8_t out[FX_W * FX_H * 3];
    const int frames = (int)(seconds * (float)fps);
    const float dt = 1.0f / (float)fps;
    fx_demo_start();
    fx_input_t in;
    float T = 0;
    for (; T < start; T += dt) {
        fx_demo_step(dt, fx_demo_hand(T), &in);
    }
    for (int f = 0; f < frames; f++, T += dt) {
        const bool on = fx_demo_step(dt, fx_demo_hand(T), &in);
        in.t = (float)f * dt;
        in.dt = dt;
        uint8_t *fb = s_fb[f & 1];
        if (on) {
            draw(fx, &in, fb);
        } else {
            fx_black(fb);
        }
        for (int x = 0; x < FX_W; x++) {
            const uint8_t *col = fx_column(fb, x);
            for (int y = 0; y < FX_H; y++) {
                const uint8_t *s = col + (FX_H - 1 - y) * 3;
                uint8_t *d = out + ((size_t)y * FX_W + x) * 3;
                d[0] = s[2];
                d[1] = s[1];
                d[2] = s[0];
            }
        }
        if (in.press) { /* the pressed button: a plain grey spot */
            const int cx = in.press == 1 ? 60 : 900, cy = 176;
            for (int y = -7; y <= 7; y++) {
                for (int x = -7; x <= 7; x++) {
                    if (x * x + y * y <= 52) {
                        uint8_t *d = out + ((size_t)(cy + y) * FX_W + cx + x) * 3;
                        d[0] = d[1] = d[2] = 170;
                    }
                }
            }
        }
        fwrite(out, 1, sizeof out, stdout);
    }
    return 0;
}
