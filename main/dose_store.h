// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <stdint.h>
#include "esp_err.h"
esp_err_t dose_load(uint16_t *dg);
esp_err_t dose_store(uint16_t dg);
