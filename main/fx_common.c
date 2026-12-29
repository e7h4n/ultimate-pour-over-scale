/* SPDX-License-Identifier: Apache-2.0 */
#include "fx.h"
#include "flow.h"
#include <math.h>
#include <string.h>

bool neon_init(const fx_alloc_t *a);
void neon_update(const fx_input_t *in, bool enter);
int neon_passes(void);
void neon_work(int pass, int part, int parts, uint8_t *fb);

int8_t fx_sin8[256];

uint32_t fx_rand(void)
{
    static uint32_t s = 0x2F6E2B1u;
    s ^= s << 13;
    s ^= s >> 17;
    s ^= s << 5;
    return s;
}

/* ---- which columns of the two frame buffers are black already ---- */
static uint8_t *s_fb[2];
static uint8_t s_black[2][FX_W];
static int s_target;

void fx_target(uint8_t *fb)
{
    if (s_fb[0] == fb) {
        s_target = 0;
    } else if (s_fb[1] == fb) {
        s_target = 1;
    } else { /* a buffer not seen before: nothing is known about it */
        s_target = s_fb[0] ? 1 : 0;
        s_fb[s_target] = fb;
        memset(s_black[s_target], 0, FX_W);
    }
}

int fx_target_index(void)
{
    return s_target;
}

bool fx_column_black(uint8_t *fb, int x)
{
    uint8_t *b = &s_black[s_target][x];
    if (!*b) {
        memset(fx_column(fb, x), 0, FX_H * 3);
        *b = 1;
    }
    return true;
}

void fx_column_used(uint8_t *fb, int x)
{
    (void)fb;
    s_black[s_target][x] = 0;
}

#ifndef ESP_PLATFORM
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

#endif
/* ---- figures made of strokes: x 0 ... 0.6 to the right, y 0 (base line) ... 1 upwards ---- */
typedef struct {
    float x0, y0, x1, y1;
} seg_t;
#define MAX_SEGS 60
static const char s_chars[FX_GLYPHS + 1] = "0123456789.:gs/%-TDSEYwcb";
#ifdef ESP_PLATFORM
#include "esp_attr.h"
static EXT_RAM_BSS_ATTR seg_t s_seg[FX_GLYPHS][MAX_SEGS];
#else
static seg_t s_seg[FX_GLYPHS][MAX_SEGS];
#endif
static uint8_t s_nseg[FX_GLYPHS];
static int s_cur;
static float s_px, s_py;
static bool s_pen;

static void up(void)
{
    s_pen = false;
}

static void to(float x, float y)
{
    if (s_pen && s_nseg[s_cur] < MAX_SEGS) {
        s_seg[s_cur][s_nseg[s_cur]++] = (seg_t){s_px, s_py, x, y};
    }
    s_px = x;
    s_py = y;
    s_pen = true;
}

static void arc(float cx, float cy, float rx, float ry, float a0, float a1)
{
    const int n = (int)(fabsf(a1 - a0) / 15.0f + 0.5f);
    for (int i = 0; i <= n; i++) {
        const float a = (a0 + (a1 - a0) * (float)i / (float)n) * 0.01745329f;
        to(cx + rx * cosf(a), cy + ry * sinf(a));
    }
}

static void bend(float cx, float cy, float x1, float y1)
{
    const float x0 = s_px, y0 = s_py;
    for (int i = 1; i <= 8; i++) {
        const float t = (float)i / 8.0f, u = 1 - t;
        to(u * u * x0 + 2 * u * t * cx + t * t * x1, u * u * y0 + 2 * u * t * cy + t * t * y1);
    }
}

