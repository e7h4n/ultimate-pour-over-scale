/* SPDX-License-Identifier: Apache-2.0
 * White figures above a liquid surface, with optional neutral bloom.
 * Everything on the screen is a thing that lives on when the scale shows something else: it flies to its new place
 * instead of being replaced, on springs. What a number says is never animated: it is always the present value.
 *   FX_IDLE: stopwatch left, weight right. A tare drops the weight into the liquid and the new one comes up again;
 *            holding a button wipes its side out with an edge of light, from the middle outwards.
 *   FX_BREW: the dripper draws itself in the middle, ratio and out-flow come up out of the liquid. What drips sends
 *            rings out and throws droplets up.
 *   FX_DONE: the liquid drains away, the figures fly together into a table, the curves grow out of their corner.
 *            When the strength of the brew is known, the chart draws itself and a spark flies
 *            from the figure to its place in the chart.
 * How a picture is made (neon_update, then the passes on both cores): everything that moved marks the columns it
 * covered and covers; only those are put together again (compose), and a small copy of them is what the liquid
 * mirrors (water). */
#include "flow.h"
#include "fx.h"
#include <math.h>
#include <string.h>
#ifdef ESP_PLATFORM
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#endif

#define WATERLINE 152         /* the liquid begins here ... */
#define HZ_DRY 200.0f  /* ... and here when it has drained away */
#define WD (FX_H - WATERLINE)
#define GP 3           /* wave grid: a cell is 3 pixels wide */
#define GW (FX_W / GP)
#define GD 60          /* cells from the far edge to the near one */
#define ST (GD + 2)    /* cell (gx, gz) is at (gx + 1) * ST + gz + 1 */
#define GRID ((GW + 2) * ST)
#define BR 5
#define GAIN_IDLE 22
#define MIRROR 2.4f
#define MW (FX_W / 2)  /* the copy for the mirror: every other pixel, 5-6-5 bits */
#define MH (FX_H / 2)
#define XS 480
#define YLAND (WATERLINE + 15)
#define CONE_TOP 56
#define CONE_TIP 128
#define CONE_RIM 58
#define CONE_NECK 8

/* ---- memory and tables ---- */
static uint16_t *s_mir;
static int16_t *s_grid, *s_h[2];
static uint8_t s_damp[GW + 2], s_dampz[GD], s_gain[GW];
static int16_t s_bump[2 * BR + 1][2 * BR + 1];
static uint8_t s_zmap[WD], s_fres[WD], s_aamp[WD], s_tint[WD][3];
static int16_t s_kx[WD], s_kz[WD], s_wz[WD];
static int8_t s_soft[511], s_zs[WD];

typedef struct {
    uint8_t r, g, b;
} rgb_t;
static const rgb_t CYAN = {231,231,231}, AMBER = {235,235,235}, PINK = {187,187,187}, GREEN = {130,138,148},
                   WHITE = {217,219,222}, VIOLET = {187,187,187}, GOLD = {183,177,168}, PALE = {171,179,187},
                   COFFEE = {226,194,148}, CELADON = {158,221,210}, WARM_GOLD = {218,170,99};

static bool s_bloom;
/* how bright a tube is at a distance (index: 1/8 pixel): [0] in its own colour, [1] in white */
typedef struct {
    uint8_t c[2][256];
} lut_t;
static float s_glow[160];
enum { TUBE_THICK, TUBE_THIN, TUBE_HAIR, TUBES };
static lut_t s_tube[TUBES];

/* Figures: in every size in which some of them come to rest (then they are sharp; on their way they are scaled). */
#define SETS 5
static const struct {
    float S;
    int margin;
    const char *only; /* NULL: all figures */
} s_set[SETS] = {{96, 30, NULL}, {72, 29, NULL}, {52, 28, "g"}, {36, 26, NULL}, {24, 24, "TDSEY"}};
static fx_sprite_t s_spr[SETS][FX_GLYPHS];

/* ---- springs ---- */
typedef struct {
    float v, to, sp; /* where it is, where it wants to be, speed */
} spring_t;

static void spring(spring_t *s, float dt, float w, float z)
{
    if (s->v == s->to && s->sp == 0) {
        return;
    }
    for (float left = dt; left > 0; left -= 0.01f) {
        const float h = left < 0.01f ? left : 0.01f;
        s->sp += (w * w * (s->to - s->v) - 2 * z * w * s->sp) * h;
        s->v += s->sp * h;
    }
    const float e = fabsf(s->to) > 4 ? 0.12f : 0.004f;
    if (fabsf(s->v - s->to) < e && fabsf(s->sp) < e * 12) {
        s->v = s->to;
        s->sp = 0;
    }
}

static void at(spring_t *s, float v)
{
    s->v = s->to = v;
    s->sp = 0;
}

static float ramp(float t, float t0, float t1) /* 0 ... 1, softly */
{
    const float u = t <= t0 ? 0 : t >= t1 ? 1 : (t - t0) / (t1 - t0);
    return u * u * (3 - 2 * u);
}

/* ---- the lines of figures ---- */
enum { T_TIME, T_WEIGHT, T_RATIO, T_FLOW, T_DOSE, T_BEAN, T_DROP, T_CUP, T_TDSL, T_TDS, T_EYL, T_EY, T_RET, TEXTS };
#define SLOTS 7
typedef struct {
    char now;         /* the figure */
    spring_t x, a;    /* column of its left end; how bright */
    /* what is drawn */
    const fx_sprite_t *spr;
    float sig[6];
    int x0, x1;       /* columns it covers (none: x0 >= x1) */
    int32_t ux, uy, du; /* 16.16: sprite column at x0, sprite row at picture row 0, step per pixel */
    int32_t ux2, uy2, du2;
    rgb_t c;
} char_t;
typedef struct {
    spring_t x, y, s, a, gs; /* place (left end), base line, height, brightness, size of a unit after the number */
    float r, g, b;
    float was;                /* x.to in the last picture */
    char_t ch[SLOTS];
} text_t;
static text_t s_txt[TEXTS];
static lut_t s_lut[TEXTS * SLOTS];
static struct { /* a target that is taken up a little later */
    bool on;
    float wait, x, y, s, a;
} s_plan[TEXTS];
static char_t *s_vis[TEXTS * SLOTS];
static int s_nvis;

/* ---- everything else that is drawn ---- */
typedef struct {
    float ax, ay, bx, by, a; /* a = brightness 0 ... 1 */
    int tube;
    rgb_t c;
} seg_t;
#define MAXSEG 24
static seg_t s_seg[MAXSEG], s_seg0[MAXSEG];
static int s_nseg, s_nseg0;
typedef struct { /* a point of light, or (ring > 0) a circle around it */
    float x, y, r, a, ring;
    rgb_t c;
} dot_t;
#define MAXDOT 72
static dot_t s_dot[MAXDOT], s_dot0[MAXDOT];
static int s_ndot, s_ndot0;
typedef struct {
    float x, y, vx, vy;
    rgb_t c;
    bool on;
} drop_t;
#define MAXFLY 28
static drop_t s_fly[MAXFLY];
static struct {
    spring_t x, w, y, h, sec, g, a;
    int n;           /* samples of the log that are shown */
    float shown;     /* ... on their way */
    float run;       /* a light runs along the curves: where, 0 ... 1 */
    float sig[9];
    int head0;
    const uint16_t *lw, *lo;
} s_cur;
static struct {
    float t, x, k;
} s_wave[3]; /* a light that runs outwards through all tubes from column x */
static uint8_t s_colgain[FX_W]; /* /64 */
/* A button that is held wipes its side out with an edge of light, from the middle of the picture outwards: the time to
 * the left, the weight to the right. Let go too early, the edge runs back; once the hold has had its effect, a second
 * edge follows the first and leaves behind it what is to be seen now. */
static struct {
    enum { W_NONE, W_HOLD, W_BACK, W_REVEAL } phase;
    int side;         /* 1 = left button, 2 = right button */
    float p;          /* how far the edge is, 0 ... 1 */
    float from, to;   /* the columns it runs between */
    float spark;
    bool spent;       /* this press has nothing more to say */
} s_wipe;
static uint8_t s_veil[FX_W];                 /* what the wipe leaves of a column, /64; more than that near the edge */
static uint8_t s_sheet[FX_W], s_sheet0[FX_W]; /* the light of the edge itself, now and in the last picture */
static uint8_t s_sheety[FX_H];
static float s_burn[TEXTS * SLOTS][2]; /* the columns with figures in the last picture */
static int s_nburn;
static uint8_t s_dirty[2][FX_W], s_over[FX_W];

static int s_mode = -1;
static float s_t, s_mt;           /* seconds; seconds in this mode */
static spring_t s_hz;
static int s_hzi = WATERLINE, s_hzi0[2]; /* first row of liquid in this picture, and in what the two frame buffers hold */
static bool s_wet;
static spring_t s_cone;           /* how much of the dripper is drawn */
static float s_level = CONE_TIP, s_slosh;
static struct {
    float head, tail, w;
} s_kettle, s_drip;
static int s_every, s_fall, s_arrived, s_ph1, s_ph2;
static float s_ring_wait, s_flow0;
static unsigned s_turn;
static float s_rock; /* the time at which the liquid in the dripper is drawn */
static int16_t s_sway[FX_H];
static struct {
    int phase; /* 0 = none, 1 = falls, 2 = comes up */
    bool hit;
    float v;
    spring_t y;
} s_dive;
static char s_held[SLOTS + 1]; /* the weight that is falling */
static float s_knownt;
static bool s_known, s_landed;

static void mark(int a, int b) /* columns a ... b - 1 have to be put together again, for both frame buffers */
{
    a = a < 0 ? 0 : a;
    b = b > FX_W ? FX_W : b;
    if (a < b) {
        memset(s_dirty[0] + a, 1, (size_t)(b - a));
        memset(s_dirty[1] + a, 1, (size_t)(b - a));
    }
}

/* Both modes have the same foreground coverage and brightness. The soft
 * setting adds only a neutral skirt outside the antialiased contours. */
static void stroke_lut(lut_t *l, float scale, float radius, float peak, float bloom)
{
    for (int i = 0; i < 256; ++i) {
        const float edge = (float)i * (scale * 0.125f) - radius;
        float cover = 0.5f - edge * 0.92f;
        cover = cover < 0 ? 0 : cover > 1 ? 1 : cover;
        const int p = (int)(edge * 8 + 0.5f);
        float scatter = p <= 0 ? 1 : p >= 160 ? 0 : s_glow[p];
        float value = peak * (cover + bloom * scatter * (1.0f - cover));
        l->c[0][i] = value > 254.5f ? 255 : (uint8_t)(value + 0.5f);
        l->c[1][i] = 0;
    }
}

void fx_set_bloom(bool on)
{
    if (s_bloom == on) return;
    s_bloom = on;
    // Only the glyph tables change. Keep the real wave grid and animation clocks.
    for (int i = 0; i < TEXTS; i++) {
        for (int j = 0; j < SLOTS; j++) s_txt[i].ch[j].sig[0] = -2;
    }
    mark(0, FX_W);
}

