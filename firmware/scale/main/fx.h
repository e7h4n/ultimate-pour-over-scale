/* SPDX-License-Identifier: Apache-2.0
 * The real-time look of a coffee scale on its 192 x 960 AMOLED, drawn for the panel lying on its long side (960
 * wide, 192 high; panel column 191 is the top). Pure drawing code.
 * A wave simulation bends the reflection of the neon figures (fx_neon.c).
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
#define FX_PASSES 3 /* wave step, composition, reflection */
#define FX_LINE_BYTES (240 * 3) /* one panel line = one column of the lying picture; visible pixels start at 24 */

#define FX_LOG_STEP_US 250000
#define FX_LOG_STEP (FX_LOG_STEP_US / 1000000.f) /* seconds between two samples of the brew's log */
#define FX_LOG_MAX 720    /* samples: three minutes */

typedef enum { FX_IDLE, FX_BREW, FX_DONE } fx_mode_t;

typedef struct {
    float t;        /* seconds since the effect was switched on */
    float dt;       /* seconds since the previous picture */
    fx_mode_t mode;
    float mode_t;   /* seconds since the scale went into this mode */
    /* FX_IDLE: a plain scale with a stopwatch */
    bool missing; /* no verified bridge pair */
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
    /* v3 pour-over & C5.3 telemetry cues (0 = inactive) */
    float lift_hold_frac; /* 0..1 remaining fraction of 6 s dripper swirl-hold buffer */
    uint8_t evt_type;     /* 1=SWIRL, 2=STIR, 3=VALVE, 4=TOP_DOSE, 5=HOT_RESUME */
    float evt_age;        /* seconds since the latest event */
    uint8_t chg_state;    /* 0=battery, 1=charging, 2=full */
    uint8_t batt_soc;     /* 0=unknown, 1..100 percent */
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

/* The wave grids and reflection buffer live in internal RAM. */
#define FX_SHARED_BYTES 172016u

/** Make all of `fb` black (the scale is switched off). */
void fx_black(uint8_t *fb);
/** Once per picture, on one core: the frame buffer the picture goes into (two take turns), then the step. */
void fx_target(uint8_t *fb);
void fx_update(const fx_input_t *in);
/** Then for pass = 0 ... FX_PASSES - 1: every part of a pass may run on another core at the same time; all
 *  parts of a pass have to be done before the next pass starts. The last pass fills the frame buffer `fb`. */
void fx_work(int pass, int part, int parts, uint8_t *fb);

/* ---- frame buffers and glyphs (fx_common.c) ---- */

/* The 192 visible pixels of column x; the pixel at height y (0 = top) is at + (FX_H - 1 - y) * 3, bytes B, G, R. */
static inline uint8_t *fx_column(uint8_t *fb, int x)
{
    return fb + (size_t)x * FX_LINE_BYTES + 24 * 3;
}
/** 0 or 1: which of the two frame buffers fx_target() was called with. */
int fx_target_index(void);

/* Stroke geometry shared by the neon figures and small print. */
#define FX_GLYPHS 25 /* 0123456789.:gs/%-TDSEY and w = drop of water, c = server, b = coffee bean */
int fx_glyph(char c);        /* -1: blank */
float fx_advance(int glyph); /* in units of the figure height */
typedef struct {
    int w, h;   /* size in pixels */
    int ox, oy; /* where the figure's left end of the base line sits inside */
    uint8_t *d; /* [x * h + y]: distance to the nearest stroke in 1/8 pixel, 255 = 32 pixels or more */
} fx_sprite_t;
bool fx_sprite(int glyph, float height_px, int margin_px, fx_sprite_t *out, void *(*alloc)(size_t));

extern int8_t fx_sin8[256]; /* 127 * sin(2 pi i / 256) */
uint32_t fx_rand(void);
void fx_reader_dirty(void);
/* Toggle subtle neutral bloom around crisp white digits (false = sharp Celadon A-mode default). */
void fx_set_bloom(bool bloom);
