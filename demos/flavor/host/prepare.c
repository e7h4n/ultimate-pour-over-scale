// SPDX-License-Identifier: Apache-2.0
// The original BGRA8888 P4FA textures are straight alpha. Resample premultiplied
// values to keep transparent color out of the black space and fading edges.
#include <assert.h>
#ifdef NDEBUG
#error The host tools require checked I/O and assertions.
#endif
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <zlib.h>
#include "painting.h"
typedef struct {
    char name[24];
    int w, h, role;
    uint8_t *record;
} Sprite;
static Sprite asset[40];
static int na;
_Alignas(4) static uint8_t data[MAX_SCENE], packed[MAX_SCENE], saved[TITLE_W * ROW];
static size_t used;
static FILE *out;
static void get(FILE *f, void *p, size_t n)
{
    assert(fread(p, 1, n, f) == n);
}

static void append(const void *p, size_t n)
{
    assert(n + used <= sizeof data);
    memcpy(data + used, p, n);
    used += n;
}

static uint32_t *new_layer(int x, int w, int kind, int cue)
{
    data[0]++;
    int fields[4] = {x, w, kind, cue};
    append(fields, sizeof fields);
    uint32_t *layer = (uint32_t *)(data + used);
    used += w * H * 4;
    assert(used <= sizeof data);
    memset(layer, 0, w * H * 4);
    return layer;
}

static void load(void)
{
    FILE *f = fopen("../assets/palette.pak", "rb");
    assert(f);
    for (;;) {
        char name[24];
        size_t n = fread(name, 1, 24, f);
        if (n == 0) {
            assert(feof(f));
            break;
        }
        assert(n == 24 && na < 40);
        uint32_t info[3];
        get(f, info, 12);
        assert(info[0] < sizeof packed && info[1] >= 16 && info[1] <= 518416);
        get(f, packed, info[0]);
        unsigned long len = info[1];
        uint8_t *p = malloc(len);
        assert(p);
        assert(uncompress(p, &len, packed, info[0]) == Z_OK && len == info[1] && crc32(0, p, len) == info[2]);
        assert(memcmp(p, "P4FA\1\1", 6) == 0);
        Sprite *s = asset + na++;
        memcpy(s->name, name, 24);
        s->name[23] = 0;
        s->w = p[8] + 256 * p[9];
        s->h = p[10] + 256 * p[11];
        s->role = p[6];
        assert(s->role <= 3 && s->w >= 4 && s->w <= 480 && s->h >= 4 && s->h <= 270 &&
               len == 16u + s->w * s->h * 4);
        s->record = p;
    }
    assert(na == 27);
    fclose(f);
}

static Sprite *find(const char *name)
{
    for (int i = 0; i < na; i++) {
        if (!strcmp(name, asset[i].name)) {
            return &asset[i];
        }
    }
    abort();
}

static double ease(double a, double b, double x)
{
    if (x <= a) {
        return 0;
    }
    if (x >= b) {
        return 1;
    }
    x = (x - a) / (b - a);
    return x * x * (3 - 2 * x);
}

static unsigned code(double v)
{
    return v < .5 ? 0 : v > 254.5 ? 255 : (unsigned)(v + .5);
}

