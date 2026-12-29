#pragma once
#include "esp_err.h"
#include <stdbool.h>
typedef struct { int min_freq_mhz, max_freq_mhz; bool light_sleep_enable; } esp_pm_config_t;
esp_err_t esp_pm_configure(const esp_pm_config_t *cfg);