bool neon_init(const fx_alloc_t *a)
{
    _Static_assert(2 * GRID * sizeof(int16_t) + MW * MH * sizeof(uint16_t) <= FX_SHARED_BYTES, "shared memory too small");
    s_grid = a->fast(FX_SHARED_BYTES);
    if (!s_grid) return false;
    s_mir = (uint16_t *)(void *)(s_grid + 2 * GRID);
    for (int k = 0; k < SETS; k++) {
#ifdef ESP_PLATFORM
        vTaskDelay(1); // Give the idle task time while building the glyph cache.
#endif
        for (const char *c = s_set[k].only; c && *c; c++) {
            if (!fx_sprite(fx_glyph(*c), s_set[k].S, s_set[k].margin, &s_spr[k][fx_glyph(*c)], a->big)) {
                return false;
            }
        }
        for (int g = 0; g < FX_GLYPHS && !s_set[k].only; g++) {
            if (!fx_sprite(g, s_set[k].S, s_set[k].margin, &s_spr[k][g], a->big)) {
                return false;
            }
        }
    }
    for (int y = 0; y < FX_H; y++) {
        const float u = ((float)y - 78) / 84;
        s_sheety[y] = (uint8_t)(fabsf(u) < 1 ? 255 * (1 - u * u) : 0);
    }
    for (int i = 0; i < 160; i++) {
        const float x = i * 0.125f;
        s_glow[i] = 0.70f * expf(-x*x/19.2f) + 0.30f * expf(-x*x/106.0f);
    }
    stroke_lut(&s_tube[TUBE_THICK], 1, 1.40f, 255, 0);
    stroke_lut(&s_tube[TUBE_THIN],  1, 1.00f, 255, 0);
    stroke_lut(&s_tube[TUBE_HAIR],  1, 0.68f, 255, 0);
    for (int dy = 0; dy < WD; dy++) {
        const float p = (float)dy / (float)(WD - 1);
        s_zmap[dy] = (uint8_t)(4 + (GD - 13) * powf(p, 0.62f)); /* the edges of the grid, where waves die, are not seen */
        s_fres[dy] = (uint8_t)(255.0f * (0.36f + 0.64f * (1 - p) * (1 - p)));
        s_aamp[dy] = (uint8_t)(1 + dy / 14);
        s_kx[dy] = (int16_t)(256.0f * (0.35f + 0.85f * p));
        s_kz[dy] = (int16_t)(256.0f * (0.45f + 1.25f * p));
        s_wz[dy] = (int16_t)(1540.0f * 6.0f / ((float)dy + 6.0f));
        const int below = (dy - (YLAND - WATERLINE)) * 5;
        s_zs[dy] = (int8_t)(below < -24 ? -24 : below > 24 ? 24 : below);
        const float haze = expf(-(float)dy / 8.0f);
        s_tint[dy][0] = (uint8_t)(9 * haze + 2);
        s_tint[dy][1] = (uint8_t)(4 * haze + 1);
        s_tint[dy][2] = (uint8_t)(2 * haze);
    }
    for (int i = -255; i <= 255; i++) {
        const float t = (float)i / 28.0f;
        s_soft[i + 255] = (int8_t)lrintf(110.0f * t / (1.0f + fabsf(t)));
    }
    for (int gx = 0; gx < GW + 2; gx++) {
        const int e = gx < GW + 1 - gx ? gx : GW + 1 - gx;
        s_damp[gx] = (uint8_t)(e >= 24 ? 16 : 16 + (24 - e) * (24 - e) / 5);
    }
    for (int g = 0; g < GW; g++) {
        // Leave the outer reflection still as the wavefront dissipates.
        const int far = g < XS / GP ? XS / GP - g : g - XS / GP;
        s_gain[g] = (uint8_t)(18 + (far < 36 ? far / 4 : 9));
    }
    for (int gz = 0; gz < GD; gz++) {
        const int e = gz < GD - 1 - gz ? gz : GD - 1 - gz;
        s_dampz[gz] = (uint8_t)(e >= 8 ? 0 : (8 - e) * (8 - e) * 2);
    }
    for (int dx = -BR; dx <= BR; dx++) {
        for (int dz = -BR; dz <= BR; dz++) {
            const float d = sqrtf((float)(dx * dx + dz * dz)) / ((float)BR + 0.5f), c = cosf(d * 1.5708f);
            s_bump[dx + BR][dz + BR] = (int16_t)(d < 1 ? lrintf(256.0f * c * c) : 0);
        }
    }
    return true;
}

/* ---- what happens ---- */

/* Something lands on the surface at column x, depth dy: a smooth dent that leaves as one ring. */
static void dent(float x, int dy, int amp)
{
    const int gx = (int)x / GP, gz = s_zmap[dy];
    for (int dx = -BR; dx <= BR; dx++) {
        for (int dz = -BR; dz <= BR; dz++) {
            const int cx = gx + dx, cz = gz + dz;
            if (cx < 0 || cx >= GW || cz < 0 || cz >= GD) {
                continue;
            }
            for (int k = 0; k < 2; k++) {
                int16_t *h = s_h[k] + (cx + 1) * ST + cz + 1;
                const int v = *h + (amp * s_bump[dx + BR][dz + BR] >> 8);
                *h = (int16_t)(v > 30000 ? 30000 : v < -30000 ? -30000 : v);
            }
        }
    }
}

static float frand(float a, float b)
{
    return a + (b - a) * (float)(fx_rand() & 1023) / 1023.0f;
}

static void splash(float x, int n, float power)
{
    const rgb_t tint = s_mode == FX_BREW ? (rgb_t){184, 184, 184} : PALE;
    for (int i = 0; i < MAXFLY && n > 0; i++) {
        if (!s_fly[i].on) {
            s_fly[i] = (drop_t){x, YLAND - 2, frand(-60, 60) * power, frand(-210, -110) * power, tint, true};
            n--;
        }
    }
}

static void light(float x, float k)
{
    int o = 0;
    for (int i = 1; i < 3; i++) {
        o = s_wave[i].t > s_wave[o].t ? i : o;
    }
    s_wave[o].t = 0;
    s_wave[o].x = x;
    s_wave[o].k = k;
}

static void segment(float ax, float ay, float bx, float by, float part, int tube, rgb_t c, float a)
{
    if (part > 0.001f && a > 0.004f && s_nseg < MAXSEG) {
        s_seg[s_nseg++] = (seg_t){ax, ay, ax + (bx - ax) * part, ay + (by - ay) * part, a, tube, c};
    }
}

static void point(float x, float y, float r, float a, float ring, rgb_t c)
{
    if (x >= 0 && x < FX_W && s_veil[(int)x] < 64) { /* wiped out like everything else there */
        a *= (float)s_veil[(int)x] / 64;
    }
    if (a > 0.01f && s_ndot < MAXDOT) {
        s_dot[s_ndot++] = (dot_t){x, y, r, a, ring, c};
    }
}

/* a line that draws itself: while it is on its way a spark sits at its end */
static void trace(float ax, float ay, float bx, float by, float part, int tube, rgb_t c, float a)
{
    segment(ax, ay, bx, by, part, tube, c, a);
    if (part > 0.01f && part < 0.99f) {
        point(ax + (bx - ax) * part, ay + (by - ay) * part, 9, part < 0.12f ? part * 8 : part > 0.88f ? (1 - part) * 8 : 1, 0, PALE);
    }
}

static void plan(int t, float x, float y, float s, float a, float wait)
{
    s_plan[t].on = true;
    s_plan[t].wait = wait;
    s_plan[t].x = x;
    s_plan[t].y = y;
    s_plan[t].s = s;
    s_plan[t].a = a;
}

static void place(int t, float x, float y, float s) /* out of sight, where it will come from */
{
    text_t *T = &s_txt[t];
    if (T->a.v < 0.02f) {
        at(&T->x, x);
        at(&T->y, y);
        at(&T->s, s);
        at(&T->a, 0);
        for (int i = 0; i < SLOTS; i++) {
            T->ch[i].now = 0; /* they do not come flying from where they stood long ago */
        }
    }
}

static void colour(int t, rgb_t c, float dt)
{
    text_t *T = &s_txt[t];
    const float k = dt <= 0 ? 1 : 1 - expf(-dt * 9);
    T->r += ((float)c.r - T->r) * k;
    T->g += ((float)c.g - T->g) * k;
    T->b += ((float)c.b - T->b) * k;
}



static void arrange(int mode, bool first, const fx_input_t *in)
{
    (void)in;
    s_mt = 0;
    static const float row[3] = {48, 110, 172};
    if (mode == FX_IDLE) {
        s_hz.to = WATERLINE;
        plan(T_TIME, 14, 132, 96, 1, 0.05f);
        plan(T_WEIGHT, 0, 132, 96, 1, 0.12f);
        plan(T_RATIO, 14, 226, 36, 0, 0);
        plan(T_FLOW, 212, 226, 36, 0, 0);
        for (int t = T_DOSE; t < TEXTS; t++) {
            plan(t, s_txt[t].x.to, s_txt[t].y.to + 60, s_txt[t].s.to, 0, 0.02f * (float)(t - T_DOSE));
        }
        s_cone.to = 0;
        s_cur.a.to = 0;
        if (s_wipe.phase == W_HOLD && s_wipe.side == 1) { /* the wipe has just taken these: they do not come back */
            static const uint8_t taken[] = {T_RATIO, T_FLOW, T_BEAN, T_DOSE, T_DROP, T_CUP};
            for (unsigned i = 0; i < sizeof taken; i++) {
                at(&s_txt[taken[i]].a, 0);
                s_plan[taken[i]].on = false;
            }
            if (s_cur.x.v < s_wipe.from) {
                at(&s_cur.a, 0);
            }
        }
        if (first) { /* switched on: everything comes up out of the liquid */
            at(&s_txt[T_TIME].x, 14);
            at(&s_txt[T_TIME].y, 132);
            at(&s_txt[T_TIME].s, 96);
            at(&s_txt[T_TIME].a, 1);
            at(&s_txt[T_WEIGHT].y, 132);
            at(&s_txt[T_WEIGHT].s, 96);
            at(&s_txt[T_WEIGHT].a, 1);
            s_dive.phase = 3;
            at(&s_dive.y, 125);
            s_dive.y.to = 0;
        }
    } else if (mode == FX_BREW) {
        s_hz.to = WATERLINE;
        plan(T_TIME, 12, 82, 72, 1, 0);
        plan(T_WEIGHT, 0, 132, 96, 1, 0);
        place(T_RATIO, 14, 226, 36);
        place(T_FLOW, 212, 226, 36);
        plan(T_RATIO, 14, 138, 36, 1, 0.22f);
        plan(T_FLOW, 212, 138, 36, 1, 0.36f);
        s_cone.to = 1;
        s_ring_wait = 0;
        s_arrived = -1;
        at(&s_cur.x, 224), at(&s_cur.w, 158), at(&s_cur.y, 78), at(&s_cur.h, 60);
        at(&s_cur.sec, 40), at(&s_cur.g, 80), at(&s_cur.a, 0);
        s_cur.a.to = 1;
        s_cur.shown = 0;
        light(XS, 1.2f);
    } else {
        s_hz.to = HZ_DRY;
        s_known = s_landed = false;
        plan(T_TIME, 8, 92, 72, 1, 0);
        plan(T_RATIO, 12, 166, 36, 1, 0.05f);
        plan(T_WEIGHT, 252, row[1], 36, 1, 0.08f);
        plan(T_FLOW, 252, row[2], 36, 1, 0.16f);
        static const struct {
            uint8_t t, row;
            int16_t x, s;
        } p[] = {{T_BEAN, 0, 208, 36}, {T_DOSE, 0, 252, 36}, {T_DROP, 1, 208, 36}, {T_CUP, 2, 208, 36}, {T_TDSL, 0, 392, 24},
                 {T_TDS, 0, 454, 36}, {T_EYL, 1, 392, 24}, {T_EY, 1, 454, 36}, {T_RET, 2, 394, 36}};
        for (unsigned i = 0; i < sizeof p / sizeof p[0]; i++) {
            place(p[i].t, p[i].x, row[p[i].row] + 44, p[i].s * 0.7f);
            plan(p[i].t, p[i].x, row[p[i].row], p[i].s, 1, 0.30f + 0.07f * (float)i);
        }
        s_cone.to = -0.08f;
        s_cur.x.to = 616, s_cur.w.to = 322, s_cur.y.to = 172, s_cur.h.to = 146;
        s_cur.a.to = 1;
        s_cur.run = -0.4f;
        light(XS, 1.0f);
    }
}

