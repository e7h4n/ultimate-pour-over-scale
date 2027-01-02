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

/* Diagnostics: verified CS1237 config byte read back at startup (0 if failed). */
uint8_t bridge_adc_config_byte(int channel);