static uint32_t color(const double *p, double g)
{
    unsigned b = code(p[0] * g), v = code(p[1] * g), r = code(p[2] * g), a = code(p[3] * g);
    return a ? b | (v << 8) | (r << 16) | (a << 24) : 0;
}
// A coverage-weighted filter suppresses isolated pinpoints without softening the solid fruit.
typedef double V4[4];
static V4 field[270][480];
static void filter(Sprite *s, int mist)
{
    const int weight[7] = {1, 6, 15, 20, 15, 6, 1};
    for (int y = 0; y < s->h; y++) {
        for (int x = 0; x < s->w; x++) {
            double *o = field[y][x];
            memset(o, 0, sizeof(V4));
            const uint8_t *c = s->record + 16 + (y * s->w + x) * 4;
            double local = 0;
            int r = mist ? 3 : 2;
            for (int j = -r; j <= r; j++) {
                for (int i = -r; i <= r; i++) {
                    if ((unsigned)(x + i) >= (unsigned)s->w || (unsigned)(y + j) >= (unsigned)s->h) {
                        continue;
                    }
                    const uint8_t *p = c + 4 * (j * s->w + i);
                    double a = p[3] / 255.0;
                    if (mist) {
                        double k = a * weight[j + 3] * weight[i + 3] / 4096.0;
                        for (int ch = 0; ch < 3; ch++) {
                            o[ch] += p[ch] * k;
                        }
                        o[3] += 255 * k;
                        local += k * (.25 * p[0] + .5 * p[1] + .25 * p[2]);
                    } else {
                        local += a / 25;
                    }
                }
            }
            if (mist) {
                double t = ease(3, 29, local);
                double detail = .63 * ease(10, 66, local);
                for (int ch = 0; ch < 4; ch++) {
                    double native = ch == 3 ? c[3] : c[ch] * (c[3] / 255.0);
                    o[ch] = (o[ch] + (native - o[ch]) * detail) * t;
                }
            } else {
                double a = c[3] * ease(.075, .34, local) / 255.0;
                for (int ch = 0; ch < 3; ch++) {
                    o[ch] = c[ch] * a;
                }
                o[3] = 255 * a;
            }
        }
    }
}

static void sample(Sprite *s, double x, double y, double *p)
{
    memset(p, 0, sizeof(V4));
    if (x < 0 || y < 0 || x >= s->w - 1 || y >= s->h - 1) {
        return;
    }
    int i = floor(x), j = floor(y);
    x -= i;
    y -= j;
    for (int k = 0; k < 4; k++) {
        p[k] = (1 - y) * ((1 - x) * field[j][i][k] + x * field[j][i + 1][k]) +
               y * ((1 - x) * field[j + 1][i][k] + x * field[j + 1][i + 1][k]);
    }
}

static void mist(const char *name)
{
    Sprite *s = find(name);
    assert(s->role <= 1);
    filter(s, 1);
    int l = 218, w = 742;
    uint32_t *p = new_layer(l, w, MIST, 105);
    double opacity = s->role == 0 ? .67 : .82;
    for (int i = 0; i < w; i++) {
        for (int y = 0; y < H; y++) {
            double u = (i + .5) / w, v = (y + .5) / H;
            double feather = ease(0, .24, u) * ease(0, .135, 1 - u) * ease(0, .14, v) * ease(0, .14, 1 - v);
            V4 pixel;
            sample(s, u * (s->w - 1), (.05 + .90 * v) * (s->h - 1), pixel);
            p[i * H + H - 1 - y] = color(pixel, opacity * feather);
        }
    }
}
// Each recipe supplies center x/y, height, angle in degrees and entrance cue in ms.
static void body(const char *name, int cx, int cy, int height, int angle, int cue)
{
    Sprite *s = find(name);
    assert(s->role >= 2);
    filter(s, 0);
    double sc = s->h / (double)height, rad = angle * 3.141592653589793 / 180;
    double co = cos(rad), si = sin(rad);
    int half = ceil(.5 * (s->w * fabs(co) + s->h * fabs(si)) / sc) + 1;
    int left = cx - half < TITLE_W ? TITLE_W : cx - half, right = cx + half > W ? W : cx + half;
    uint32_t *p = new_layer(left, right - left, s->role == 2 ? FRUIT : FLOWER, cue);
    for (int x = left; x < right; x++) {
        for (int y = 0; y < H; y++) {
            double dx = x + .5 - cx, dy = y + .5 - cy;
            V4 pix;
            sample(s, (dx * co - dy * si) * sc + (s->w - 1) * .5, (dx * si + dy * co) * sc + (s->h - 1) * .5,
                   pix);
            p[(x - left) * H + H - 1 - y] = color(pix, ease(TITLE_W, TITLE_W + 40, x) * ease(0, 27, W - x));
        }
    }
}