/* ---- figures as text ---- */
static void number(char *out, int value, int width) /* right-aligned, blank-padded */
{
    for (int i = width - 1; i >= 0; i--) {
        out[i] = (char)(value || i == width - 1 ? '0' + value % 10 : ' ');
        value /= 10;
    }
}

static void fixed(char *out, float v, int whole, int dec, const char *unit) /* e.g. "19.3%" */
{
    int m = 1;
    for (int i = 0; i < dec; i++) {
        m *= 10;
    }
    int t = (int)(v * (float)m + 0.5f);
    number(out, t / m, whole);
    out += whole;
    if (dec) {
        *out++ = '.';
        for (int i = dec - 1; i >= 0; i--, t /= 10) {
            out[i] = (char)('0' + t % 10);
        }
        out += dec;
    }
    strcpy(out, unit);
}

static float width_of(char c, bool unit, float gs)
{
    return c == ' ' ? 0 : fx_advance(fx_glyph(c)) * (unit ? gs : 1) + (unit ? 0.11f * (1 - gs) / 0.46f : 0);
}

static float left_of_right(float right, float s, const char *str, float gs)
{
    float w = 0;
    for (int i = 0; str[i]; i++) {
        w += width_of(str[i], str[i] == 'g' && i && str[i - 1] != '/', gs);
    }
    return right - w * s;
}

/* Bring one line forward: which figures it shows, where each of them is, and what has to be drawn for that. */
static void line(int t, const char *str, float dt, float sink, float dim, int blink)
{
    text_t *T = &s_txt[t];
    if (s_plan[t].on && (s_plan[t].wait -= dt) <= 0) {
        s_plan[t].on = false;
        if (s_plan[t].x > 0) {
            T->x.to = s_plan[t].x;
        }
        T->y.to = s_plan[t].y;
        T->s.to = s_plan[t].s;
        T->a.to = s_plan[t].a;
    }
    spring(&T->y, dt, 12.5f, 0.72f);
    spring(&T->s, dt, 13, 0.85f);
    spring(&T->a, dt, 11, 1);
    spring(&T->gs, dt, 12, 1);
    if (t == T_WEIGHT && s_mode != FX_DONE) {
        T->x.to = left_of_right(952, T->s.to, str, T->gs.to);
    }
    const float shift = T->x.to - T->was; /* the whole line is on its way to there */
    T->was = T->x.to;
    spring(&T->x, dt, 12.5f, 0.72f);
    const float S = T->s.v < 4 ? 4 : T->s.v, y = T->y.v + sink;
    float rel = 0;
    bool end = false;
    /* the line stands still: then a figure that comes, goes or gives way does so at once */
    const bool still = s_mt > 1.2f && T->y.v == T->y.to && T->s.v == T->s.to && T->a.v == T->a.to;
    if (still) {
        at(&T->x, T->x.to);
    }
    for (int i = 0; i < SLOTS; i++) {
        char_t *C = &T->ch[i];
        end = end || !str[i];
        const char c = end ? ' ' : str[i];
        const bool unit = c == 'g' && i && str[i - 1] != '/';
        const float goal = T->x.to + rel * T->s.to;
        rel += width_of(c, unit, T->gs.to);
        if (!C->now) { /* the first time: it is just there */
            C->now = c;
            at(&C->x, goal);
            at(&C->a, c == ' ' ? 0 : 1);
        }
        if (c == ' ') {
            C->a.to = 0; /* goes out, but still goes along with the others */
            C->x.to += shift;
        } else {
            if (C->a.v < 0.02f && C->a.to == 0) {
                at(&C->x, goal);
                C->x.v += T->x.v - T->x.to;
                C->x.sp = T->x.sp;
            }
            C->a.to = i == blink ? 0.16f : 1;
            C->x.to = goal;
            C->now = c;
        }
        if (still) {
            at(&C->x, C->x.to);
            if (i != blink && (C->a.to == 0 || C->a.v < 0.02f)) {
                at(&C->a, C->a.to);
            }
        }
        spring(&C->x, dt, 12.5f, 0.72f);
        spring(&C->a, dt, 14, 1);

        /* what is to be drawn, and whether that is something else than before */
        const float a = C->a.v * T->a.v * dim;
        const bool gun = C->now == 'g' && i && (str[i - 1] != '/' || end);
        const float size = S * (gun ? T->gs.v : 1), x = C->x.v;
        const int g = fx_glyph(C->now);
        int k = 0; /* the set whose size is nearest */
        for (int j = 1; j < SETS && g >= 0; j++) {
            if (s_spr[j][g].d && size * size < s_set[j].S * s_set[k].S) {
                k = j;
            }
        }
        const fx_sprite_t *A = g < 0 ? NULL : &s_spr[k][g];
        const bool seen = A && a > 0.01f && y - size * 1.1f - 26 < (float)s_hzi && x < FX_W && x + size > -30;
        const float sig[6] = {seen ? (float)(k * FX_GLYPHS + g) : -1, x, y, size, (float)(int)(a * 64),
                              T->r + T->g * 0.01f};
        if (!memcmp(sig, C->sig, sizeof sig)) {
            if (seen) {
                s_vis[s_nvis++] = C;
            }
            continue;
        }
        memcpy(C->sig, sig, sizeof sig);
        mark(C->x0, C->x1);
        C->x0 = C->x1 = 0;
        if (!seen) {
            continue;
        }
        const float scale = size / s_set[k].S;
        const bool icon = t == T_BEAN || t == T_DROP || t == T_CUP;
        const bool unit_char = C->now == 'g' || C->now == 's' || C->now == '/' || C->now == '%';
        const bool label = icon || t == T_TDSL || t == T_EYL;
        const bool dot = C->now == '.' || C->now == ':';
        const float w = icon ? 1.23f : 0.40f + size * (unit_char ? 0.032f : dot ? 0.050f : 0.040f);
        float level = label ? 147 : unit_char ? 176 : t == T_WEIGHT ? 253 : t == T_TIME ? 224 :
                      t == T_RATIO || t == T_FLOW ? 198 : 234;
        const float halo = !s_bloom ? 0.0f : label ? 0.036f : size >= 63 ? 0.162f : 0.092f;
        stroke_lut(&s_lut[t * SLOTS + i], scale, w, level * a, halo);
        C->du = (int32_t)(65536.0f / scale);
        C->x0 = (int)floorf(x - (float)A->ox * scale) + 1;
        C->x1 = C->x0 + (int)((float)A->w * scale) - 1;
        C->ux = (int32_t)(((float)C->x0 - x) / scale * 65536.0f) + (A->ox << 16) + 32768;
        C->uy = (int32_t)(-y / scale * 65536.0f) + (A->oy << 16) + 32768;
        C->spr = A;
        C->c = (rgb_t){(uint8_t)T->r, (uint8_t)T->g, (uint8_t)T->b};
        mark(C->x0, C->x1);
        s_vis[s_nvis++] = C;
    }
}

/* ---- one picture forward ---- */

static float log_at(const uint16_t *l, float i, int n) /* grams at sample i */
{
    const int k = (int)i;
    if (n < 1) {
        return 0;
    }
    if (k >= n - 1) {
        return 0.1f * (float)l[n - 1];
    }
    const float f = i - (float)k;
    return 0.1f * ((float)l[k] * (1 - f) + (float)l[k + 1] * f);
}

static float grow(float v, float room) /* the smallest of room, 1.6 room ... that holds v */
{
    while (v > room && room < 1e6f) {
        room *= 1.6f;
    }
    return room;
}

static void curves(const fx_input_t *in, float dt)
{
    s_cur.lw = in->log_water;
    s_cur.lo = in->log_out;
    if (s_mode != FX_IDLE) {
        s_cur.n = in->log_n;
    }
    if (s_mode == FX_BREW) {
        s_cur.sec.to = grow(in->brew_t * 1.04f, s_cur.sec.to);
        s_cur.g.to = grow(in->water * 1.04f, s_cur.g.to);
    } else if (s_mode == FX_DONE) {
        s_cur.sec.to = in->brew_t > 5 ? in->brew_t * 1.02f : 5;
        s_cur.g.to = in->water > 20 ? in->water * 1.05f : 20;
    }
    spring_t *all[] = {&s_cur.x, &s_cur.w, &s_cur.y, &s_cur.h, &s_cur.sec, &s_cur.g, &s_cur.a};
    float sig[9];
    for (int i = 0; i < 7; i++) {
        spring(all[i], dt, i < 4 ? 9.5f : 8, i < 4 ? 0.82f : 1);
        sig[i] = all[i]->v;
    }
    s_cur.shown = s_mode == FX_BREW ? in->brew_t / FX_LOG_STEP : (float)s_cur.n;
    if (s_cur.shown > (float)(s_cur.n - 1)) {
        s_cur.shown = (float)(s_cur.n > 1 ? s_cur.n - 1 : 0);
    }
    sig[7] = (float)(s_cur.n > 0);
    sig[8] = 0;
    const float px = s_cur.w.v / (s_cur.sec.v / FX_LOG_STEP);
    const int head = (int)(s_cur.x.v + s_cur.shown * px);
    if (memcmp(sig, s_cur.sig, sizeof sig)) {
        mark((int)(s_cur.sig[0]) - 28, (int)(s_cur.sig[0] + s_cur.sig[1]) + 30);
        mark((int)(s_cur.x.v) - 28, (int)(s_cur.x.v + s_cur.w.v) + 30);
        memcpy(s_cur.sig, sig, sizeof sig);
    } else if (head != s_cur.head0) {
        mark((head < s_cur.head0 ? head : s_cur.head0) - 26, head + 26);
    }
    s_cur.head0 = head;
    if (s_cur.a.v < 0.02f || s_cur.n < 2) {
        return;
    }
    const float ky = s_cur.h.v / s_cur.g.v;
    const float yw = s_cur.y.v - log_at(s_cur.lw, s_cur.shown, s_cur.n) * ky, yo = s_cur.y.v - log_at(s_cur.lo, s_cur.shown, s_cur.n) * ky;
    if (s_mode == FX_BREW) { /* the ends of the curves glow while they grow */
        const float beat = 0.75f + 0.25f * sinf(floorf(s_t * 12) * 0.583f); /* in steps: a step costs a redraw */
        point((float)head, yw, 5 + 1 * beat, s_cur.a.v * beat, 0, COFFEE);
        point((float)head, yo, 5, 0.7f * s_cur.a.v * beat, 0, GREEN);
    } else if (s_mode == FX_DONE) { /* later a light runs along them again and again */
        s_cur.run += dt * 0.42f;
        s_cur.run = s_cur.run > 1.5f ? 0 : s_cur.run;
        if (s_cur.run > 0 && s_cur.run < 1) {
            for (int i = 0; i < 5; i++) {
                const float u = s_cur.run - 0.012f * (float)i;
                if (u > 0) {
                    const float q = u * s_cur.shown, x = s_cur.x.v + q * px, k = (1 - 0.19f * (float)i) * ramp(1 - u, 0, 0.1f);
                    point(x, s_cur.y.v - log_at(s_cur.lw, q, s_cur.n) * ky, 5 - 0.5f*(float)i, k, 0, COFFEE);
                    point(x, s_cur.y.v - log_at(s_cur.lo, q, s_cur.n) * ky, 7 - (float)i, k * 0.8f, 0, GREEN);
                }
            }
        }
    }
}

