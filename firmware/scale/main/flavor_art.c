// SPDX-License-Identifier: Apache-2.0
#include "flavor_art.h"
#include "flavor_font.h"
#include "flavor_index.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Scene arena: ~1.8 MiB fits mist (780*192*4=600KB) + 4 subjects (~4*260*192*4=800KB) + coverage masks */
#define FL_ARENA_BYTES (2048u * 1024u)
/* Scratch field for anti-speckle filter: 480 * 270 * 4 floats = 2,073,600 bytes */
#define FL_FLT_FLOATS (480u * 270u * 4u)

static inline float fl_clamp(float x, float lo, float hi)
{
    return x < lo ? lo : (x > hi ? hi : x);
}

static inline float fl_smooth(float a, float b, float x)
{
    if (x <= a) return 0.0f;
    if (x >= b) return 1.0f;
    float u = (x - a) / (b - a);
    return u * u * (3.0f - 2.0f * u);
}

static inline int fl_ease256(int t, int dur)
{
    if (t <= 0) return 0;
    if (t >= dur) return 256;
    int q = (t * 256) / dur;
    return (q * q * (768 - 2 * q) + 32768) >> 16;
}

/* Smooth ease-out with subtle tactile spring overshoot (peaks ~1.06 around u=0.72, settles cleanly to 1.0) */
static inline float fl_ease_pop(float u)
{
    if (u <= 0.0f) return 0.0f;
    if (u >= 1.0f) return 1.0f;
    float inv = 1.0f - u;
    return 1.0f - inv * inv * inv * cosf(u * 2.15f);
}

static inline uint8_t fl_u8(float v)
{
    return v < 0.5f ? 0u : (v > 254.5f ? 255u : (uint8_t)(v + 0.5f));
}

static inline uint32_t fl_pack_bgra(const float p[4], float gain)
{
    uint32_t a = fl_u8(p[3] * gain);
    if (!a) return 0u;
    uint32_t b = fl_u8(p[0] * gain);
    uint32_t g = fl_u8(p[1] * gain);
    uint32_t r = fl_u8(p[2] * gain);
    if (b > a) b = a;
    if (g > a) g = a;
    if (r > a) r = a;
    return b | (g << 8) | (r << 16) | (a << 24);
}

static inline uint32_t fl_dim(uint32_t p, unsigned gain)
{
    const uint32_t mask = 0x00ff00ffu;
    uint32_t a = (((p & mask) * gain + 0x00800080u) >> 8) & mask;
    uint32_t b = ((((p >> 8) & mask) * gain + 0x00800080u) & 0xff00ff00u);
    return a | b;
}

static inline uint32_t fl_lerp(uint32_t a, uint32_t b, unsigned w)
{
    const uint32_t mask = 0x00ff00ffu;
    uint32_t lo = (a & mask) * (256u - w) + (b & mask) * w + 0x00800080u;
    uint32_t hi = ((a >> 8) & mask) * (256u - w) + ((b >> 8) & mask) * w + 0x00800080u;
    return ((lo >> 8) & mask) | (hi & 0xff00ff00u);
}

static inline void fl_store24(uint8_t *d, const uint32_t *c)
{
    for (int j = 0; j < FL_H; j += 4, d += 12, c += 4) {
        uint32_t w[3] = {
            (c[0] & 0xffffffu) | (c[1] << 24),
            ((c[1] >> 8) & 0xffffu) | (c[2] << 16),
            ((c[2] >> 16) & 0xffu) | (c[3] << 8),
        };
        memcpy(d, w, 12);
    }
}

bool flavor_scene_init(fl_scene_t *sc, void *(*alloc_big)(size_t))
{
    memset(sc, 0, sizeof(*sc));
    sc->arena = (uint8_t *)alloc_big(FL_ARENA_BYTES);
    if (!sc->arena) return false;
    sc->arena_cap = FL_ARENA_BYTES;
    return true;
}

void flavor_scene_free(fl_scene_t *sc, void (*free_fn)(void *))
{
    if (sc->arena && free_fn) free_fn(sc->arena);
    memset(sc, 0, sizeof(*sc));
}

static void *arena_alloc(fl_scene_t *sc, size_t bytes)
{
    bytes = (bytes + 15u) & ~15u;
    if (sc->arena_used + bytes > sc->arena_cap) return NULL;
    void *p = sc->arena + sc->arena_used;
    sc->arena_used += bytes;
    return p;
}

