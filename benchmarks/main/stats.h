// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdint.h>

#ifdef FLOAT_HALF_RATE
enum { TARGET_STRIDE = 2, BUDGET_US = 31000 };
#else
enum { TARGET_STRIDE = 1, BUDGET_US = 14500 };
#endif
enum { HIST = 501, BIN = 100 };
typedef struct {
    unsigned frames, missed, max_draw, max_ready, slow, worst_stride;
    uint16_t draw[HIST], ready[HIST];
} stats_t;

static unsigned bucket(unsigned us)
{
    unsigned i = (us + BIN - 1) / BIN;
    return i < HIST ? i : HIST - 1;
}

static void record_frame(stats_t *s, unsigned draw, unsigned ready, unsigned stride)
{
    s->frames++;
    s->draw[bucket(draw)]++;
    s->ready[bucket(ready)]++;
    if (draw > s->max_draw) s->max_draw = draw;
    if (ready > s->max_ready) s->max_ready = ready;
    if (draw > BUDGET_US) s->slow++;
    if (stride > TARGET_STRIDE) s->missed += stride - TARGET_STRIDE;
    if (stride > s->worst_stride) s->worst_stride = stride;
}

// Nearest rank, rounded up to 100 us. Use actual max if p99 is in the overflow bin.
static unsigned p99(const uint16_t *hist, unsigned n, unsigned max_us)
{
    unsigned total = 0;
    for (unsigned i = 0; i < HIST - 1; i++) {
        total += hist[i];
        if (total * 100 >= n * 99) return i * BIN;
    }
    return max_us;
}