/* The figures 0 ... 9 are drawn as a hand would write them. */
static void build_glyphs(void)
{
    for (s_cur = 0; s_cur < FX_GLYPHS; s_cur++) {
        up();
        switch (s_chars[s_cur]) {
        case '0': arc(0.30f, 0.50f, 0.25f, 0.50f, 0, 360); break;
        case '1': to(0.10f, 0.76f); to(0.33f, 1.0f); to(0.33f, 0.0f); break;
        case '2': arc(0.30f, 0.72f, 0.26f, 0.28f, 165, -40); to(0.04f, 0.0f); to(0.58f, 0.0f); break;
        case '3': arc(0.29f, 0.745f, 0.24f, 0.255f, 150, -90); arc(0.29f, 0.245f, 0.265f, 0.245f, 90, -150); break;
        case '4': to(0.45f, 1.0f); to(0.03f, 0.30f); to(0.60f, 0.30f); up(); to(0.45f, 1.0f); to(0.45f, 0.0f); break;
        case '5': to(0.53f, 1.0f); to(0.13f, 1.0f); to(0.09f, 0.56f); arc(0.28f, 0.32f, 0.29f, 0.32f, 132, -150); break;
        case '6': to(0.50f, 1.0f); bend(0.08f, 0.86f, 0.04f, 0.32f); arc(0.30f, 0.30f, 0.26f, 0.30f, 180, -180); break;
        case '7': to(0.03f, 1.0f); to(0.57f, 1.0f); to(0.22f, 0.0f); break;
        case '8': arc(0.30f, 0.76f, 0.225f, 0.24f, -90, -450); arc(0.30f, 0.27f, 0.265f, 0.27f, 90, -270); break;
        case '9': arc(0.30f, 0.70f, 0.26f, 0.30f, 0, -360); to(0.56f, 0.68f); bend(0.52f, 0.14f, 0.10f, 0.0f); break;
        case '.': to(0.10f, 0.03f); to(0.10f, 0.035f); break;
        case ':': to(0.10f, 0.16f); to(0.10f, 0.165f); up(); to(0.10f, 0.60f); to(0.10f, 0.605f); break;
        case 'g': arc(0.27f, 0.33f, 0.24f, 0.29f, 0, 360); up(); to(0.51f, 0.62f); to(0.51f, -0.08f);
                  arc(0.27f, -0.08f, 0.24f, 0.20f, 0, -150); break;
        case 's': arc(0.27f, 0.465f, 0.20f, 0.155f, 35, 270); arc(0.27f, 0.155f, 0.21f, 0.155f, 90, -145); break;
        case '/': to(0.04f, -0.06f); to(0.42f, 1.0f); break;
        case '%': arc(0.14f, 0.80f, 0.12f, 0.18f, 0, 360); up(); to(0.06f, 0.0f); to(0.54f, 1.0f); up();
                  arc(0.46f, 0.20f, 0.12f, 0.18f, 0, 360); break;
        case '-': to(0.08f, 0.42f); to(0.46f, 0.42f); break;
        case 'T': to(0.02f, 1.0f); to(0.58f, 1.0f); up(); to(0.30f, 1.0f); to(0.30f, 0.0f); break;
        case 'D': to(0.06f, 0.0f); to(0.06f, 1.0f); to(0.22f, 1.0f); arc(0.22f, 0.50f, 0.34f, 0.50f, 90, -90);
                  to(0.06f, 0.0f); break;
        case 'S': arc(0.30f, 0.745f, 0.23f, 0.255f, 30, 270); arc(0.30f, 0.245f, 0.25f, 0.245f, 90, -150); break;
        case 'E': to(0.54f, 1.0f); to(0.08f, 1.0f); to(0.08f, 0.0f); to(0.54f, 0.0f); up(); to(0.08f, 0.52f);
                  to(0.44f, 0.52f); break;
        case 'Y': to(0.02f, 1.0f); to(0.30f, 0.48f); to(0.58f, 1.0f); up(); to(0.30f, 0.48f); to(0.30f, 0.0f); break;
        /* pictures instead of words: water, the server (what came out), ground coffee */
        case 'w': to(0.30f, 1.0f); bend(0.07f, 0.62f, 0.05f, 0.30f); arc(0.30f, 0.30f, 0.25f, 0.30f, 180, 360);
                  bend(0.53f, 0.62f, 0.30f, 1.0f); break;
        case 'c': /* a cup with its handle */
            to(0.02f, 0.80f); to(0.02f, 0.30f); arc(0.22f, 0.30f, 0.20f, 0.26f, 180, 360); to(0.42f, 0.80f);
            to(0.02f, 0.80f); up(); arc(0.42f, 0.50f, 0.16f, 0.17f, 75, -75); break;
        case 'b': /* a coffee bean, leaning, with its crease */
            for (int i = 0; i <= 24; i++) {
                const float a = (float)i * 0.2617994f, u = 0.44f * cosf(a), v = 0.25f * sinf(a);
                to(0.30f + 0.5f * u - 0.8660f * v, 0.46f + 0.8660f * u + 0.5f * v);
            }
            up();
            for (int i = 0; i <= 12; i++) {
                const float u = 0.40f * ((float)i / 6.0f - 1.0f), v = 0.07f * sinf((float)i * 0.5235988f);
                to(0.30f + 0.5f * u - 0.8660f * v, 0.46f + 0.8660f * u + 0.5f * v);
            }
            break;
        }
    }
}

int fx_glyph(char c)
{
    for (int i = 0; i < FX_GLYPHS; i++) {
        if (s_chars[i] == c) {
            return i;
        }
    }
    return -1;
}