/* Coverage-weighted anti-speckle filter ported from demos/flavor/host/prepare.c:
 * eliminates isolated 1..4 px noise specks on obsidian AMOLED while preserving solid botanical detail. */
static void filter_p4fa(const uint8_t *raw, int sw, int sh, bool is_mist, float *field)
{
    static const int wt[7] = {1, 6, 15, 20, 15, 6, 1};
    const uint8_t *pix0 = raw + 16;
    for (int y = 0; y < sh; y++) {
        for (int x = 0; x < sw; x++) {
            float *o = field + ((size_t)y * (size_t)sw + (size_t)x) * 4u;
            o[0] = o[1] = o[2] = o[3] = 0.0f;
            const uint8_t *c = pix0 + ((size_t)y * (size_t)sw + (size_t)x) * 4u;
            float local = 0.0f;
            int r = is_mist ? 3 : 2;
            for (int j = -r; j <= r; j++) {
                int yy = y + j;
                if ((unsigned)yy >= (unsigned)sh) continue;
                for (int i = -r; i <= r; i++) {
                    int xx = x + i;
                    if ((unsigned)xx >= (unsigned)sw) continue;
                    const uint8_t *p = pix0 + ((size_t)yy * (size_t)sw + (size_t)xx) * 4u;
                    float a = p[3] * (1.0f / 255.0f);
                    if (is_mist) {
                        float k = a * (float)(wt[j + 3] * wt[i + 3]) * (1.0f / 4096.0f);
                        o[0] += p[0] * k;
                        o[1] += p[1] * k;
                        o[2] += p[2] * k;
                        o[3] += 255.0f * k;
                        local += k * (0.25f * p[0] + 0.50f * p[1] + 0.25f * p[2]);
                    } else {
                        local += a * (1.0f / 25.0f);
                    }
                }
            }
            if (is_mist) {
                float t = fl_smooth(2.5f, 26.0f, local);
                float detail = 0.65f * fl_smooth(9.0f, 64.0f, local);
                float ca = c[3] * (1.0f / 255.0f);
                for (int ch = 0; ch < 4; ch++) {
                    float nat = (ch == 3) ? (float)c[3] : (float)c[ch] * ca;
                    o[ch] = (o[ch] + (nat - o[ch]) * detail) * t;
                }
            } else {
                float a = (float)c[3] * fl_smooth(0.075f, 0.34f, local) * (1.0f / 255.0f);
                o[0] = c[0] * a;
                o[1] = c[1] * a;
                o[2] = c[2] * a;
                o[3] = 255.0f * a;
            }
        }
    }
}

static void sample_field(const float *field, int sw, int sh, float x, float y, float out[4])
{
    out[0] = out[1] = out[2] = out[3] = 0.0f;
    if (x < 0.0f || y < 0.0f || x >= (float)(sw - 1) || y >= (float)(sh - 1)) return;
    int ix = (int)x, iy = (int)y;
    float fx = x - (float)ix, fy = y - (float)iy;
    const float *p00 = field + ((size_t)iy * (size_t)sw + (size_t)ix) * 4u;
    const float *p10 = p00 + 4;
    const float *p01 = p00 + (size_t)sw * 4u;
    const float *p11 = p01 + 4;
    float w00 = (1.0f - fx) * (1.0f - fy);
    float w10 = fx * (1.0f - fy);
    float w01 = (1.0f - fx) * fy;
    float w11 = fx * fy;
    for (int k = 0; k < 4; k++) {
        out[k] = p00[k] * w00 + p10[k] * w10 + p01[k] * w01 + p11[k] * w11;
    }
}

static void compute_coverage(fl_layer_t *L)
{
    for (int u = 0; u < L->w; u++) {
        const uint32_t *col = L->rgba + (size_t)u * FL_H;
        fl_cov_t bits = {0, 0};
        for (int t = 0; t < FL_H / 8; t++, col += 8) {
            uint32_t v = 0, a = ~0u;
            for (int j = 0; j < 8; j++) {
                v |= col[j];
                a &= col[j];
            }
            if (v) bits.ink |= (1u << t);
            if (a >= 0xff000000u) bits.opaque |= (1u << t);
        }
        L->cov[u] = bits;
    }
}

