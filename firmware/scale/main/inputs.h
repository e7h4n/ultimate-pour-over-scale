// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "scale.h"
void inputs_init(void);
void inputs_poll(scale_t *s);
void inputs_sync(const scale_t *s);
// From a normal ADC task after calibration, filtering and synchronization.
// Use the esp_timer timebase. Send valid=false on saturation, disconnect or desync.
bool inputs_pair(int64_t us, int32_t filter_cg, int32_t server_cg, bool valid);

// Independent DRDY clocks aligned to esp_timer. The pair is complete at
// the later edge. Both individual times are preserved for the TF log.
bool inputs_captured_pair(int64_t filter_us, int64_t server_us, int32_t filter_cg,
                          int32_t server_cg, bool valid);

typedef struct {
    int64_t us, filter_us, server_us;
    int32_t a, b;
    char source; // A = ADC, E = timestamped pair, F/W/X = bench packet, 0 = state change
    bool valid, gap;
} input_pair_t;
