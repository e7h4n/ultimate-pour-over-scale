// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "painting.h"
_Static_assert(H % 8 == 0 && H / 8 < 32, "coverage mask must fit a word with a spare top bit");
_Static_assert(W % 16 == 0, "workers process whole 16-column strips");
// Time is measured from full black to the finished painting, in milliseconds.
// Reverse the timeline to retire each subject before its mist and caption.
typedef struct {
    const Layer *layer;
    int shift;
    int extra;
    int tick;
} Pose;
typedef struct {
    Pose pos[LIMIT];
    int count;
} Picture;
static inline int ease256(int t, int duration)
{
    if (t <= 0) {
        return 0;
    }
    if (t >= duration) {
        return 256;
    }
    int q = (t * 256) / duration;
    return (q * q * (768 - 2 * q) + 32768) >> 16;
}

static inline uint32_t dim(uint32_t p, unsigned gain)
{
    const uint32_t mask = 0x00ff00ff;
    uint32_t a = (((p & mask) * gain + 0x00800080) >> 8) & mask;
    uint32_t b = ((((p >> 8) & mask) * gain + 0x00800080) & 0xff00ff00);
    return a | b;
}

static inline uint32_t lerp(uint32_t a, uint32_t b, unsigned w)
{
    const uint32_t mask = 0x00ff00ff;
    uint32_t lo = (a & mask) * (256 - w) + (b & mask) * w + 0x00800080;
    uint32_t hi = ((a >> 8) & mask) * (256 - w) + ((b >> 8) & mask) * w + 0x00800080;
    return ((lo >> 8) & mask) | (hi & 0xff00ff00);
}

static void position(Picture *p, const Scene *scene, int tick)
{
    p->count = 0;
    for (int i = 0; i < scene->count; i++) {
        const Layer *l = &scene->layer[i];
        int elapsed = tick - l->cue;
        if (elapsed <= 0) {
            continue;
        }
        int mist = l->kind == MIST;
        // Slight relative travel as the vapor unfolds and the subjects settle.
        int travel = l->kind == TITLE ? 0 : mist ? 24 : l->kind == FLOWER ? -16 : -10;
        int shift = (256 - ease256(elapsed, mist ? 1370 : 710)) * travel;
        p->pos[p->count++] = (Pose){l, shift >> 8, shift & 255, elapsed};
    }
}

static inline __attribute__((always_inline)) void composite(uint32_t *dst, const uint32_t *src, int from,
                                                            int to, unsigned gain, unsigned frac, bool base)
{
    for (int j = from; j < to; j++) {
        uint32_t s = src[j];
        if (frac) {
            s = lerp(s, src[H + j], frac);
        }
        if (gain < 256) {
            s = dim(s, gain);
        }
        unsigned a = s >> 24;
        if (base || a == 255 || !dst[j]) {
            dst[j] = s;
        } else if (a) {
            dst[j] = s + dim(dst[j], 256 - a - (a >> 7));
        }
    }
}

static inline void store24(uint8_t *d, const uint32_t *c)
{
    // Four premultiplied BGRA pixels become three aligned words on the RGB888 bus.
    for (int j = 0; j < H; j += 4, d += 12, c += 4) {
        uint32_t w[3] = {(c[0] & 0xffffff) | (c[1] << 24), ((c[1] >> 8) & 65535) | (c[2] << 16),
                         ((c[2] >> 16) & 255) | (c[3] << 8)};
        memcpy(__builtin_assume_aligned(d, 4), w, 12);
    }
}

static void render(const Picture *p, uint8_t *fb, int first, int step)
{
    uint32_t column[H];
    // Each worker owns whole cache lines, and consecutive columns reuse the same
    // source data during subpixel motion.
    for (int row = first * 16; row < W; row += step * 16) {
        for (int x = row; x < row + 16; x++) {
            uint8_t *d = P4_LINK_PIXEL(fb, 0, x);
            uint32_t filled = 0;
            for (int i = 0; i < p->count; i++) {
                const Pose *s = &p->pos[i];
                const Layer *l = s->layer;
                int u = x - l->x0 + s->shift;
                if ((unsigned)u >= (unsigned)l->w || (s->extra && u == l->w - 1)) {
                    continue;
                }
                unsigned gain = l->kind == TITLE  ? ease256(s->tick - u / 3, 484)
                                : l->kind == MIST ? ease256(s->tick - u * 690 / l->w, 648)
                                                  : ease256(s->tick - u * 163 / l->w, 540);
                if (!gain) {
                    continue;
                }
                const uint32_t *src = l->rgba + u * H;
                uint32_t mask = l->blocks[u].ink;
                if (s->extra) {
                    mask |= l->blocks[u + 1].ink;
                }
                if (!mask) {
                    continue;
                }
                if (!filled) {
                    memset(column, 0, sizeof column);
                }
                uint32_t behind = filled;
                filled |= mask;
                while (mask) {
                    int k = __builtin_ctz(mask);
                    int n = k + __builtin_ctz(~(mask >> k));
                    uint32_t span = mask & ((1u << n) - 1);
                    mask ^= span;
                    bool base = !(span & behind);
                    if (s->extra) {
                        if (base) {
                            composite(column, src, k * 8, n * 8, gain, s->extra, true);
                        } else {
                            composite(column, src, k * 8, n * 8, gain, s->extra, false);
                        }
                    } else if (gain == 256 && (base || !(span & ~l->blocks[u].opaque))) {
                        memcpy(column + k * 8, src + k * 8, (n - k) * 32);
                    } else if (base) {
                        composite(column, src, k * 8, n * 8, gain, 0, true);
                    } else if (gain == 256) {
                        composite(column, src, k * 8, n * 8, 256, 0, false);
                    } else {
                        composite(column, src, k * 8, n * 8, gain, 0, false);
                    }
                }
            }
            if (!filled) {
                memset(d, 0, ROW);
            } else {
                store24(d, column);
            }
        }
    }
}