/* The brewing control chart draws itself, a spark carries the brew to its place. */
static void chart(const fx_input_t *in, float dt)
{
    if (s_mode == FX_DONE && !s_known && in->tds > 0) {
        s_known = true;
        s_landed = false;
        s_knownt = 0;
        s_cur.x.to = 610;
        s_cur.w.to = 150;
        s_cur.run = -0.9f;
        light(500, 1.2f);
    }
    if (!s_known) {
        return;
    }
    s_knownt = s_mode == FX_DONE ? s_knownt + dt : s_knownt > 2 ? 0.55f : s_knownt - 1.6f * dt;
    if (s_mode != FX_DONE && s_knownt <= 0) { /* gone the way it came */
        s_known = false;
        return;
    }
    if (!(in->dose > 0)) return;  // TDS stays visible, no fictitious extraction point.
    const float t = s_knownt, cx = 804, cw = 142, cy = 172, ch = 148;
    const float ex = cw / (FX_CUP_EY1 - FX_CUP_EY0), ty = ch / (FX_CUP_TDS1 - FX_CUP_TDS0);
    trace(cx, cy, cx, cy - ch, ramp(t, 0.15f, 0.65f), TUBE_THIN, PALE, 0.8f);
    trace(cx, cy, cx + cw, cy, ramp(t, 0.15f, 0.65f), TUBE_THIN, PALE, 0.8f);
    for (int i = 1; i < 6; i++) {
        const float x = cx + (float)i * cw / 6;
        segment(x, cy, x, cy - 6, ramp(t, 0.3f + 0.05f * (float)i, 0.5f + 0.05f * (float)i), TUBE_HAIR, PALE, 0.7f);
    }
    for (int i = 1; i < 5; i++) {
        const float y = cy - (float)i * ch / 5;
        segment(cx, y, cx + 6, y, ramp(t, 0.3f + 0.06f * (float)i, 0.5f + 0.06f * (float)i), TUBE_HAIR, PALE, 0.7f);
    }
    const float x0 = cx + (FX_CUP_IDEAL_EY0 - FX_CUP_EY0) * ex, x1 = cx + (FX_CUP_IDEAL_EY1 - FX_CUP_EY0) * ex;
    const float y0 = cy - (FX_CUP_IDEAL_TDS1 - FX_CUP_TDS0) * ty, y1 = cy - (FX_CUP_IDEAL_TDS0 - FX_CUP_TDS0) * ty;
    const float flash = s_landed ? 1 - ramp(t, 1.7f, 2.6f) : 0, glow = 0.7f + 0.3f * flash;
    trace(x0, y1, x0, y0, ramp(t, 0.55f, 0.75f), TUBE_THIN, GOLD, glow);
    trace(x0, y0, x1, y0, ramp(t, 0.70f, 0.95f), TUBE_THIN, GOLD, glow);
    trace(x1, y1, x0, y1, ramp(t, 0.70f, 0.95f), TUBE_THIN, GOLD, glow);
    trace(x1, y0, x1, y1, ramp(t, 0.90f, 1.10f), TUBE_THIN, GOLD, glow);
    float e = fx_extraction(in), s = in->tds;
    if (s_mode != FX_DONE) {
        return;
    }
    e = e < FX_CUP_EY0 ? FX_CUP_EY0 : e > FX_CUP_EY1 ? FX_CUP_EY1 : e;
    s = s < FX_CUP_TDS0 ? FX_CUP_TDS0 : s > FX_CUP_TDS1 ? FX_CUP_TDS1 : s;
    const float px = cx + (e - FX_CUP_EY0) * ex, py = cy - (s - FX_CUP_TDS0) * ty;
    if (t > 0.95f && t < 1.72f) { /* from the figure in a high arc, a tail behind it */
        for (int i = 0; i < 12; i++) {
            const float u = (t - 0.95f) / 0.72f - 0.022f * (float)i;
            if (u <= 0 || u >= 1) {
                continue;
            }
            const float q = u * u * (1.6f - 0.6f * u), r = 1 - q;
            point(r * r * 530 + 2 * r * q * 690 + q * q * px, r * r * 30 + 2 * r * q * -26 + q * q * py, 11 - 0.7f * (float)i,
                  1 - 0.08f * (float)i, 0, i < 2 ? PALE : GOLD);
        }
    }
    if (t >= 1.67f) {
        if (!s_landed) {
            s_landed = true;
            light(px, 0.8f);
        }
        const float u = t - 1.67f, beat = 0.5f + 0.5f * sinf(u * 4.4f);
        point(px, py, 11 + 3 * beat + 8 * (1 - ramp(u, 0, 0.5f)), 1, 0, GOLD);
        for (int i = 0; i < 3; i++) { /* the blow of its landing */
            const float v = u - 0.13f * (float)i;
            if (v > 0 && v < 0.9f) {
                point(px, py, 4 + 62 * sqrtf(v / 0.9f), 0.9f * (1 - v / 0.9f), 1, GOLD);
            }
        }
        const float p = fmodf(u, 2.2f);
        if (u > 2.2f && p < 1) {
            point(px, py, 4 + 22 * p, 0.6f * (1 - p), 1, GOLD);
        }
    }
}

static void brew(const fx_input_t *in, float dt)
{
    spring(&s_cone, dt, 7, 1);
    const float c = s_cone.v;
    const bool swirl_hold = (s_mode == FX_BREW && in->lift_hold_frac > 0.001f);
    const float cone_alpha = swirl_hold ? (0.42f + 0.24f * sinf(s_t * 5.2f)) : 1.0f;
    const rgb_t cone_col = swirl_hold ? CELADON : WHITE;
    if (c > 0.01f) { /* from the tip up to the lips */
        for (int side = -1; side <= 1; side += 2) {
            const float s = (float)side;
            trace(XS + s * CONE_NECK, CONE_TIP, XS + s * CONE_RIM, CONE_TOP, ramp(c, 0, 0.8f), TUBE_THICK, cone_col, cone_alpha);
            segment(XS + s * CONE_RIM, CONE_TOP, XS + s * (CONE_RIM + 8), CONE_TOP, ramp(c, 0.8f, 1), TUBE_THICK, cone_col, cone_alpha);
        }
    }
    if (swirl_hold) {
        /* 6 s swirl-hold countdown hairline centered beneath the cone tip */
        const float half = 48.0f * (in->lift_hold_frac > 1.0f ? 1.0f : in->lift_hold_frac);
        segment(XS - half, CONE_TIP + 12, XS + half, CONE_TIP + 12, 1, TUBE_THIN, CELADON, 0.92f);
        point(XS - half, CONE_TIP + 12, 4.5f, 0.7f, 0, CELADON);
        point(XS + half, CONE_TIP + 12, 4.5f, 0.7f, 0, CELADON);
    }
    if (s_mode == FX_BREW && in->evt_type > 0 && in->evt_age >= 0.0f && in->evt_age < 1.8f) {
        /* Silent v3 event pulse (SWIRL / STIR / VALVE / TOP_DOSE / HOT_RESUME):
         * whisper-thin top-edge hairline breath + subtle pulse away from the kettle stream */
        const float u = in->evt_age / 1.8f;
        const float fade = (1.0f - u) * (1.0f - u);
        const rgb_t ec = (in->evt_type == 3 || in->evt_type == 4) ? WARM_GOLD : CELADON;
        const float bar_half = 24.0f + 56.0f * sqrtf(u);
        segment(XS - bar_half, 6, XS + bar_half, 6, 1, TUBE_HAIR, ec, 0.85f * fade);
        point(XS - bar_half, 6, 4.0f, 0.65f * fade, 0, ec);
        point(XS + bar_half, 6, 4.0f, 0.65f * fade, 0, ec);
    }
    const float held = s_mode == FX_BREW ? in->water - in->out : 0;
    const float goal = CONE_TIP - 64.0f * sqrtf(held <= 0 ? 0 : held >= 100 ? 1 : held * 0.01f);
    const float was = s_level;
    s_level = s_mode == FX_BREW ? goal : s_level + (goal - s_level) * (1 - expf(-dt * 14));
    if (s_level > CONE_TIP - 0.3f) {
        s_level = CONE_TIP;
    }
    const float stir = in->flow > 0.3f ? 1 + 0.12f * in->flow : 0;
    s_slosh += (stir - s_slosh) * (1 - expf(-dt * (stir > s_slosh ? 6 : 1.6f)));
    if (++s_turn & 1) {
        s_rock = s_t;
    }
    if (s_level < CONE_TIP && ((s_slosh > 0.06f && (s_turn & 1)) || (int)(was * 4) != (int)(s_level * 4))) {
        mark(XS - CONE_RIM, XS + CONE_RIM + 1);
    }
    /* what falls */
    const float fall = 700.0f * dt, land = s_level < CONE_TIP - 2 ? s_level : CONE_TIP - 2;
    s_kettle.w += ((0.8f + 0.36f * in->flow) - s_kettle.w) * (in->flow > 0.3f ? 0.2f : 0.05f);
    if (s_mode == FX_BREW && in->flow > 0.3f) {
        if (s_flow0 <= 0.3f) {
            s_kettle.head = 0;
            if (s_mt > 1) {
                light(XS, 0.9f); /* the next pour */
            }
        }
        s_kettle.tail = 0;
        s_kettle.head += fall;
    } else if (s_kettle.head > s_kettle.tail) {
        s_kettle.tail += fall;
    }
    s_flow0 = s_mode == FX_BREW ? in->flow : 0;
    s_kettle.head = s_kettle.head > land ? land : s_kettle.head;
    const float of = s_mode == FX_BREW ? in->out_flow : 0;
    s_every = of >= 1.5f ? 0 : of >= 0.5f ? 64 : 128;
    s_drip.w = s_every ? 1.0f : 0.3f + 0.2f * of;
    if (of > 0.05f) {
        s_drip.tail = CONE_TIP;
        s_drip.head = (s_drip.head < CONE_TIP ? CONE_TIP : s_drip.head) + fall;
    } else if (s_drip.head > s_drip.tail) {
        s_drip.tail += fall;
    }
    s_drip.head = s_drip.head > YLAND ? YLAND : s_drip.head;
    for (int y = 0; y < FX_H; y++) {
        s_sway[y] = (int16_t)((30 * y / YLAND) * fx_sin8[((int)((float)y * 3.67f - s_t * 448.0f)) & 255] / 127);
    }
    if (s_mode == FX_BREW || s_kettle.head > s_kettle.tail || s_drip.head > s_drip.tail) {
        mark(XS - 14, XS + 15);
    }
    // The wave grid advances once per picture. Cap the elapsed time used
    // by the emitter so the last crest has room to travel even at 30 fps.
    if (s_ring_wait > 0) s_ring_wait -= dt < 0.025f ? dt : 0.025f;
    if (s_drip.head >= YLAND && s_drip.head > s_drip.tail) {
        // In a train of drops only a stronger impact sends out a travelling
        // wave. Keep the smaller drops visible and time the ring to contact.
        const int n = s_every ? (s_fall + 8192 + 12 - YLAND) / s_every : -1;
        const bool contact = !s_every || n != s_arrived;
        s_arrived = n;
        if (contact && s_ring_wait <= 0) {
            const float f = of > 6 ? 6 : of;
            s_ring_wait = 0.99f - 0.033f * f + frand(-0.05f, 0.05f);
            dent(XS, YLAND - WATERLINE, -(860 + (int)(54 * f)));
            splash(XS, 1, 0.69f);
        }
    }
}

