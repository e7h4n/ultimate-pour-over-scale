// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdint.h>
#include <string.h>
#include <stdbool.h>
enum {
    W = 960,
    H = 192,
    ROW = H * 3,
    COUNT = 12,
    TITLE_W = 208,
    LIMIT = 6,
    MAX_WIRE = 720896,
    MAX_SCENE = 1900000,
    ENTER = 1640,
    EXIT = 1140,
    REST = 5800
};
enum { TITLE, MIST, FRUIT, FLOWER };
typedef struct {
    uint32_t ink, opaque;
} Coverage;
typedef struct {
    int32_t x0, w, kind, cue;
    const uint32_t *rgba;
    Coverage *blocks;
} Layer;
typedef struct {
    int count;
    Layer layer[LIMIT];
    Coverage spans[MAX_SCENE / (4 * H)];
} Scene;
static inline bool bind_scene(Scene *s, const uint8_t *mem, size_t len)
{
    if (len < 4 || (len & 3)) {
        return false;
    }
    uint32_t n;
    memcpy(&n, mem, 4);
    len -= 4;
    mem += 4;
    if (n < 3 || n > LIMIT) {
        return false;
    }
    s->count = n;
    size_t index = 0;
    for (int i = 0; i < (int)n; i++) {
        if (len < 16) {
            return false;
        }
        int32_t f[4];
        memcpy(f, mem, 16);
        len -= 16;
        mem += 16;
        int x = f[0], w = f[1], k = f[2], cue = f[3];
        if (w <= 0 || w > W || x < 0 || x > W - w || cue < 0 || cue > 1050 || k < 0 || k > FLOWER ||
            (i == 0   ? (k != TITLE || x != 0 || w != TITLE_W)
             : i == 1 ? (k != MIST || x < TITLE_W)
                      : (k < FRUIT || x < TITLE_W))) {
            return false;
        }
        size_t bytes = w * H * 4;
        if (bytes > len) {
            return false;
        }
        const uint32_t *pixels = (const uint32_t *)mem;
        if (index + w > sizeof s->spans / sizeof *s->spans) {
            return false;
        }
        s->layer[i] = (Layer){x, w, k, cue, pixels, s->spans + index};
        for (int u = 0; u < w; u++) {
            Coverage bits = {0, 0};
            for (int t = 0; t < H / 8; t++, pixels += 8) {
                uint32_t v = 0, a = ~0u;
                for (int j = 0; j < 8; j++) {
                    v |= pixels[j];
                    a &= pixels[j];
                }
                if (v) {
                    bits.ink |= 1u << t;
                }
                if (a >= 0xff000000) {
                    bits.opaque |= 1u << t;
                }
            }
            s->spans[index++] = bits;
        }
        mem += bytes;
        len -= bytes;
    }
    return !len;
}
