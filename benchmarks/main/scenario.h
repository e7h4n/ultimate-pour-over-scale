// SPDX-License-Identifier: Apache-2.0
// Fixed, synthetic 10 Hz stream.  Independent filter/server loads in 0.01 g.
#pragma once
#include "inputs.h"

enum { PAIRS = 1050, PERIOD_US = 100000, RUN_US = PAIRS * PERIOD_US };

static int ramp_cg(int ds, int begin, int end, int mass)
{
    return ds <= begin ? 0 : ds >= end ? mass : (ds - begin) * mass / (end - begin);
}

static bool sample_at(int64_t origin, int ds)
{
    const int water = ramp_cg(ds,100,170,4500) + ramp_cg(ds,240,400,10500)
                    + ramp_cg(ds,440,580,10500);
    const int server = ramp_cg(ds,145,280,3400) + ramp_cg(ds,280,490,9700)
                     + ramp_cg(ds,490,790,9120);
    int filter = 1500 + water - server;
    if (ds >= 800) filter = -15000;  // lift filter and stand
    return inputs_pair(origin + ds * PERIOD_US, ds < 965 ? filter : 0,
                       ds < 965 ? server : 0, true);
}

// Like the R1 hand, with extra time at black for a power trace.
static int hand(int ms)
{
    if ((ms >= 1500 && ms < 1620) || (ms >= 4750 && ms < 4870) ||
        (ms >= 6000 && ms < 7000) || (ms >= 97000 && ms < 98000)) return 1;
    if ((ms >= 8300 && ms < 8420) || (ms >= 99000 && ms < 101500)) return 2;
    return 0;
}
