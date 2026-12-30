// SPDX-License-Identifier: Apache-2.0
#include "adc_capture.h"
#include "inputs.h"
#include "sdkconfig.h"

esp_err_t adc_capture_sample(adc_read_fn read_pair, void *ctx)
{
    static int64_t last[2];
    if (!read_pair) return ESP_ERR_INVALID_ARG;
    int64_t us[2];
    esp_err_t err = adc_capture_times(us);
    if (err != ESP_OK) return err;
    if (us[0] <= last[0] || us[1] <= last[1]) return ESP_ERR_NOT_FOUND;

    int32_t a = 0, b = 0;
    bool valid = read_pair(ctx, &a, &b);
    // Each capture register is one deep. Reject an edge during the bus read.
    err = adc_capture_times(last);
    if (err != ESP_OK) return err;
    if (us[0] != last[0] || us[1] != last[1]) valid = false;
    int64_t skew = us[0] - us[1];
    if (skew < -CONFIG_FLOAT_DRDY_SKEW_US || skew > CONFIG_FLOAT_DRDY_SKEW_US) valid = false;
    if (!inputs_captured_pair(us[0], us[1], a, b, valid)) return ESP_ERR_NO_MEM;
    return valid ? ESP_OK : ESP_ERR_INVALID_RESPONSE;
}
