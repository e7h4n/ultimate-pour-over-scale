/* SPDX-License-Identifier: Apache-2.0
 * The real-time look of a coffee scale on its 192 x 960 AMOLED, drawn for the panel lying on its long side (960
 * wide, 192 high; panel column 191 is the top). Pure drawing code, also compiled on a PC by tools/sim/fx_sim.c.
 *   0 "neon" - neon figures over a liquid surface: a wave simulation bends their reflection (fx_neon.c)
 * It shows one of three things, whichever the scale is in (flow.h says how it gets from one to the next):
 *   FX_IDLE - a plain scale: the stopwatch on the left, the weight on the right
 *   FX_BREW - somebody pours: the dripper in the middle, what was poured on the right, the time, the curves, the
 *             ratio and how fast it comes out on the left (the scale has two load cells, one under the dripper and
 *             one under the server)
 *   FX_DONE - the brew is over, nothing drips, so there is no surface: its numbers and its curves; once the
 *             strength of the brew was measured (TDS), also the extraction and where the brew sits in the brewing
 *             control chart */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define FX_W 960
#define FX_H 192
#define FX_COUNT 1
#define FX_LINE_BYTES (240 * 3) /* one panel line = one column of the lying picture; visible pixels start at 24 */

#define FX_LOG_STEP 0.25f /* seconds between two samples of the brew's log */
#define FX_LOG_MAX 720    /* samples: three minutes */

typedef enum { FX_IDLE, FX_BREW, FX_DONE } fx_mode_t;

typedef struct {
    float t;        /* seconds since the effect was switched on */
    float dt;       /* seconds since the previous picture */
    fx_mode_t mode;
    float mode_t;   /* seconds since the scale went into this mode */
    /* FX_IDLE: a plain scale with a stopwatch */
    float weight;   /* on the scale since the tare, grams (can be negative) */
    float timer;    /* stopwatch, seconds */
    bool timer_run; /* it is running */
    int dose_feedback; /* +1 saved to NVS, -1 failed, 0 no indication */
    bool tared;     /* the scale was set to zero with this picture */
    /* FX_BREW, and frozen in FX_DONE (0 in FX_IDLE) */
    float brew_t;   /* brew clock, seconds */
    float dose;     /* ground coffee in the dripper, grams */
    float water;    /* poured so far, grams */
    float out;      /* arrived in the server so far, grams */
    float flow;     /* pouring now, grams per second (0 in FX_DONE) */
    float out_flow; /* leaving the dripper now, grams per second (0 in FX_DONE) */
    /* the brew so far, one sample every FX_LOG_STEP seconds of the brew clock, in 0.1 g */
    const uint16_t *log_water, *log_out;
    int log_n;
    /* FX_DONE */
    float tds;   /* strength of the brew in percent; 0 = not measured (yet, or never) */
    float tds_t; /* seconds since the measurement came */
    /* a finger on one of the two buttons: the left half of the panel (stopwatch) or the right half (scale) */
    int press;     /* 0 = none, 1 = left, 2 = right */
    float press_t; /* seconds it has been down */
} fx_input_t;

/* The brewing control chart ("golden cup"): extraction to the right, strength upwards, the ideal field inside. */
#define FX_CUP_EY0 14.0f
#define FX_CUP_EY1 26.0f
#define FX_CUP_TDS0 0.8f
#define FX_CUP_TDS1 1.8f
#define FX_CUP_IDEAL_EY0 18.0f
#define FX_CUP_IDEAL_EY1 22.0f
#define FX_CUP_IDEAL_TDS0 1.15f
#define FX_CUP_IDEAL_TDS1 1.35f
/** Extraction in percent: how much of the ground coffee is in the server (0 without a measurement). */
static inline float fx_extraction(const fx_input_t *in)
{
    return in->dose > 0 ? in->tds * in->out / in->dose : 0;
}
/** Grams of water that stayed in a gram of ground coffee. */
static inline float fx_retention(const fx_input_t *in)
{
    return in->dose > 0 ? (in->water - in->out) / in->dose : 0;
}