static void droplets(float dt)
{
    for (int i = 0; i < MAXFLY; i++) {
        drop_t *p = &s_fly[i];
        if (!p->on) {
            continue;
        }
        p->vy += 620 * dt;
        p->x += p->vx * dt;
        p->y += p->vy * dt;
        if (p->y > YLAND && p->vy > 0) {
            p->on = false;
            continue;
        }
        if (s_ndot < MAXDOT) {
            s_dot[s_ndot++] = (dot_t){p->x, p->y, 5, 0.95f, 0, p->c};
        }
    }
}

/* the weight falls into the liquid and the new one comes up; returns how deep it is */
static float dive(const fx_input_t *in, float dt, const char *text, char *show)
{
    if (in->tared && s_mode == FX_IDLE && s_mt > 0.4f) {
        s_dive.phase = 1;
        s_dive.hit = false;
        s_dive.v = -130;
        at(&s_dive.y, s_dive.y.v);
    }
    strcpy(show, text);
    if (s_dive.phase == 1) {
        strcpy(show, s_held);
        s_dive.v += 2300 * dt;
        s_dive.y.v += s_dive.v * dt;
        if (!s_dive.hit && s_dive.y.v > WATERLINE - 132) {
            s_dive.hit = true;
            for (int i = 0; i < SLOTS; i++) {
                const char_t *C = &s_txt[T_WEIGHT].ch[i];
                if (C->now && C->a.to > 0.5f && C->now != '.') {
                    dent(C->x.v + 28, 12, -1150);
                    splash(C->x.v + 28, 4, 1.25f);
                }
            }
        }
        if (s_dive.y.v > 122) {
            s_dive.phase = 2;
            s_dive.y.sp = 0;
            s_dive.y.to = 0;
            for (int i = 0; i < SLOTS; i++) {
                s_txt[T_WEIGHT].ch[i].now = 0; /* below the surface nobody sees it change */
            }
            dent(850, 14, 800);
            strcpy(show, text);
        }
    } else if (s_dive.phase) {
        spring(&s_dive.y, dt, 10.5f, 0.5f);
        if (s_dive.y.v == s_dive.y.to && s_dive.y.sp == 0) {
            s_dive.phase = 0;
        }
    } else {
        strcpy(s_held, text);
    }
    return s_dive.y.v;
}

/* The hold of a button: where the edge of light is, and what it leaves of every column. */
static void wipe(const fx_input_t *in, float dt)
{
    const float begin = in->press == 1 ? 0.2f : 0.35f, end = in->press == 1 ? FLOW_LONG_PRESS : FLOW_OFF_PRESS;
    if (!in->press) {
        s_wipe.spent = false;
    }
    if (in->press && !s_wipe.spent && in->press_t >= begin) {
        if (s_wipe.phase != W_HOLD) {
            const float weight = s_txt[T_WEIGHT].x.v - 16;
            s_wipe.phase = W_HOLD;
            s_wipe.side = in->press;
            s_wipe.from = in->press == 1 ? (s_mode == FX_IDLE ? 272 : s_mode == FX_BREW ? 404 : 384) : s_mode == FX_DONE ? 384 : weight;
            s_wipe.to = in->press == 1 ? -30 : FX_W + 30;
        }
        s_wipe.p = (in->press_t - begin) / (end - begin);
        if (s_wipe.p >= 1) { /* this was it */
            s_wipe.phase = W_REVEAL;
            s_wipe.p = 0;
            s_wipe.spent = true;
        }
    } else if (s_wipe.phase == W_HOLD) {
        s_wipe.phase = W_BACK;
    } else if (s_wipe.phase == W_BACK && (s_wipe.p -= dt * 4.5f) <= 0) {
        s_wipe.phase = W_NONE;
    } else if (s_wipe.phase == W_REVEAL && (s_wipe.p += dt * 2.6f) >= 1) {
        s_wipe.phase = W_NONE;
    }
    memset(s_veil, 64, sizeof s_veil);
    memset(s_sheet, 0, sizeof s_sheet);
    if (s_wipe.phase == W_NONE) {
        /* Wake obsidian-glass specular light sweep (matches launch film black-glass reveal) */
        if (s_mode == FX_IDLE && in->t >= 0.0f && in->t < 0.72f) {
            const float u = in->t / 0.72f;
            const float ease_u = u * u * (3.0f - 2.0f * u);
            const float edge = -80.0f + (FX_W + 160.0f) * ease_u;
            const float env = u < 0.12f ? (u / 0.12f) : (u > 0.82f ? (1.0f - u) / 0.18f : 1.0f);
            for (int x = 0; x < FX_W; x++) {
                const float d = (float)x - edge;
                float k = d > 18.0f ? 0.0f : d < -36.0f ? 1.0f : (18.0f - d) / 54.0f;
                const float glint = expf(-(d * d) / (2.0f * 26.0f * 26.0f));
                s_veil[x] = (uint8_t)(64.0f * k);
                s_sheet[x] = (uint8_t)(glint * env * 110.0f);
            }
        }
        return;
    }
    const bool left = s_wipe.side == 1, reveal = s_wipe.phase == W_REVEAL;
    const float edge = s_wipe.from + (s_wipe.to - s_wipe.from) * s_wipe.p, rise = ramp(s_wipe.p, 0, 0.08f);
    for (int x = 0; x < FX_W; x++) {
        const float ahead = left ? edge - (float)x : (float)x - edge; /* > 0: the edge has not been here yet */
        /* sharp in front, a tail of light behind */
        const float l = ahead > 0 ? expf(-ahead / 7) : 0.45f * expf(ahead / 26) + 0.55f * expf(ahead / 4);
        s_sheet[x] = (uint8_t)(l < 0.02f ? 0 : 200 * l * rise);
        const bool mine = left ? (float)x < s_wipe.from : (float)x > s_wipe.from;
        if (!mine) {
            if (!left && !reveal) { /* everything is about to go: the rest gets dark meanwhile */
                s_veil[x] = (uint8_t)(64 - 44 * s_wipe.p);
            }
            continue;
        }
        float k = ahead < -5 ? 0 : ahead > 5 ? 1 : (ahead + 5) / 10; /* what is still there of the old */
        k = reveal ? 1 - k : k;
        const float near = 1 - fabsf(ahead) / 44;
        s_veil[x] = (uint8_t)(64 * k * (1 + (near > 0 ? 1.7f * near * near * rise : 0)));
    }
    /* sparks where it burns a figure away */
    s_wipe.spark += dt * (s_wipe.phase == W_HOLD ? 90 : 0);
    for (; s_wipe.spark >= 1; s_wipe.spark -= 1) {
        bool lit = false;
        for (int i = 0; i < s_nburn && !lit; i++) {
            lit = edge > s_burn[i][0] && edge < s_burn[i][1];
        }
        for (int i = 0; i < MAXFLY && lit; i++) {
            if (!s_fly[i].on) {
                s_fly[i] = (drop_t){edge, frand(40, 128), frand(20, 150) * (left ? 1 : -1), frand(-130, 20), left ? CYAN : AMBER, true};
                break;
            }
        }
    }
}