float fx_advance(int g)
{
    if (g < 0) {
        return 0.74f;
    }
    switch (s_chars[g]) {
    case '.':
    case ':': return 0.36f;
    case '/': return 0.56f;
    case 's': return 0.66f;
    default: return 0.74f;
    }
}

static float seg_dist2(const seg_t *s, float x, float y)
{
    const float dx = s->x1 - s->x0, dy = s->y1 - s->y0;
    const float l2 = dx * dx + dy * dy;
    float t = l2 > 0 ? ((x - s->x0) * dx + (y - s->y0) * dy) / l2 : 0;
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    const float ex = x - (s->x0 + t * dx), ey = y - (s->y0 + t * dy);
    return ex * ex + ey * ey;
}

bool fx_sprite(int g, float S, int margin, fx_sprite_t *out, void *(*alloc)(size_t))
{
    out->w = (int)(0.6f * S) + 2 * margin + 1;
    out->h = (int)(1.30f * S) + 2 * margin + 1;
    out->ox = margin;
    out->oy = margin + (int)S;
    out->d = alloc((size_t)out->w * out->h);
    if (!out->d) {
        return false;
    }
    for (int x = 0; x < out->w; x++) {
        const float gx = (float)(x - out->ox) / S;
        for (int y = 0; y < out->h; y++) {
            const float gy = (float)(out->oy - y) / S;
            float best = 1e9f;
            for (int i = 0; i < s_nseg[g]; i++) {
                const float d2 = seg_dist2(&s_seg[g][i], gx, gy);
                best = d2 < best ? d2 : best;
            }
            const float d = sqrtf(best) * S * 8.0f;
            out->d[x * out->h + y] = d > 255 ? 255 : (uint8_t)d;
        }
    }
    return true;
}

static float seg_len(const seg_t *s)
{
    return sqrtf((s->x1 - s->x0) * (s->x1 - s->x0) + (s->y1 - s->y0) * (s->y1 - s->y0));
}

void fx_stroke_points(int g, int n, float *xy)
{
    float total = 0;
    for (int i = 0; i < s_nseg[g]; i++) {
        total += seg_len(&s_seg[g][i]);
    }
    int k = 0;
    float done = 0; /* length of the strokes before segment i */
    for (int i = 0; i < s_nseg[g] && k < n; i++) {
        const seg_t *s = &s_seg[g][i];
        const float len = seg_len(s);
        while (k < n) {
            const float at = ((float)k + 0.5f) * total / (float)n; /* point k sits here along the strokes */
            if (at > done + len && i < s_nseg[g] - 1) {
                break;
            }
            float f = len > 0 ? (at - done) / len : 0;
            f = f < 0 ? 0 : f > 1 ? 1 : f;
            xy[2 * k] = s->x0 + f * (s->x1 - s->x0);
            xy[2 * k + 1] = s->y0 + f * (s->y1 - s->y0);
            k++;
        }
        done += len;
    }
    for (; k < n; k++) { /* a figure without strokes: keep the table defined anyway */
        xy[2 * k] = 0.3f;
        xy[2 * k + 1] = 0.5f;
    }
}

/* ---- the look ---- */
static const char *const s_names[FX_COUNT] = {"neon"};

const char *fx_name(int fx)
{
    return fx >= 0 && fx < FX_COUNT ? s_names[fx] : "?";
}

static uint8_t *s_shared;

uint8_t *fx_shared(void)
{
    return s_shared;
}

bool fx_init(const fx_alloc_t *a)
{
    for (int i = 0; i < 256; i++) {
        fx_sin8[i] = (int8_t)lrintf(127.0f * sinf((float)i * (6.2831853f / 256.0f)));
    }
    build_glyphs();
    s_shared = a->fast(FX_SHARED_BYTES);
    return s_shared && neon_init(a);
}

static int s_shown = -1; /* the effect that drew the last picture */

void fx_update(int fx, const fx_input_t *in)
{
    const bool enter = fx != s_shown; /* something else had the frame buffers and the shared memory meanwhile */
    s_shown = fx;
    neon_update(in, enter);
}

void fx_black(uint8_t *fb)
{
    fx_target(fb);
    for (int x = 0; x < FX_W; x++) {
        fx_column_black(fb, x);
    }
    s_shown = -1;
}

int fx_passes(int fx)
{
    (void)fx;
    return neon_passes();
}

void fx_work(int fx, int pass, int part, int parts, uint8_t *fb)
{
    (void)fx;
    neon_work(pass, part, parts, fb);
}
