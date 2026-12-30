// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

// Called once by inputs_init(). Two dedicated 1 MHz counters, one per DRDY.
esp_err_t adc_capture_init(void);
void adc_capture_stop(void);

// Read the latest two latches without clearing them. Zero until the first
// hardware edge. The two registers are read sequentially.
esp_err_t adc_capture_times(int64_t us[2]);

// Single ADC task, after both DRDY signals. Read the corresponding conversion
// from each ADC and return calibrated centigrams, or false on a bad reading.
// Drain both devices even on a skewed pair. Never call from an ISR.
typedef bool (*adc_read_fn)(void *ctx, int32_t *filter_cg, int32_t *server_cg);
// ESP_ERR_NOT_FOUND means no fresh pair. ESP_ERR_INVALID_RESPONSE means a bad
// sample was queued. ESP_ERR_NO_MEM means the inputs queue was full.
esp_err_t adc_capture_sample(adc_read_fn read_pair, void *ctx);