void neon_update(const fx_input_t *in, bool again)
{
    const float dt = in->dt;
    s_t = in->t;
    s_ph1 = (int)(s_t * 70.0f);
    s_ph2 = (int)(s_t * 43.0f);
    s_fall = (int)(s_t * 260.0f);
    s_nseg0 = s_nseg, s_ndot0 = s_ndot;
    memcpy(s_seg0, s_seg, sizeof s_seg);
    memcpy(s_dot0, s_dot, sizeof s_dot);
    s_nburn = again ? 0 : s_nvis;
    for (int i = 0; i < s_nburn; i++) { /* without the glow at both sides */
        s_burn[i][0] = (float)s_vis[i]->x0 + 26;
        s_burn[i][1] = (float)s_vis[i]->x1 - 26;
    }
    s_nseg = s_ndot = s_nvis = 0;
    if (again) {
        memset(s_grid, 0, 2 * GRID * sizeof(int16_t) + MW * MH * sizeof(uint16_t));
        s_h[0] = s_grid;
        s_h[1] = s_grid + GRID;
        memset(s_txt, 0, sizeof s_txt);
        memset(s_plan, 0, sizeof s_plan);
        memset(s_fly, 0, sizeof s_fly);
        memset(&s_cur, 0, sizeof s_cur);
        memset(&s_kettle, 0, sizeof s_kettle);
        memset(&s_drip, 0, sizeof s_drip);
        memset(&s_dive, 0, sizeof s_dive);
        memset(&s_wipe, 0, sizeof s_wipe);
        memset(s_veil, 64, sizeof s_veil);
        s_wipe.spent = in->press != 0; /* the press that switched it on */
        at(&s_hz, WATERLINE);
        at(&s_cone, 0);
        s_cur.sec.v = s_cur.g.v = 1;
        s_level = CONE_TIP;
        s_nseg0 = s_ndot0 = 0;
        s_known = false;
        s_wave[0].t = s_wave[1].t = s_wave[2].t = 9;
        s_flow0 = s_slosh = 0;
        s_mode = -1;
        for (int t = 0; t < TEXTS; t++) {
            at(&s_txt[t].gs, 1);
        }
        at(&s_txt[T_WEIGHT].gs, 0.54f);
        mark(0, FX_W);
    }
    s_mt += dt;
    if ((int)in->mode != s_mode) {
        const bool first = s_mode < 0;
        const bool dry = s_hz.v > WATERLINE + 20;
        if (first && in->mode != FX_IDLE) {
            at(&s_txt[T_WEIGHT].s, 40), at(&s_txt[T_TIME].s, 40);
            at(&s_txt[T_WEIGHT].y, 100), at(&s_txt[T_TIME].y, 90);
        }
        s_mode = in->mode;
        arrange(s_mode, first, in);
        if (s_mode == FX_IDLE && dry) { /* the surface settles as it returns */
            memset(s_grid, 0, 2 * GRID * sizeof(int16_t));
            for (int i = 0; i < 3; i++) {
                dent(frand(20, FX_W - 20), 6 + (int)(fx_rand() % 26), i & 1 ? -550 : 550);
            }
        } else if (s_mode == FX_BREW) {
            for (int i = 0; i < 2 * GRID; i++) {
                s_grid[i] = (int16_t)(s_grid[i] / 4);
            }
        }
    }
    s_txt[T_WEIGHT].gs.to = s_mode == FX_DONE ? 1 : 0.54f;

    /* the surface: it drains and comes back */
    wipe(in, dt);
    spring(&s_hz, dt, s_mode == FX_DONE ? 6 : 8, s_mode == FX_DONE ? 1 : 0.8f);
    s_hzi = (int)(s_hz.v + 0.5f);
    s_hzi = s_hzi < WATERLINE ? WATERLINE : s_hzi > FX_H ? FX_H : s_hzi;
    s_wet = s_hzi < FX_H;
    if (s_hzi != s_hzi0[fx_target_index()]) {
        mark(0, FX_W);
    }
    s_hzi0[fx_target_index()] = s_hzi;

    /* the other things first: their light may be needed by the figures */
    curves(in, dt);
    chart(in, dt);
    brew(in, dt);
    droplets(dt);

    /* the figures */
    char text[12], show[12];
    const float shown = s_mode == FX_IDLE ? in->timer : in->brew_t;
    const int sec = (int)shown;
    text[0] = (char)(sec >= 600 ? '0' + sec / 600 % 10 : ' ');
    text[1] = (char)('0' + sec / 60 % 10);
    text[2] = ':';
    text[3] = (char)('0' + sec % 60 / 10);
    text[4] = (char)('0' + sec % 10);
    text[5] = 0;
    const bool lit = s_mode != FX_IDLE || in->timer_run || in->press == 1;
    static float s_lit;
    s_lit += ((lit ? 1.0f : 0.42f) - s_lit) * (1 - expf(-dt * 8));
    s_lit = fabsf(s_lit - (lit ? 1.0f : 0.42f)) < 0.01f ? (lit ? 1.0f : 0.42f) : s_lit;
    colour(T_TIME, CYAN, s_txt[T_TIME].r > 0 ? dt : 0);
    line(T_TIME, text, dt, s_dive.phase == 3 ? s_dive.y.v : 0, s_lit,
         s_mode == FX_IDLE && in->timer_run && shown - (float)sec >= 0.5f ? 2 : -1);

    const float grams = s_mode == FX_IDLE ? in->weight : in->water;
    int t10 = (int)(fabsf(grams) * 10.0f + 0.5f);
    t10 = t10 > 99999 ? 99999 : t10;
    if (s_mode == FX_DONE) {
        number(text, (t10 + 5) / 10, 4);
        text[4] = text[5] = ' ';
    } else {
        number(text, t10 / 10, 4);
        text[4] = '.';
        text[5] = (char)('0' + t10 % 10);
        if (grams < 0 && t10 > 0 && t10 < 10000) {
            text[t10 >= 1000 ? 0 : t10 >= 100 ? 1 : 2] = '-';
        }
        if (s_mode == FX_BREW && t10 >= 10000) { /* the dripper is in the way of a fifth place */
            text[4] = text[5] = ' ';
        }
    }
    text[6] = 'g';
    text[7] = 0;
    if (in->missing && s_mode != FX_DONE) strcpy(text, "  --.-g");
    const float deep = dive(in, dt, text, show);
    colour(T_WEIGHT, AMBER, s_txt[T_WEIGHT].r > 0 ? dt : 0);
    line(T_WEIGHT, show, dt, deep, 1, -1);

    if (in->dose > 0) {
        float r = in->water / in->dose;
        r = r > 99.9f ? 99.9f : r;
        text[0] = '1';
        text[1] = ':';
        fixed(text + 2, r, 2, 1, "");
    } else {
        text[0] = 0;
    }
    static char ratio[12], flow[12], last[5][12]; /* what fades out keeps its figures */
    if (s_mode != FX_IDLE) {
        strcpy(ratio, text);
    }
    colour(T_RATIO, PINK, 0);
    line(T_RATIO, ratio, dt, 0, 1, -1);
    if (s_mode == FX_BREW) {
        fixed(flow, in->out_flow > 9.9f ? 9.9f : in->out_flow, 1, 1, "g/s");
    } else if (s_mode == FX_DONE) { /* the same place now has all that came out */
        fixed(flow, in->out, 4, 0, "g");
    }
    if (s_mode == FX_IDLE && in->dose_feedback > 0) {
        segment(462, 69, 475, 82, 1, TUBE_THICK, CELADON, 1);
        segment(475, 82, 499, 55, 1, TUBE_THICK, CELADON, 1);
        point(480, 69, 26.0f + 10.0f * sinf(s_t * 6.0f), 0.55f, 1, CELADON);
    } else if (s_mode == FX_IDLE && in->dose_feedback < 0) {
        segment(468, 58, 492, 82, 1, TUBE_THICK, PINK, 1);
        segment(492, 58, 468, 82, 1, TUBE_THICK, PINK, 1);
    }
    /* Subtle obsidian-safe telemetry hairline: only visible while charging or battery <= 15% */
    if (in->chg_state == 1) {
        const float br_c = 0.40f + 0.45f * (0.5f + 0.5f * sinf(s_t * 2.4f));
        segment(916, 185, 948, 185, 1, TUBE_HAIR, WARM_GOLD, br_c);
    } else if (in->chg_state == 2) {
        segment(924, 185, 948, 185, 1, TUBE_HAIR, CELADON, 0.55f);
    } else if (in->batt_soc > 0 && in->batt_soc <= 15) {
        const float br_l = 0.35f + 0.55f * (0.5f + 0.5f * sinf(s_t * 4.5f));
        segment(920, 185, 948, 185, 1, TUBE_HAIR, WARM_GOLD, br_l);
    }
    colour(T_FLOW, GREEN, 0);
    line(T_FLOW, flow, dt, 0, 1, -1);
    if (s_mode == FX_DONE) {
        if (in->dose > 0) fixed(last[0], in->dose, 2, 1, "g");
        else strcpy(last[0], "--.-g");
        if (s_known) {
            fixed(last[1], in->tds, 1, 2, "%");
            if (in->dose > 0) fixed(last[2], fx_extraction(in), 2, 1, "%");
            else strcpy(last[2], "--.-%");
        } else {
            strcpy(last[1], "-.--%");
            strcpy(last[2], "--.-%");
        }
        if (in->dose > 0) {
            const float k = fx_retention(in);
            fixed(last[3], k < 0 ? 0 : k, 1, 1, "g/g");
        } else strcpy(last[3], "-.-g/g");
    }
    /* what is not known yet breathes, one figure after the other */
    const float br = s_known ? 1 : 0.55f + 0.35f * sinf(s_mt * 3.2f), br2 = s_known ? 1 : 0.55f + 0.35f * sinf(s_mt * 3.2f - 0.9f);
    static const uint8_t which[9] = {T_BEAN, T_DOSE, T_DROP, T_CUP, T_TDSL, T_TDS, T_EYL, T_EY, T_RET};
    const char *const say[9] = {"b", last[0], "w", "c", "TDS", last[1], "EY", last[2], last[3]};
    const rgb_t col[9] = {PALE, WHITE, PALE, PALE, VIOLET, VIOLET, AMBER, AMBER, WHITE};
    for (int i = 0; i < 9; i++) {
        colour(which[i], col[i], 0);
        line(which[i], say[i], dt, 0, (i == 4 || i == 5 ? br : i == 6 || i == 7 ? br2 : 1), -1);
    }

    /* columns that points and lines cover, now or in the last picture */
    memset(s_over, 0, sizeof s_over);
    for (int pass = 0; pass < 2; pass++) {
        const dot_t *d = pass ? s_dot0 : s_dot;
        for (int i = 0; i < (pass ? s_ndot0 : s_ndot); i++) {
            const int a = (int)(d[i].x - d[i].r) - 8, b = (int)(d[i].x + d[i].r) + 9;
            mark(a, b);
            for (int x = a < 0 ? 0 : a; !pass && x < b && x < FX_W; x++) {
                s_over[x] = 1;
            }
        }
    }
    for (int i = 0; i < s_nseg || i < s_nseg0; i++) {
        if (i < s_nseg && i < s_nseg0 && !memcmp(&s_seg[i], &s_seg0[i], sizeof(seg_t))) {
            continue;
        }
        for (int pass = 0; pass < 2; pass++) {
            const seg_t *g = pass ? &s_seg0[i] : &s_seg[i];
            if (i < (pass ? s_nseg0 : s_nseg)) {
                mark((int)(g->ax < g->bx ? g->ax : g->bx) - 28, (int)(g->ax > g->bx ? g->ax : g->bx) + 29);
            }
        }
    }
    for (int x = XS - 14; x <= XS + 14; x++) {
        s_over[x] = 1;
    }

    /* the lights that run through the tubes */
    static uint8_t gain[FX_W];
    memset(gain, 64, sizeof gain);
    for (int i = 0; i < 3; i++) {
        if (s_wave[i].t > 0.9f) {
            continue;
        }
        s_wave[i].t += dt;
        const float r = s_wave[i].t * 1150, k = s_wave[i].k * (1 - ramp(s_wave[i].t, 0.3f, 0.9f)) * 64;
        for (int side = -1; side <= 1; side += 2) {
            const int mid = (int)(s_wave[i].x + (float)side * r);
            for (int x = mid - 48; x <= mid + 48; x++) {
                if (x >= 0 && x < FX_W) {
                    const float u = 1 - fabsf((float)(x - mid)) / 48, v = (float)gain[x] + k * u * u;
                    gain[x] = (uint8_t)(v > 255 ? 255 : v);
                }
            }
        }
    }
    for (int x = 0; x < FX_W; x++) {
        if (s_veil[x] != 64) {
            const int v = gain[x] * s_veil[x] >> 6;
            gain[x] = (uint8_t)(v > 255 ? 255 : v);
        }
        if (gain[x] != s_colgain[x] || s_sheet[x] != s_sheet0[x]) {
            s_sheet0[x] = s_sheet[x];
            s_colgain[x] = gain[x];
            s_dirty[0][x] = s_dirty[1][x] = 1;
        }
    }

    if (s_wet) {
        int16_t *h = s_h[1]; /* the step of the last picture */
        s_h[1] = s_h[0];
        s_h[0] = h;
        if (s_mode == FX_IDLE && fx_rand() % 120 == 0) {
            const int g = 6 + (int)(fx_rand() % (GW - 12));
            dent((float)(g * GP), 2 + (int)(fx_rand() % (WD - 4)), 150 - (int)(fx_rand() % 300));
        }
    }
}

/* ---- drawing: on both cores ---- */

