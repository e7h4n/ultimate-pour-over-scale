// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "sdkconfig.h"
#include "driver/gpio.h"
#include "link_pins.h"
#include "../../../pcb/C5.3/Firmware/f33_pins.h"
#include "gt9886.h"
#include "p4_link_panel.h"

// Reject known conflicts before any GPIO can be reconfigured. Also check the
// actual board's flash, strapping and other shared pins on the schematic.
#define FREE_PIN(p) (FREE_CONSOLE(p) && (p) != P4_LINK_PIN_CTRL && (p) != P4_LINK_PIN_RST && (p) != P4_LINK_PIN_TE && \
                     (p) != GT9886_PIN_SDA && (p) != GT9886_PIN_SCL && (p) != GT9886_PIN_RST)
#define OFF_PIN F33_OFF_OK
_Static_assert(GPIO_IS_VALID_OUTPUT_GPIO(OFF_PIN) && FREE_PIN(OFF_PIN), "Check P4 OFF_OK pin");

// Enforce C5.3 / U116.1 verified pin map (pcb/C5.3/Firmware/P4-GPIO.csv).
_Static_assert(F33_A1_CK == 1 && F33_A1_RDY == 39 && F33_A2_CK == 18 && F33_A2_RDY == 19,
               "C5.3 dual CS1237 pins required");
_Static_assert(F33_TP_RST_H == 22 && F33_T_EX == 10 && F33_VSENSE_GPIO == 16 && F33_NTC_GPIO == 17 &&
               F33_N_IRQ == 3 && F33_N_SDA == 4 && F33_N_RST == 5 && F33_N_SCL == 32 &&
               F33_I2S_CK == 11 && F33_I2S_WS == 12 && F33_I2S_D == 13 && F33_AMP_EN == 14,
               "C5.3 peripheral pins required");