/* Add full-span luminous mist/aroma ribbon (x = 180..960, promo-film v3/v4 lifted brightness across entire row!) */
static bool add_mist_layer(fl_scene_t *sc, unsigned asset_id, fl_decode_fn decode, void *ctx,
                           uint8_t *raw, size_t raw_cap, float *flt)
{
    if (sc->layer_count >= FL_MAX_LAYERS) return false;
    size_t len = decode(asset_id, raw, raw_cap, ctx);
    if (len < 16 || memcmp(raw, "P4FA\1\1", 6) != 0) return false;
    int role = raw[6];
    int sw = raw[8] | (raw[9] << 8);
    int sh = raw[10] | (raw[11] << 8);
    if (sw < 4 || sw > 480 || sh < 4 || sh > 270 || len != 16u + (size_t)sw * (size_t)sh * 4u) return false;

    filter_p4fa(raw, sw, sh, true, flt);

    /* Span x = 180..960 so aroma flows across the entire row and softly kisses the right edge of the title! */
    const int x0 = 180;
    const int w = FL_W - x0;
    uint32_t *rgba = (uint32_t *)arena_alloc(sc, (size_t)w * FL_H * 4u);
    fl_cov_t *cov = (fl_cov_t *)arena_alloc(sc, (size_t)w * sizeof(fl_cov_t));
    if (!rgba || !cov) return false;

    /* Promo-film v3/v4 upgrade: brighter luminous aroma across whole span (soft rolloff prevents clipping) */
    const float base_gain = (role == 0) ? 0.96f : 1.18f;
    for (int i = 0; i < w; i++) {
        float u = ((float)i + 0.5f) / (float)w;
        float fu = fl_smooth(0.0f, 0.24f, u) * fl_smooth(0.0f, 0.12f, 1.0f - u);
        for (int y = 0; y < FL_H; y++) {
            float v = ((float)y + 0.5f) / (float)FL_H;
            float fv = fl_smooth(0.0f, 0.13f, v) * fl_smooth(0.0f, 0.13f, 1.0f - v);
            float pix[4];
            sample_field(flt, sw, sh, u * (float)(sw - 1), (0.06f + 0.88f * v) * (float)(sh - 1), pix);
            /* Warm luminous lift on RGB while preserving obsidian black floor */
            float gain = base_gain * fu * fv;
            float lifted[4] = {
                pix[0] * 1.12f,
                pix[1] * 1.18f,
                pix[2] * 1.24f,
                pix[3] * 1.08f,
            };
            rgba[(size_t)i * FL_H + (FL_H - 1 - y)] = fl_pack_bgra(lifted, gain);
        }
    }

    fl_layer_t *L = &sc->layers[sc->layer_count++];
    *L = (fl_layer_t){
        .x0 = x0, .w = w, .kind = FL_KIND_MIST, .cue_ms = 60,
        .bob_amp = 1.6f, .bob_period = 5.8f, .bob_phase = 0.0f, .sway_amp = 3.5f,
        .rgba = rgba, .cov = cov,
    };
    compute_coverage(L);
    return true;
}