/* `fast`: memory that is quick to reach in any order (internal RAM on the P4); `big`: may be PSRAM. */
typedef struct {
    void *(*fast)(size_t bytes);
    void *(*big)(size_t bytes);
} fx_alloc_t;

bool fx_init(const fx_alloc_t *alloc);

/* One block of quick (internal) memory that all effects share: only the effect on the screen uses it, and it has
 * to fill it anew when it comes back (`enter` of its update). The P4 has too little internal memory for every
 * effect to keep its own, and what lies in PSRAM is several times slower to work in. */
#define FX_SHARED_BYTES 172016u
uint8_t *fx_shared(void);
const char *fx_name(int fx);
#ifndef ESP_PLATFORM
/* Something to show without load cells (all made up): 15 g of ground coffee lie on the scale; some seconds after
 * the tare, or after 15 s without a press, somebody pours 255 g in three pours, the dripper draining through the
 * bed, and lifts the dripper after 70 s; 8 s later the strength of the brew comes in (1.30 %, every other brew).
 * The scale itself is the real thing (flow.h) and takes the two buttons from the caller. */
void fx_demo_start(void);
/** Advance by `dt` seconds with this button held (0 = none, 1 = left, 2 = right) and fill in what the picture
 *  shows. False while the scale is switched off: then nothing is to be drawn but black (fx_black). */
bool fx_demo_step(float dt, int press, fx_input_t *in);
/** A made-up hand for fx_demo_step, `seconds` after fx_demo_start(): it starts, pauses and resets the stopwatch,
 *  tares, lets the brew pass, goes back to the idle state from the result and switches off. */
#define FX_TOUR_SECONDS 105.0f
int fx_demo_hand(float seconds);
#endif
/** Make all of `fb` black (the scale is switched off). */
void fx_black(uint8_t *fb);
/** Once per picture, on one core: the frame buffer the picture goes into (two take turns), then the step. */
void fx_target(uint8_t *fb);
void fx_update(int fx, const fx_input_t *in);
/** Then for pass = 0 ... fx_passes(fx) - 1: every part of a pass may run on another core at the same time; all
 *  parts of a pass have to be done before the next pass starts. The last pass fills the frame buffer `fb`. */
int fx_passes(int fx);
void fx_work(int fx, int pass, int part, int parts, uint8_t *fb);

/* ---- shared by the effects (fx_common.c) ---- */

/* The 192 visible pixels of column x; the pixel at height y (0 = top) is at + (FX_H - 1 - y) * 3, bytes B, G, R. */
static inline uint8_t *fx_column(uint8_t *fb, int x)
{
    return fb + (size_t)x * FX_LINE_BYTES + 24 * 3;
}
/** 0 or 1: which of the two frame buffers fx_target() was called with. */
int fx_target_index(void);
/** Make column x of `fb` black; nothing is written when it is black already. */
bool fx_column_black(uint8_t *fb, int x);
/** Tell that column x of `fb` now holds something else than black. */
void fx_column_used(uint8_t *fb, int x);

/* Figures made of strokes (centre lines); the same strokes give glowing tubes, particle clouds and thin print. */
#define FX_GLYPHS 25 /* 0123456789.:gs/%-TDSEY and w = drop of water, c = server, b = coffee bean */
int fx_glyph(char c);        /* -1: blank */
float fx_advance(int glyph); /* in units of the figure height */
typedef struct {
    int w, h;   /* size in pixels */
    int ox, oy; /* where the figure's left end of the base line sits inside */
    uint8_t *d; /* [x * h + y]: distance to the nearest stroke in 1/8 pixel, 255 = 32 pixels or more */
} fx_sprite_t;
bool fx_sprite(int glyph, float height_px, int margin_px, fx_sprite_t *out, void *(*alloc)(size_t));
/** n points spread evenly along the strokes: xy[2 * i] to the right, xy[2 * i + 1] upwards, figure height = 1. */
void fx_stroke_points(int glyph, int n, float *xy);

extern int8_t fx_sin8[256]; /* 127 * sin(2 pi i / 256) */
uint32_t fx_rand(void);
