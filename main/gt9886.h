/* SPDX-License-Identifier: Apache-2.0
 * Minimal polling driver for the Goodix GT9886 touch controller of the Visionox panel module.
 * Register map and sequences follow Goodix' Linux driver for this chip (gtx8, "Normandy" variant). */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

/* The touch I2C bus reaches the P4-NANO through the display ribbon cable (board I2C: GPIO7 SDA, GPIO8 SCL).
 * TP_RST is pulled low on the adapter board (R4), so the controller stays in reset until this pin drives it:
 * one wire from J3.7 (TP_RST) to the P4 header is needed. TP_INT (J3.8) is not used, the driver polls. */
#define GT9886_PIN_SDA 7
#define GT9886_PIN_SCL 8
#define GT9886_PIN_RST 22

/** Release the reset, find the controller and read its product ID. ESP_ERR_NOT_FOUND when nothing answers. */
esp_err_t gt9886_start(void);
/** Read pending touch reports. Returns true while at least one finger is on the panel. */
bool gt9886_touched(uint16_t *x, uint16_t *y);
/** Failed bus transfers since start (0 in normal operation). */
uint32_t gt9886_errors(void);