static bool add_body_layer(fl_scene_t *sc, unsigned asset_id, int cx, int cy, int height, int angle,
                           int cue_ms, int slot_idx, fl_decode_fn decode, void *ctx,
                           uint8_t *raw, size_t raw_cap, float *flt)
{
    if (sc->layer_count >= FL_MAX_LAYERS) return false;
    size_t len = decode(asset_id, raw, raw_cap, ctx);
    if (len < 16 || memcmp(raw, "P4FA\1\1", 6) != 0) return false;
    int role = raw[6];
    int sw = raw[8] | (raw[9] << 8);
    int sh = raw[10] | (raw[11] << 8);
    if (sw < 4 || sw > 480 || sh < 4 || sh > 270 || len != 16u + (size_t)sw * (size_t)sh * 4u) return false;

    filter_p4fa(raw, sw, sh, false, flt);

    /* Slight headroom margin so ±5 px vertical floating never clips top/bottom subjects */
    float sc_f = (float)sh / (float)height;
    float rad = (float)angle * 0.0174532925f;
    float co = cosf(rad), si = sinf(rad);
    int half = (int)ceilf(0.5f * ((float)sw * fabsf(co) + (float)sh * fabsf(si)) / sc_f) + 2;
    int left = cx - half < 216 ? 216 : cx - half;
    int right = cx + half > FL_W ? FL_W : cx + half;
    if (right <= left) return false;
    int w = right - left;

    uint32_t *rgba = (uint32_t *)arena_alloc(sc, (size_t)w * FL_H * 4u);
    fl_cov_t *cov = (fl_cov_t *)arena_alloc(sc, (size_t)w * sizeof(fl_cov_t));
    if (!rgba || !cov) return false;

    for (int x = left; x < right; x++) {
        float fx_edge = fl_smooth(216.0f, 256.0f, (float)x) * fl_smooth(0.0f, 26.0f, (float)(FL_W - x));
        for (int y = 0; y < FL_H; y++) {
            float dx = (float)x + 0.5f - (float)cx;
            float dy = (float)y + 0.5f - (float)cy;
            float sx = (dx * co - dy * si) * sc_f + (float)(sw - 1) * 0.5f;
            float sy = (dx * si + dy * co) * sc_f + (float)(sh - 1) * 0.5f;
            float pix[4];
            sample_field(flt, sw, sh, sx, sy, pix);
            rgba[(size_t)(x - left) * FL_H + (FL_H - 1 - y)] = fl_pack_bgra(pix, fx_edge);
        }
    }

    /* Incommensurate per-subject floating rhythms so fruits & flowers breathe organically */
    static const float amps[4]    = {4.6f, 3.8f, 5.0f, 4.1f};
    static const float periods[4] = {3.1f, 3.8f, 4.4f, 2.9f};
    static const float phases[4]  = {0.0f, 1.85f, 3.45f, 4.95f};
    static const float sways[4]   = {1.8f, -1.5f, 2.0f, -1.6f};
    int s = slot_idx & 3;

    fl_layer_t *L = &sc->layers[sc->layer_count++];
    *L = (fl_layer_t){
        .x0 = left, .w = w,
        .kind = (role == 3) ? FL_KIND_FLOWER : FL_KIND_FRUIT,
        .cue_ms = cue_ms,
        .bob_amp = amps[s], .bob_period = periods[s], .bob_phase = phases[s], .sway_amp = sways[s],
        .rgba = rgba, .cov = cov,
    };
    compute_coverage(L);
    return true;
}

static void reset_scene(fl_scene_t *sc, const char *origin, const char *title, const char *notes)
{
    sc->layer_count = 0;
    sc->arena_used = 0;
    sc->valid = false;
    snprintf(sc->origin, sizeof(sc->origin), "%s", origin ? origin : "");
    snprintf(sc->title, sizeof(sc->title), "%s", title ? title : "");
    snprintf(sc->notes, sizeof(sc->notes), "%s", notes ? notes : "");
}

bool flavor_scene_build_recipe(fl_scene_t *sc, unsigned recipe_idx,
                               fl_decode_fn decode, void *ctx,
                               uint8_t *raw_scratch, size_t raw_cap,
                               float *flt_scratch)
{
    if (!sc || !sc->arena || recipe_idx >= FL_RECIPE_COUNT) return false;
    const fl_recipe_t *r = &fl_recipes[recipe_idx];
    reset_scene(sc, r->origin, r->title, r->notes);
    if (!add_mist_layer(sc, r->mist_id, decode, ctx, raw_scratch, raw_cap, flt_scratch)) return false;
    for (unsigned i = 0; i < r->body_count; i++) {
        const fl_body_spec_t *b = &r->bodies[i];
        if (!add_body_layer(sc, b->id, b->cx, b->cy, b->h, b->angle, b->cue_ms, (int)i,
                            decode, ctx, raw_scratch, raw_cap, flt_scratch)) {
            return false;
        }
    }
    sc->valid = true;
    return true;
}

bool flavor_scene_build_single(fl_scene_t *sc, unsigned asset_id,
                               fl_decode_fn decode, void *ctx,
                               uint8_t *raw_scratch, size_t raw_cap,
                               float *flt_scratch)
{
    if (!sc || !sc->arena || asset_id < 1 || asset_id > ART_COUNT) return false;
    const fl_asset_meta_t *m = &art_meta[asset_id - 1];
    char notes[72];
    snprintf(notes, sizeof(notes), "SCA Note #%02u\n%s", asset_id, m->cat);
    reset_scene(sc, m->cat, m->name, notes);

    if (m->role <= 1) {
        /* Bed or Flow asset: display as luminous full-span aroma ribbon! */
        if (!add_mist_layer(sc, asset_id, decode, ctx, raw_scratch, raw_cap, flt_scratch)) return false;
    } else {
        /* Hero or Accent asset: pair automatically with luminous coffee_aroma bed (#1) + centered float! */
        if (!add_mist_layer(sc, 1, decode, ctx, raw_scratch, raw_cap, flt_scratch)) return false;
        int bh = (m->role == 3) ? 204 : 226;
        if (!add_body_layer(sc, asset_id, 608, 96, bh, -3, 340, 0,
                            decode, ctx, raw_scratch, raw_cap, flt_scratch)) return false;
    }
    sc->valid = true;
    return true;
}

