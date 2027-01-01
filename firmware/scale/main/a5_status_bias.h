// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "driver/gpio.h"
#include "esp_err.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "../../../pcb/A5-R4E/Firmware/f33_pins.h"

// A5 R4D. PGOOD and CHG are separate open drains. The charger uses
// hardwired ILIM, ISET, TMR, EN1, EN2 and CE even when the P4 has no power.
static inline void a5_enable_status_bias(void)
{
    _Static_assert(F33_PG_N == 28 && F33_CHG_N == 29, "R4D status pins");
    const gpio_config_t status = {
        .pin_bit_mask = (1ULL << F33_PG_N) | (1ULL << F33_CHG_N),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&status));
    vTaskDelay(pdMS_TO_TICKS(1) + 2);  // Include a full tick for rounding and task phase.
}
