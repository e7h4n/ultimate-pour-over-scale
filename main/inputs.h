// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "scale.h"
void inputs_init(void);
void inputs_poll(scale_t *s);
void inputs_sync(const scale_t *s);
// From a normal ADC task after calibration, filtering and synchronization.
// Use the esp_timer timebase. Send valid=false on saturation, disconnect or desync.
bool inputs_pair(int64_t us, int32_t filter_cg, int32_t server_cg, bool valid);