bool flavor_scene_build_custom(fl_scene_t *sc, const fl_custom_spec_t *spec,
                               fl_decode_fn decode, void *ctx,
                               uint8_t *raw_scratch, size_t raw_cap,
                               float *flt_scratch)
{
    if (!sc || !sc->arena || !spec) return false;
    reset_scene(sc, spec->origin, spec->title, spec->notes);
    unsigned mist = (spec->mist_id >= 1 && spec->mist_id <= ART_COUNT) ? spec->mist_id : 1u;
    if (!add_mist_layer(sc, mist, decode, ctx, raw_scratch, raw_cap, flt_scratch)) return false;

    /* Auto-arrange 1..4 subjects right-to-left with pleasing botanical cadence */
    static const int16_t cx_tbl[4][4] = {
        {608, 0, 0, 0},
        {708, 514, 0, 0},
        {762, 614, 464, 0},
        {804, 670, 538, 418},
    };
    static const int8_t ang_tbl[4] = {6, -4, 4, -6};
    static const uint16_t cue_tbl[4] = {300, 540, 760, 960};

    unsigned n = spec->body_count > 4 ? 4 : spec->body_count;
    for (unsigned i = 0; i < n; i++) {
        unsigned aid = spec->body_ids[i];
        if (aid < 1 || aid > ART_COUNT) continue;
        int role = art_meta[aid - 1].role;
        int bh = (role == 3) ? 204 : (n >= 4 ? 222 : 230);
        int cy = (role == 3) ? 93 : 99;
        if (!add_body_layer(sc, aid, cx_tbl[n - 1][i], cy, bh, ang_tbl[i], cue_tbl[i], (int)i,
                            decode, ctx, raw_scratch, raw_cap, flt_scratch)) {
            return false;
        }
    }
    sc->valid = true;
    return true;
}

/* ---- 3-Tier Editorial Title Overlay (Inter 14px Origin + DejaVuSerif 31px Title + Inter 18px Notes) ---- */
static void draw_tier_column(int x, uint32_t *col, const fl_font_t *font, const char *text,
                             int x_start, int y_top, int tracking, uint8_t cr, uint8_t cg, uint8_t cb,
                             unsigned alpha256, int y_shift)
{
    if (!alpha256 || !text || !*text) return;
    int cx = x_start;
    int base_y = y_top + font->ascent + y_shift;
    for (const char *p = text; *p; p++) {
        unsigned char ch = (unsigned char)*p;
        if (ch == '\n') {
            cx = x_start;
            base_y += font->line_h;
            continue;
        }
        if (ch < 32 || ch > 126) ch = ' ';
        const fl_glyph_t *g = &font->glyphs[ch - 32];
        int gx0 = cx + g->bx;
        int gx1 = gx0 + g->w;
        if (x >= gx0 && x < gx1 && g->w > 0 && g->h > 0) {
            int lx = x - gx0;
            int gy0 = base_y - g->by;
            const uint8_t *a4 = font->alpha4 + g->off;
            for (int ly = 0; ly < g->h; ly++) {
                int py = gy0 + ly;
                if ((unsigned)py >= FL_H) continue;
                int idx = ly * g->w + lx;
                uint8_t nib = (idx & 1) ? (a4[idx >> 1] & 0x0fu) : (a4[idx >> 1] >> 4);
                if (!nib) continue;
                unsigned a = (nib * 17u * alpha256 + 128u) >> 8;
                if (!a) continue;
                unsigned b_v = (cb * a + 127u) / 255u;
                unsigned g_v = (cg * a + 127u) / 255u;
                unsigned r_v = (cr * a + 127u) / 255u;
                uint32_t s = b_v | (g_v << 8) | (r_v << 16) | (a << 24);
                int dst_j = FL_H - 1 - py;
                uint32_t d = col[dst_j];
                if (!d || a == 255u) {
                    col[dst_j] = s;
                } else {
                    col[dst_j] = s + fl_dim(d, 256u - a - (a >> 7));
                }
            }
        }
        cx += g->adv + tracking;
    }
}