/* One step of the wave equation: s_h[0] is the surface now, s_h[1] the one before and then the one after. */
static void step(int part, int parts)
{
    unsigned d = (unsigned)(s_ph1 * 7 + part * 97);
    for (int gx = 1 + GW * part / parts; gx <= GW * (part + 1) / parts; gx++) {
        const int16_t *a = s_h[0] + gx * ST + 1;
        int16_t *b = s_h[1] + gx * ST + 1;
        const int k = s_damp[gx];
        for (int gz = 0; gz < GD; gz++) {
            d = (d + 619u) & 1023u;
            const int sum = a[gz - ST] + a[gz + ST] + a[gz - 1] + a[gz + 1];
            int v = ((sum + (int)(d >> 9)) >> 1) - b[gz];
            // Dampen the change in height, so a quiet patch stays quiet.
            v -= ((v - b[gz]) * (k + s_dampz[gz]) + (int)d) >> 10;
            b[gz] = (int16_t)(v > 32000 ? 32000 : v < -32000 ? -32000 : v);
        }
    }
}

static inline void glow(uint16_t *o, const lut_t *l, int d, rgb_t c, int a) /* a: /256 */
{
    const int g = l->c[0][d] * a >> 8, w = l->c[1][d] * a >> 8;
    o[0] = (uint16_t)(o[0] + (g * c.b >> 8) + w);
    o[1] = (uint16_t)(o[1] + (g * c.g >> 8) + w);
    o[2] = (uint16_t)(o[2] + (g * c.r >> 8) + w);
}

static inline void over(uint16_t *o, const lut_t *l, int d, rgb_t c, int a) /* the brighter one wins */
{
    const int g = l->c[0][d] * a >> 8, w = l->c[1][d] * a >> 8;
    const int v[3] = {(g * c.b >> 8) + w, (g * c.g >> 8) + w, (g * c.r >> 8) + w};
    for (int i = 0; i < 3; i++) {
        o[i] = v[i] > o[i] ? (uint16_t)v[i] : o[i];
    }
}

static void put_char(const char_t *C, int x, uint16_t *acc, int rows)
{
    const fx_sprite_t *s = C->spr;
    const lut_t *l = &s_lut[(int)(((const char *)C - (const char *)s_txt) / sizeof(text_t)) * SLOTS +
                            (int)(C - s_txt[((const char *)C - (const char *)s_txt) / sizeof(text_t)].ch)];
    const int sx = (C->ux + (x - C->x0) * C->du) >> 16;
    if (sx < 0 || sx >= s->w) {
        return;
    }
    const uint8_t *col = s->d + sx * s->h;
    int y0 = C->uy >= 0 ? 0 : (int)((-(int64_t)C->uy + C->du - 1) / C->du);
    int y1 = (int)((((int64_t)s->h << 16) - C->uy + C->du - 1) / C->du);
    y1 = y1 > rows ? rows : y1;
    int32_t v = C->uy + y0 * C->du;
    uint16_t *o = acc + y0 * 3;
    for (int y = y0; y < y1; y++, v += C->du, o += 3) {
        const uint16_t gray = l->c[0][col[v >> 16]];
        if (gray > o[0]) o[0] = o[1] = o[2] = gray;
    }
}

static void put_seg(const seg_t *S, int x, uint16_t *acc, int rows)
{
    const float X = (float)x, lo = S->ax < S->bx ? S->ax : S->bx, hi = S->ax > S->bx ? S->ax : S->bx;
    if (X < lo - 27 || X > hi + 27) {
        return;
    }
    const float dx = S->bx - S->ax, dy = S->by - S->ay, len = sqrtf(dx * dx + dy * dy) + 1e-6f;
    const float ux = dx / len, uy = dy / len;
    int y0 = (int)((S->ay < S->by ? S->ay : S->by) - 27), y1 = (int)((S->ay > S->by ? S->ay : S->by) + 28);
    y0 = y0 < 0 ? 0 : y0;
    y1 = y1 > rows ? rows : y1;
    const lut_t *l = &s_tube[S->tube];
    const int a = (int)(S->a * 256);
    for (int y = y0; y < y1; y++) {
        const float px = X - S->ax, py = (float)y - S->ay, u = px * ux + py * uy;
        float d = fabsf(px * uy - py * ux);
        if (d > 28) {
            continue;
        }
        if (u < 0 || u > len) {
            const float e = u < 0 ? u : u - len;
            d = sqrtf(d * d + e * e);
        }
        if (d < 31) {
            glow(acc + y * 3, l, (int)(d * 8), S->c, a);
        }
    }
}

static void put_dot(const dot_t *D, int x, uint16_t *acc, int y0, int y1)
{
    const float dx = (float)x - D->x, out = D->ring > 0 ? D->r + 7 : D->r;
    if (fabsf(dx) >= out) {
        return;
    }
    const float span = sqrtf(out * out - dx * dx);
    const int a = (int)ceilf(D->y - span), b = (int)(D->y + span);
    y0 = a > y0 ? a : y0;
    y1 = b + 1 < y1 ? b + 1 : y1;
    for (int y = y0; y < y1; y++) {
        const float dy = (float)y - D->y, r2 = dx * dx + dy * dy;
        float k, w;
        if (D->ring > 0) {
            const float e = 1 - fabsf(sqrtf(r2) - D->r) / 7;
            k = e > 0 ? e * e * e : 0;
            w = k * k * 0.5f;
        } else { /* a small hot middle in a round glow */
            const float e = 1 - r2 / (D->r * D->r);
            k = e * e * e * 0.9f;
            w = e > 0.86f ? 0.9f : k * k * 0.6f;
        }
        uint16_t *o = acc + (y) * 3;
        o[0] = (uint16_t)(o[0] + (int)(D->a * (k * (float)D->c.b + w * 235)));
        o[1] = (uint16_t)(o[1] + (int)(D->a * (k * (float)D->c.g + w * 235)));
        o[2] = (uint16_t)(o[2] + (int)(D->a * (k * (float)D->c.r + w * 235)));
    }
}

/* the two curves, with a glow that hangs from them down to the ground */
static void put_curves(int x, uint16_t *acc, int rows)
{
    const float X = (float)x - s_cur.x.v;
    if (s_cur.a.v < 0.02f || X < -26 || X > s_cur.w.v + 28) {
        return;
    }
    const int al = (int)(s_cur.a.v * 256);
    const float base = s_cur.y.v + 4;
    const float px = s_cur.sec.v / FX_LOG_STEP / s_cur.w.v, ky = s_cur.h.v / s_cur.g.v; /* samples per pixel, pixels per gram */
    { /* the ground */
        const float e = X < 0 ? -X : X > s_cur.w.v ? X - s_cur.w.v : 0;
        for (int y = (int)base - 16; y < (int)base + 17 && y < rows; y++) {
            if (y >= 0) {
                const float d = sqrtf(((float)y - base) * ((float)y - base) + e * e);
                over(acc + y * 3, &s_tube[TUBE_HAIR], (int)(d * 8) > 255 ? 255 : (int)(d * 8), PALE, al / 2);
            }
        }
    }
    if (s_cur.n < 2) {
        return;
    }
    const float head = s_cur.shown / px;
    for (int k = 0; k < 2; k++) {
        const uint16_t *l = k ? s_cur.lo : s_cur.lw;
        const rgb_t c = k ? GREEN : AMBER;
        const float in = X < 0 ? 0 : X > head ? head : X, e = X - in;
        const float yc = s_cur.y.v - log_at(l, in * px, s_cur.n) * ky;
        const float i0 = in > 1.5f ? in - 1.5f : 0, i1 = in + 1.5f > head ? head : in + 1.5f;
        const float dy = i1 > i0 ? (log_at(l, i1 * px, s_cur.n) - log_at(l, i0 * px, s_cur.n)) * ky / (i1 - i0) : 0;
        const float n = 1 / sqrtf(1 + dy * dy);
        /* where the curve ends or bends, its light must not go on straight ahead */
        const float hi = s_cur.y.v - log_at(l, (in + 13 > head ? head : in + 13) * px, s_cur.n) * ky;
        const float lo = s_cur.y.v - log_at(l, (in < 13 ? 0 : in - 13) * px, s_cur.n) * ky;
        const int reach = (int)(26 / n) > 90 ? 90 : (int)(26 / n);
        int y0 = (int)yc - reach, y1 = (int)yc + reach;
        y0 = y0 < 0 ? 0 : y0;
        y1 = y1 > rows ? rows : y1;
        for (int y = y0; y < y1; y++) {
            float d = fabsf((float)y - yc) * n;
            d = (float)y < hi && hi - (float)y > d ? hi - (float)y : (float)y > lo && (float)y - lo > d ? (float)y - lo : d;
            d = e != 0 ? sqrtf(d * d + e * e) : d;
            if (d < 31) {
                over(acc + y * 3, &s_tube[k ? TUBE_THIN : TUBE_THICK], (int)(d * 8), c, al);
            }
        }
        if (e == 0) {
            const float end = head - X < 14 ? (head - X) / 14 : 1;
            for (int y = (int)yc < 0 ? 0 : (int)yc; y < (int)base && y < rows; y++) {
                const int f = (int)((k ? 15.0f : 24.0f) * s_cur.a.v * end * (1 - ((float)y - yc) / (s_cur.h.v + 6)));
                if (f > 0) {
                    acc[y * 3] = (uint16_t)(acc[y * 3] + (f * c.b >> 8));
                    acc[y * 3 + 1] = (uint16_t)(acc[y * 3 + 1] + (f * c.g >> 8));
                    acc[y * 3 + 2] = (uint16_t)(acc[y * 3 + 2] + (f * c.r >> 8));
                }
            }
        }
    }
}

static inline void add_white(uint16_t *pixel, int value)
{
    pixel[0] += value;
    pixel[1] += value;
    pixel[2] += value;
}

static float liquid_surface(int x)
{
    return s_level + s_slosh * (1.5f * sinf((float)x * 0.11f + s_rock * 9)
                             + 1.1f * sinf((float)x * 0.19f - s_rock * 13));
}

// Celadon surface (#9EDDD2) and deeper pigment, with the same
// luminance falloff as the white study. The meniscus stays white.
static const rgb_t celadon[] = {{158, 221, 210}, {84, 214, 200}};

/* A narrow white surface above translucent liquid. Keep the luminance
 * gradient relative to the moving surface as the level rises and falls. */
static void put_liquid(int x, uint16_t *acc)
{
    const int ax = x < XS ? XS - x : x - XS;
    if (s_level >= CONE_TIP || ax >= CONE_RIM - 3) {
        return;
    }
    const int yb = (ax <= CONE_NECK ? CONE_TIP : CONE_TIP - (ax - CONE_NECK) * (CONE_TIP - CONE_TOP) / (CONE_RIM - CONE_NECK)) - 2;
    const float top = liquid_surface(x);
    for (int y = top < 0 ? 0 : (int)top; y < yb; y++) {
        const float depth = (float)y - top;
        const float cover = depth < 0 ? 1 + depth : 1;
        const float rim = depth < 0.75f ? 1 : depth > 1.75f ? 0 : 1.75f - depth;
        const float body = 12.0f + 190.0f / (1 + depth * 0.038f);
        const rgb_t *shade = celadon;
        const float t = depth <= 0 ? 0 : depth / (depth + 32.0f);
        const float white = cover * rim * 255.0f, light = cover * (1.0f - rim) * body / 202.0f;
        uint16_t *o = acc + 3 * y;
        o[0] += (int)(white + light * (shade[0].b + (shade[1].b - shade[0].b) * t) + .5f);
        o[1] += (int)(white + light * (shade[0].g + (shade[1].g - shade[0].g) * t) + .5f);
        o[2] += (int)(white + light * (shade[0].r + (shade[1].r - shade[0].r) * t) + .5f);
    }
}

