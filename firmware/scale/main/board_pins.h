// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "sdkconfig.h"
#include "driver/gpio.h"
#include "link_pins.h"
#include "gt9886.h"
#include "p4_link_panel.h"

// Reject known conflicts before any GPIO can be reconfigured. Also check the
// actual board's flash, strapping and other shared pins on the schematic.
#define FREE_PIN(p) (FREE_CONSOLE(p) && (p) != P4_LINK_PIN_CTRL && (p) != P4_LINK_PIN_RST && (p) != P4_LINK_PIN_TE && \
                     (p) != GT9886_PIN_SDA && (p) != GT9886_PIN_SCL && (p) != GT9886_PIN_RST)
#ifdef CONFIG_FLOAT_TF_LOG
#define CHECK_TF(p) _Static_assert(GPIO_IS_VALID_OUTPUT_GPIO(p) && FREE_PIN(p), "Check " #p)
CHECK_TF(CONFIG_FLOAT_TF_CLK);
CHECK_TF(CONFIG_FLOAT_TF_CMD);
CHECK_TF(CONFIG_FLOAT_TF_D0);
_Static_assert(CONFIG_FLOAT_TF_CLK != CONFIG_FLOAT_TF_CMD && CONFIG_FLOAT_TF_CLK != CONFIG_FLOAT_TF_D0 &&
               CONFIG_FLOAT_TF_CMD != CONFIG_FLOAT_TF_D0, "Three TF pins required");
#endif
#ifdef CONFIG_FLOAT_C6_POWER
#define OFF_PIN CONFIG_FLOAT_OFF_OK
_Static_assert(GPIO_IS_VALID_OUTPUT_GPIO(OFF_PIN) && FREE_PIN(OFF_PIN), "Check P4 OFF_OK pin");
#ifdef CONFIG_FLOAT_TF_LOG
_Static_assert(OFF_PIN != CONFIG_FLOAT_TF_CLK && OFF_PIN != CONFIG_FLOAT_TF_CMD &&
               OFF_PIN != CONFIG_FLOAT_TF_D0, "OFF_OK conflicts with TF");
#endif
#endif
