/* SPDX-License-Identifier: Apache-2.0
 * Minimal polling driver for the Goodix GT9886 touch controller of the Visionox panel module.
 * Register map and sequences follow Goodix' Linux driver for this chip (gtx8, "Normandy" variant). */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "../../../pcb/A5-R4E/Firmware/f33_pins.h"

/* A5 J1.3/.5 carry SDA/SCL, J1.7 reset, J1.9 interrupt.
 * The reset signal is routed on the board. This driver uses polling. */
#define GT9886_PIN_SDA F33_SDA
#define GT9886_PIN_SCL F33_SCL
#define GT9886_PIN_RST F33_TP_RST_H

/** Release the reset, find the controller and read its product ID. ESP_ERR_NOT_FOUND when nothing answers. */
esp_err_t gt9886_start(void);
/** Read pending touch reports. Returns true while at least one finger is on the panel. */
bool gt9886_touched(uint16_t *x, uint16_t *y);
/** Failed bus transfers since start (0 in normal operation). */
uint32_t gt9886_errors(void);
esp_err_t gt9886_allow_doze(void);