/* what falls through the middle, rows y0 ... y1 - 1 */
static void put_streams(int x, uint16_t *acc, int y0, int y1)
{
    if (x < XS - 14 || x > XS + 14) {
        return;
    }
    for (int k = 0; k < 2; k++) {
        const float head = k ? s_drip.head : s_kettle.head, tail = k ? s_drip.tail : s_kettle.tail;
        if (head <= tail || head <= y0) {
            continue;
        }
        // Let the white stream meet the moving rim, including its troughs.
        const bool landed = head + 1 >= (k ? YLAND : s_level);
        const float end = !k && landed ? fminf(CONE_TIP, liquid_surface(x) + 1.5f) : head;
        const float w = k ? s_drip.w : s_kettle.w;
        const int a = (int)tail > y0 ? (int)tail : y0, b = (int)end < y1 ? (int)end : y1;
        for (int y = a; y < b; y++) {
            float thick = w;
            if (k && s_every) { /* drops: round below, drawn out above */
                const int at_ = (y - s_fall) & (s_every - 1);
                if (at_ >= 13) {
                    continue;
                }
                thick = w * (0.25f + 0.13f * (float)at_);
            } else {
                thick *= 1 + 0.16f * (float)fx_sin8[((int)((float)y * 5.0f - s_t * 900)) & 255] / 127;
            }
            const float d = fabsf((float)x - XS - (float)s_sway[y] / 16.0f) - thick;
            if (d < 1) {
                const float edge = d <= 0 ? 1 : 1 - d;
                add_white(acc + y * 3, (int)(255 * edge + 0.5f));
            }
        }
        if (!(k && s_every) && head - tail > 8 && landed) { /* where it lands */
            for (int y = (int)end - 5; y <= (int)end + 5; y++) {
                const float ex = (float)(x - XS) / 13, ey = ((float)y - end) / 5, e = 1 - ex * ex - ey * ey;
                if (y >= y0 && y < y1 && e > 0) {
                    add_white(acc + y * 3, (int)(e * e * (k ? 126 : 140)));
                }
            }
        }
    }
}

/* Put column x together: what stands and moves above the surface. */
static void compose(int x, uint8_t *dst)
{
    uint16_t acc[FX_H * 3];
    const int rows = s_hzi;
    memset(acc, 0, sizeof acc);
    for (int i = 0; i < s_nvis; i++) {
        const char_t *C = s_vis[i];
        if (x >= C->x0 && x < C->x1) {
            put_char(C, x, acc, rows);
        }
    }
    put_curves(x, acc, rows);
    put_liquid(x, acc);
    for (int i = 0; i < s_nseg; i++) {
        put_seg(&s_seg[i], x, acc, rows);
    }
    const int gain = s_veil[x];
    if (gain != 64) {
        for (int i = 0; i < rows * 3; i++) {
            acc[i] = (uint16_t)(acc[i] * gain >> 6);
        }
    }
    if (s_sheet[x]) {
        const rgb_t c = s_wipe.side == 1 ? CYAN : AMBER;
        const int l = s_sheet[x], hot = l > 150 ? l - 150 : 0;
        for (int y = 0; y < rows; y++) {
            const int k = l * s_sheety[y] >> 8, w = hot * s_sheety[y] >> 8;
            acc[y * 3] = (uint16_t)(acc[y * 3] + (k * c.b >> 8) + w);
            acc[y * 3 + 1] = (uint16_t)(acc[y * 3 + 1] + (k * c.g >> 8) + w);
            acc[y * 3 + 2] = (uint16_t)(acc[y * 3 + 2] + (k * c.r >> 8) + w);
        }
    }
    put_streams(x, acc, 0, rows);
    if (s_over[x]) {
        for (int i = 0; i < s_ndot; i++) {
            put_dot(&s_dot[i], x, acc, 0, rows);
        }
    }
    uint8_t col[FX_H * 3];
    for (int y = 0; y < rows; y++) {
        uint8_t *o = col + (FX_H - 1 - y) * 3;
        const uint16_t *a = acc + y * 3;
        o[0] = (uint8_t)(a[0] > 255 ? 255 : a[0]);
        o[1] = (uint8_t)(a[1] > 255 ? 255 : a[1]);
        o[2] = (uint8_t)(a[2] > 255 ? 255 : a[2]);
    }
    memcpy(dst + (FX_H - rows) * 3, col + (FX_H - rows) * 3, (size_t)rows * 3);
    if (!(x & 1) && s_wet) {
        uint16_t *m = s_mir + (x >> 1) * MH;
        for (int y = 0; y + 1 < rows; y += 2) {
            const uint8_t *p = col + (FX_H - 1 - y) * 3, *q = p - 3;
            *m++ = (uint16_t)(((p[2] + q[2]) >> 4) << 11 | ((p[1] + q[1]) >> 3) << 5 | (p[0] + q[0]) >> 4);
        }
    }
}

/* The surface in cell column g of the wave grid: what it mirrors, shifted by the slope of the waves;
 * out[(WD - 1 - dy) * 3]. */
static void water(int g, uint8_t *out)
{
    const int x = g * GP + GP / 2, rows = FX_H - s_hzi;
    const int16_t *h = s_h[1] + (g + 1) * ST + 1;
    /* while somebody brews, the rings are lit from the middle. In idle they are lit from the left */
    const bool centred = s_mode == FX_BREW;
    const int gain = centred ? s_gain[g] : GAIN_IDLE, side = (x < XS ? -1 : 1) * gain;
    uint8_t *o = out + (WD - 1) * 3;
    for (int dy = 0; dy < rows; dy++, o -= 3) {
        const int gz = s_zmap[dy];
        const int sx = h[gz + ST] - h[gz - ST], sz = (h[gz + 1] - h[gz - 1]) * gain;
        int ix = sx * gain >> 9, iz = sz >> 9;
        ix = ix < -255 ? -255 : ix > 255 ? 255 : ix;
        iz = iz < -255 ? -255 : iz > 255 ? 255 : iz;
        const int amb = (fx_sin8[(x * 3 + s_wz[dy] + s_ph1) & 255] + (fx_sin8[(x * 5 - 2 * s_wz[dy] + s_ph2) & 255] >> 1)) *
                        s_aamp[dy] >> 7;
        const int rx = x + (s_soft[ix + 255] * s_kx[dy] >> 11) + amb;
        const int up = dy * 12 / 5 - (s_soft[iz + 255] * s_kz[dy] >> 11); /* rows above the edge */
        int ry = s_hzi - 1 - (up < 1 ? 1 : up);
        int b = s_tint[dy][0], gr = s_tint[dy][1], r = s_tint[dy][2];
        const int f = s_fres[dy];
        if ((unsigned)rx < FX_W && ry >= 0) {
            const int m = s_mir[(rx >> 1) * MH + (ry >> 1)];
            if (m) {
                b += (m & 31) * f >> 5;
                gr += (m >> 5 & 63) * f >> 6;
                r += (m >> 11) * f >> 5;
            }
        }
        if (up < 10) { /* a low band of light along the far edge, mirrored */
            const int v = (up < 0 ? 10 : 10 - up) * f >> 7;
            b += v;
            gr += v * 5 >> 3;
            r += v >> 2;
        }
        int glint = (centred ? side * sx + (s_zs[dy] * sz >> 4) : -sx * gain - sz) * 10 >> 9;
        if (glint > 6) {
            glint -= 6;
            // Roll highlights off gradually before they reach the digits' brightness.
            if (glint > 38) glint = glint > 134 ? 62 : 38 + (glint - 38) / 4;
            b += glint;
            gr += glint * 14 >> 4;
            r += glint * 11 >> 4;
        }
        o[0] = (uint8_t)(b > 255 ? 255 : b);
        o[1] = (uint8_t)(gr > 255 ? 255 : gr);
        o[2] = (uint8_t)(r > 255 ? 255 : r);
    }
}

typedef struct {
    int g[2];
    uint32_t c[2][WD * 3 / 4];
} wet_t;

static const uint32_t *wet_cell(wet_t *k, int g)
{
    g = g < 0 ? 0 : g >= GW ? GW - 1 : g;
    if (k->g[g & 1] != g) {
        water(g, (uint8_t *)k->c[g & 1]);
        k->g[g & 1] = g;
    }
    return k->c[g & 1];
}

/* the surface in pixel column x: between two cell columns a mix of both; out[(WD - 1 - dy) * 3] */
static void wet(wet_t *k, int x, uint32_t *out)
{
    const int g = x / GP, at_ = x % GP;
    const uint32_t *a = wet_cell(k, g);
    if (at_ == GP / 2) {
        memcpy(out, a, WD * 3);
        return;
    }
    const uint32_t *b = wet_cell(k, at_ < GP / 2 ? g - 1 : g + 1);
    for (int i = 0; i < WD * 3 / 4; i++) {
        const uint32_t half = (a[i] & b[i]) + (((a[i] ^ b[i]) & 0xFEFEFEFEu) >> 1);
        out[i] = (a[i] & half) + (((a[i] ^ half) & 0xFEFEFEFEu) >> 1);
    }
}

void fx_work(int pass, int part, int parts, uint8_t *fb)
{
    if (pass == 0) {
        if (s_wet) {
            step(part, parts);
        }
        return;
    }
    const int x0 = FX_W * part / parts, x1 = FX_W * (part + 1) / parts;
    if (pass == 1) {
        uint8_t *dirty = s_dirty[fx_target_index()];
        for (int x = x0; x < x1; x++) {
            if (dirty[x]) {
                dirty[x] = 0;
                compose(x, fx_column(fb, x));
            }
        }
        return;
    }
    if (!s_wet) {
        return;
    }
    const int rows = FX_H - s_hzi;
    wet_t k;
    k.g[0] = k.g[1] = -1;
    memset(k.c, 0, sizeof k.c);
    for (int x = x0; x < x1; x++) {
        uint32_t w[WD * 3 / 4];
        uint8_t *b = (uint8_t *)w;
        wet(&k, x, w);
        if (s_over[x]) { /* drops in front of the surface */
            uint16_t acc[FX_H * 3];
            for (int y = s_hzi; y < FX_H; y++) {
                for (int c = 0; c < 3; c++) {
                    acc[y * 3 + c] = b[(WD - 1 - (y - s_hzi)) * 3 + c];
                }
            }
            put_streams(x, acc, s_hzi, FX_H);
            for (int i = 0; i < s_ndot; i++) {
                put_dot(&s_dot[i], x, acc, s_hzi, FX_H);
            }
            for (int y = s_hzi; y < FX_H; y++) {
                for (int c = 0; c < 3; c++) {
                    const int v = acc[y * 3 + c];
                    b[(WD - 1 - (y - s_hzi)) * 3 + c] = (uint8_t)(v > 255 ? 255 : v);
                }
            }
        }
        memcpy(fx_column(fb, x), b + (WD - rows) * 3, (size_t)rows * 3);
    }
}

#ifdef CONFIG_FLOAT_NFC
// The following frame must redraw pixels replaced by the reader overlay.
void fx_reader_dirty(void) {
    memset(s_dirty[fx_target_index()],1,FX_W);
}
#endif