/* Composite one source layer column with optional horizontal subpixel lerp and vertical floating offset `dy` */
static inline void composite_col_shifted(uint32_t *dst, const uint32_t *src, int from, int to,
                                         unsigned gain, unsigned frac, int dy, bool base)
{
    for (int j = from; j < to; j++) {
        int dj = j - dy; /* column array is bottom-up: dy > 0 moves downward -> smaller index */
        if ((unsigned)dj >= FL_H) continue;
        uint32_t s = src[j];
        if (frac) s = fl_lerp(s, src[FL_H + j], frac);
        if (gain < 256u) s = fl_dim(s, gain);
        unsigned a = s >> 24;
        if (!a) continue;
        if (base || a == 255u || !dst[dj]) {
            dst[dj] = s;
        } else {
            dst[dj] = s + fl_dim(dst[dj], 256u - a - (a >> 7));
        }
    }
}

typedef struct {
    const fl_layer_t *L;
    int shift_x;    /* integer x offset */
    int frac_x;     /* 0..255 subpixel lerp */
    int dy;         /* vertical floating/pop offset in px (+down, -up) */
    int elapsed_ms; /* ms elapsed in enter/exit curve */
    unsigned breath_gain; /* 240..272 -> scaled safely */
} fl_pose_t;

void flavor_render_strip(const fl_scene_t *sc, fl_phase_t phase, int phase_ms, int total_ms,
                         uint8_t *fb, int part, int parts)
{
    if (!sc || !sc->valid) return;

    /* Compute effective reveal timeline `tick` (0..FL_ENTER_MS) and global dismiss fade */
    int tick = FL_ENTER_MS;
    unsigned global_gain = 256u;
    int dismiss_dx = 0;
    if (phase == FL_PHASE_ENTER) {
        tick = phase_ms < 0 ? 0 : (phase_ms > FL_ENTER_MS ? FL_ENTER_MS : phase_ms);
    } else if (phase == FL_PHASE_EXIT) {
        int m = phase_ms < 0 ? 0 : (phase_ms > FL_EXIT_MS ? FL_EXIT_MS : phase_ms);
        tick = FL_ENTER_MS - (FL_ENTER_MS * m) / FL_EXIT_MS;
    } else if (phase == FL_PHASE_DISMISS) {
        int m = phase_ms < 0 ? 0 : (phase_ms > FL_DISMISS_MS ? FL_DISMISS_MS : phase_ms);
        int e = fl_ease256(m, FL_DISMISS_MS);
        global_gain = (unsigned)(256 - e);
        dismiss_dx = (e * 72) >> 8; /* glides left smoothly as dosing tray lands */
    }

    float t_sec = (float)total_ms * 0.001f;

    fl_pose_t poses[FL_MAX_LAYERS];
    int np = 0;
    for (int i = 0; i < sc->layer_count; i++) {
        const fl_layer_t *L = &sc->layers[i];
        int elapsed = tick - L->cue_ms;
        if (elapsed <= 0) continue;

        bool is_mist = (L->kind == FL_KIND_MIST);
        int dur = is_mist ? 1280 : 660;
        float u = fl_clamp((float)elapsed / (float)dur, 0.0f, 1.0f);

        /* Entrance glide + spring overshoot pop-in */
        float fx_shift = 0.0f;
        float fy_shift = 0.0f;
        if (is_mist) {
            float e = fl_smooth(0.0f, 1.0f, u);
            fx_shift = (1.0f - e) * 28.0f + L->sway_amp * sinf(t_sec * 1.05f);
            fy_shift = L->bob_amp * sinf(t_sec * 1.15f);
        } else {
            float pop = fl_ease_pop(u);
            float travel_x = (L->kind == FL_KIND_FLOWER) ? -14.0f : -10.0f;
            /* Independent living sinusoidal vertical bobbing ("Float" signature motion!) */
            float float_blend = fl_smooth(0.35f, 1.0f, u);
            float bob = L->bob_amp * sinf((6.2831853f * t_sec / L->bob_period) + L->bob_phase);
            float sway = L->sway_amp * cosf((6.2831853f * t_sec / (L->bob_period * 1.37f)) + L->bob_phase);
            fx_shift = (1.0f - pop) * travel_x + float_blend * sway;
            fy_shift = (1.0f - pop) * 15.0f + float_blend * bob;
        }
        fx_shift += (float)dismiss_dx;

        int fixed_x = (int)floorf(fx_shift * 256.0f);
        unsigned bg = 256u;
        if (is_mist) {
            /* Gentle breathing shimmer on full-span aroma mist (0.93..1.00 normalized) */
            float shimmer = 0.94f + 0.06f * (0.5f + 0.5f * sinf(t_sec * 1.6f));
            bg = (unsigned)(shimmer * 256.0f + 0.5f);
        }

        poses[np++] = (fl_pose_t){
            .L = L,
            .shift_x = fixed_x >> 8,
            .frac_x = fixed_x & 255,
            .dy = (int)lroundf(fy_shift),
            .elapsed_ms = elapsed,
            .breath_gain = bg,
        };
    }

    /* 3-tier editorial title staggered entrance (matches film/cards.py timing & +10px glide!) */
    unsigned tier_a[3];
    int tier_dy[3];
    static const int tier_cue[3] = {100, 260, 420};
    for (int k = 0; k < 3; k++) {
        int e = fl_ease256(tick - tier_cue[k], 520);
        tier_a[k] = (unsigned)((e * (int)global_gain + 128) >> 8);
        tier_dy[k] = ((256 - e) * 10 + 128) >> 8;
    }

    uint32_t col[FL_H];
    for (int row = part * 16; row < FL_W; row += parts * 16) {
        int end = row + 16;
        if (end > FL_W) end = FL_W;
        for (int x = row; x < end; x++) {
            uint8_t *d = fx_column(fb, x);
            memset(col, 0, sizeof(col));
            bool any = false;

            /* 1. Composite multi-layer botanical painting (x >= 180) */
            for (int i = 0; i < np; i++) {
                const fl_pose_t *P = &poses[i];
                const fl_layer_t *L = P->L;
                int u = x - L->x0 + P->shift_x;
                if ((unsigned)u >= (unsigned)L->w || (P->frac_x && u == L->w - 1)) continue;

                unsigned gain = (L->kind == FL_KIND_MIST)
                    ? (unsigned)fl_ease256(P->elapsed_ms - (u * 560) / L->w, 600)
                    : (unsigned)fl_ease256(P->elapsed_ms - (u * 140) / L->w, 460);
                gain = (gain * P->breath_gain + 128u) >> 8;
                gain = (gain * global_gain + 128u) >> 8;
                if (!gain) continue;

                uint32_t mask = L->cov[u].ink;
                if (P->frac_x) mask |= L->cov[u + 1].ink;
                if (!mask) continue;

                const uint32_t *src = L->rgba + (size_t)u * FL_H;
                while (mask) {
                    int k = __builtin_ctz(mask);
                    int n = k + __builtin_ctz(~(mask >> k));
                    uint32_t span = mask & ((1u << n) - 1u);
                    mask ^= span;
                    composite_col_shifted(col, src, k * 8, n * 8, gain, (unsigned)P->frac_x, P->dy, !any);
                }
                any = true;
            }

            /* 2. Soft obsidian feather vignette behind left title margin (x = 0..248) */
            if (x < FL_TITLE_W && any) {
                unsigned keep = (x < 196) ? 34u : (unsigned)(34 + ((x - 196) * 222) / (FL_TITLE_W - 196));
                for (int j = 0; j < FL_H; j++) {
                    if (col[j]) col[j] = fl_dim(col[j], keep);
                }
            }

            /* 3. Render 3-tier editorial title typography on left (x = 0..244) */
            int tx = x + (dismiss_dx >> 1);
            if (tx >= 12 && tx < FL_TITLE_W - 2) {
                /* Tier 0: Tracked warm gold origin (#DAAA63) */
                draw_tier_column(tx, col, &fl_font_origin, sc->origin, 17, 11, 3,
                                 218, 170, 99, tier_a[0], tier_dy[0]);
                /* Tier 1: Warm ivory editorial serif title (#F5F0E7) */
                draw_tier_column(tx, col, &fl_font_title, sc->title, 17, 36, 0,
                                 245, 240, 231, tier_a[1], tier_dy[1]);
                /* Tier 2: Warm stone tasting notes (#CDC8BB) */
                draw_tier_column(tx, col, &fl_font_notes, sc->notes, 17, 130, 0,
                                 205, 200, 187, tier_a[2], tier_dy[2]);
                any = true;
            }

            if (!any) {
                memset(d, 0, FL_H * 3);
            } else {
                fl_store24(d, col);
            }
        }
    }
}
