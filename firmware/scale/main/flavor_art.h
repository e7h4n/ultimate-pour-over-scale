// SPDX-License-Identifier: Apache-2.0
// Multi-layer floating botanical oil-painting flavor engine for Float 35 (960 x 192 AMOLED).
// Implements launch-film visual requirements:
//   - Coverage-weighted anti-speckle filtering on raw P4FA BGRA8888 assets
//   - Luminous full-span aroma/mist ribbon (x = 180..960) entering first with gentle shimmer
//   - Right-to-left staggered pop-in with spring overshoot + independent sine vertical bobbing
//   - 3-tier staggered upward-glide editorial title typography (Inter + DejaVuSerif)
//   - Reverse-order graceful exit and rapid 280 ms right-tap dismiss
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "fx.h"

#define FL_W FX_W
#define FL_H FX_H
#define FL_TITLE_W 248
#define FL_MAX_LAYERS 6
#define FL_ENTER_MS 1750
#define FL_EXIT_MS 1140
#define FL_DISMISS_MS 280
#define FL_HOLD_MS 6200

typedef enum {
    FL_KIND_MIST = 0,
    FL_KIND_FRUIT = 1,
    FL_KIND_FLOWER = 2,
} fl_kind_t;

typedef enum {
    FL_PHASE_ENTER = 0,
    FL_PHASE_HOLD = 1,
    FL_PHASE_EXIT = 2,
    FL_PHASE_DISMISS = 3,
} fl_phase_t;

typedef struct {
    uint32_t ink;
    uint32_t opaque;
} fl_cov_t;

typedef struct {
    int32_t x0, w;
    fl_kind_t kind;
    int32_t cue_ms;
    float bob_amp;      /* vertical sine floating amplitude in px (3.5..5.2) */
    float bob_period;   /* seconds (incommensurate per layer) */
    float bob_phase;    /* radians */
    float sway_amp;     /* gentle horizontal drift px */
    uint32_t *rgba;     /* premultiplied BGRA8888, column-major: col u at u * FL_H + row_from_bottom */
    fl_cov_t *cov;      /* w entries of 8-row coverage bitmasks */
} fl_layer_t;

typedef struct {
    char origin[40];
    char title[48];
    char notes[72];
    int layer_count;
    fl_layer_t layers[FL_MAX_LAYERS];
    /* Backing arena (allocated via big/PSRAM allocator) */
    uint8_t *arena;
    size_t arena_cap;
    size_t arena_used;
    bool valid;
} fl_scene_t;

/* Callback to decode a P4FA BGRA8888 asset (1..73) into caller-provided `dst` (at least ART_LIMIT bytes).
 * Returns decoded byte length on success, 0 on failure. */
typedef size_t (*fl_decode_fn)(unsigned asset_id, uint8_t *dst, size_t dst_cap, void *ctx);

/* Custom multi-flavor build spec (for dynamic NFC tags or arbitrary 73-asset combos). */
typedef struct {
    const char *origin;
    const char *title;
    const char *notes;
    unsigned mist_id;         /* 0 = auto coffee_aroma (1) */
    unsigned body_count;      /* 0..4 */
    unsigned body_ids[4];     /* 1..73 */
} fl_custom_spec_t;

/* Allocate/free persistent PSRAM buffers for a reusable scene. */
bool flavor_scene_init(fl_scene_t *sc, void *(*alloc_big)(size_t));
void flavor_scene_free(fl_scene_t *sc, void (*free_fn)(void *));

/* Build one of the curated recipes (0..FL_RECIPE_COUNT-1). */
bool flavor_scene_build_recipe(fl_scene_t *sc, unsigned recipe_idx,
                               fl_decode_fn decode, void *ctx,
                               uint8_t *raw_scratch, size_t raw_cap,
                               float *flt_scratch);

/* Build a rich multi-layer scene from a single legacy tag ID (1..73). */
bool flavor_scene_build_single(fl_scene_t *sc, unsigned asset_id,
                               fl_decode_fn decode, void *ctx,
                               uint8_t *raw_scratch, size_t raw_cap,
                               float *flt_scratch);

/* Build a multi-layer scene from an arbitrary custom combination of 73-library assets. */
bool flavor_scene_build_custom(fl_scene_t *sc, const fl_custom_spec_t *spec,
                               fl_decode_fn decode, void *ctx,
                               uint8_t *raw_scratch, size_t raw_cap,
                               float *flt_scratch);

/* Render a horizontal slice (part of parts, e.g. Core 0 = 0/2, Core 1 = 1/2) into panel framebuffer `fb`.
 * `phase_ms` is milliseconds elapsed in `phase`; `total_ms` is continuous time since reveal start for smooth bobbing. */
void flavor_render_strip(const fl_scene_t *sc, fl_phase_t phase, int phase_ms, int total_ms,
                         uint8_t *fb, int part, int parts);
