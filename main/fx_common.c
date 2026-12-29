/* SPDX-License-Identifier: Apache-2.0 */
#include "fx.h"
#include <math.h>
#include <string.h>

bool neon_init(const fx_alloc_t *a);
void neon_update(const fx_input_t *in, bool enter);

int8_t fx_sin8[256];

uint32_t fx_rand(void)
{
    static uint32_t s = 0x2F6E2B1u;
    s ^= s << 13;
    s ^= s >> 17;
    s ^= s << 5;
    return s;
}

/* Both frame buffers persist between frames. Clearing touches only visible pixels. */
static uint8_t *s_fb[2];
static bool s_black[2];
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
        s_black[s_target] = false;
    }
}

int fx_target_index(void)
{
    return s_target;
}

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

bool fx_init(const fx_alloc_t *a)
{
    for (int i = 0; i < 256; i++) {
        fx_sin8[i] = (int8_t)lrintf(127.0f * sinf((float)i * (6.2831853f / 256.0f)));
    }
    build_glyphs();
    return neon_init(a);
}

static bool entering = true;

void fx_update(const fx_input_t *in)
{
    s_black[s_target] = false;
    neon_update(in, entering);
    entering = false;
}

void fx_black(uint8_t *fb)
{
    fx_target(fb);
    if (!s_black[s_target]) {
        for (int x = 0; x < FX_W; ++x) {
            memset(fx_column(fb, x), 0, FX_H * 3);
        }
        s_black[s_target] = true;
    }
    entering = true;
}
