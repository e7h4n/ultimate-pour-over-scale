// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "bridge.h"

typedef struct {
  int64_t us;
  int32_t code;
  int channel;
  bool valid;
} bridge_sample_t;
void bridge_adc_start(void);
bool bridge_adc_next(bridge_sample_t *frame);
void bridge_adc_stop(void);
