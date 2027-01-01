// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "sdkconfig.h"
#include "driver/gpio.h"
#include "link_pins.h"
#include "../../../pcb/A5-R4E/Firmware/f33_pins.h"
#include "gt9886.h"
#include "p4_link_panel.h"

// Reject known conflicts before any GPIO can be reconfigured. Also check the
// actual board's flash, strapping and other shared pins on the schematic.
#define FREE_PIN(p) (FREE_CONSOLE(p) && (p) != P4_LINK_PIN_CTRL && (p) != P4_LINK_PIN_RST && (p) != P4_LINK_PIN_TE && \
                     (p) != GT9886_PIN_SDA && (p) != GT9886_PIN_SCL && (p) != GT9886_PIN_RST)
#define OFF_PIN F33_OFF_OK
_Static_assert(GPIO_IS_VALID_OUTPUT_GPIO(OFF_PIN) && FREE_PIN(OFF_PIN), "Check P4 OFF_OK pin");

// The module board routes these functions differently. Reject its pin map here.
_Static_assert(F33_A_PD==1 && F33_A1_CK==16 && F33_A1_RDY==17 && F33_A2_CK==18 && F33_A2_RDY==19,
               "A5 R4D direct mount ADC pins required");
_Static_assert(F33_TP_RST_H==22 && F33_T_EX==10 && F33_N_PWR_EN==9 &&
               F33_N_IRQ==3 && F33_N_SDA==4 && F33_N_RST==5 && F33_N_SCL==32, "A5 R4D peripheral pins required");