static void title(gzFile f)
{
    assert(gzread(f, saved, sizeof saved) == sizeof saved);
    uint32_t *dst = new_layer(0, TITLE_W, TITLE, 0);
    for (int q = 0; q < TITLE_W * H; q++) {
        uint8_t *s = saved + q * 3;
        uint32_t rgb = s[0] | s[1] << 8 | s[2] << 16;
        dst[q] = rgb ? rgb | 0xff000000 : 0;
    }
}

static void save(int i)
{
    Scene scene;
    assert(bind_scene(&scene, data, used));
    unsigned long n = sizeof packed;
    assert(compress2(packed, &n, data, used, 6) == Z_OK && n < MAX_WIRE);
    uint32_t h[4] = {i, n, used, crc32(0, data, used)};
    assert(fwrite(h, 1, 16, out) == 16 && fwrite(packed, 1, n, out) == n);
    printf("scene %d: %zu -> %lu bytes, %d layers\n", i, used, n, scene.count);
}

int main(void)
{
    load();
    gzFile f = gzopen("../assets/titles.bgr.gz", "rb");
    assert(f);
    out = fopen("layers.dat", "wb");
    assert(out);
    for (int i = 0; i < COUNT; i++) {
        used = 4;
        memset(data, 0, 4);
        title(f);
        switch (i) {
        case 0:
            mist("tea");
            body("mandarin", 462, 99, 237, -5, 370);
            body("peach", 758, 101, 239, 7, 640);
            body("jasmine", 611, 93, 207, -4, 886);
            break;
        case 1:
            mist("honey");
            body("bergamot", 464, 98, 239, -5, 370);
            body("peach", 757, 101, 239, 7, 640);
            body("jasmine", 611, 93, 207, -4, 886);
            break;
        case 2:
            mist("honey");
            body("kumquat", 518, 98, 234, -5, 397);
            body("peach", 702, 97, 236, 6, 913);
            break;
        case 3:
            mist("tea");
            body("lychee", 513, 100, 232, -5, 397);
            body("mango", 710, 95, 237, 6, 913);
            break;
        case 4:
            mist("coffee_aroma");
            body("watermelon", 462, 98, 238, -5, 370);
            body("berries", 763, 100, 235, 7, 640);
            body("blossom", 620, 93, 207, -4, 886);
            break;
        case 5:
            mist("coffee_aroma");
            body("marmalade", 476, 99, 237, -7, 370);
            body("strawberry", 761, 96, 235, 8, 640);
            body("chocolate", 622, 100, 239, -4, 886);
            break;
        case 6:
            mist("coffee_aroma");
            body("strawberry", 417, 100, 223, -6, 311);
            body("mandarin", 802, 96, 230, 7, 665);
            body("peach", 668, 102, 232, -4, 467);
            body("rose", 536, 92, 210, 4, 911);
            break;
        case 7:
            mist("coffee_aroma");
            body("chocolate", 460, 98, 237, -7, 370);
            body("apple", 770, 96, 232, 8, 640);
            body("hazelnut", 616, 100, 240, -4, 886);
            break;
        case 8:
            mist("coffee_aroma");
            body("chocolate", 455, 98, 237, -7, 370);
            body("toffee", 772, 96, 232, 8, 640);
            body("nuts", 610, 100, 240, -4, 886);
            break;
        case 9:
            mist("tea");
            body("mandarin", 520, 99, 232, -4, 370);
            body("chrysanthemum", 704, 93, 206, 3, 910);
            break;
        case 10:
            mist("tea");
            body("mandarin", 462, 99, 237, -5, 370);
            body("apricot", 756, 100, 236, 7, 640);
            body("lily", 612, 92, 218, -4, 886);
            break;
        case 11:
            mist("fruit_wine");
            body("plum", 514, 98, 234, -5, 397);
            body("guava", 710, 97, 236, 6, 913);
            break;
        }
        save(i);
    }
    assert(gzgetc(f) == -1 && gzeof(f));
    assert(gzclose(f) == Z_OK);
    for (int i = 0; i < na; ++i) {
        free(asset[i].record);
    }
    return fclose(out);
}
