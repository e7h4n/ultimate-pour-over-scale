// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "sdkconfig.h"
#include "driver/gpio.h"
#include "soc/uart_pins.h"
#include "gt9886.h"
#include "p4_link_panel.h"

// Reject known conflicts before any GPIO can be reconfigured. Also check the
// actual board's flash, strapping and other shared pins on the schematic.
#if CONFIG_ESP_CONSOLE_UART_DEFAULT
#define FREE_CONSOLE(p) ((p) != U0RXD_GPIO_NUM && (p) != U0TXD_GPIO_NUM)
#elif CONFIG_ESP_CONSOLE_UART_CUSTOM
#define FREE_CONSOLE(p) ((p) != CONFIG_ESP_CONSOLE_UART_RX_GPIO && (p) != CONFIG_ESP_CONSOLE_UART_TX_GPIO)
#else
#define FREE_CONSOLE(p) 1
#endif
#define FREE_PIN(p) (FREE_CONSOLE(p) && (p) != P4_LINK_PIN_CTRL && (p) != P4_LINK_PIN_RST && (p) != P4_LINK_PIN_TE && \
                     (p) != GT9886_PIN_SDA && (p) != GT9886_PIN_SCL && (p) != GT9886_PIN_RST)
#ifdef CONFIG_FLOAT_UART1
#define FREE_UART(p) ((p) != CONFIG_FLOAT_TX && (p) != CONFIG_FLOAT_RX)
#else
#define FREE_UART(p) 1
#endif
#ifdef CONFIG_FLOAT_ADC_ETM
#define CHECK_DRDY(p) _Static_assert(GPIO_IS_VALID_GPIO(p) && FREE_PIN(p) && FREE_UART(p), "Check " #p)
CHECK_DRDY(CONFIG_FLOAT_FILTER_DRDY);
CHECK_DRDY(CONFIG_FLOAT_SERVER_DRDY);
_Static_assert(CONFIG_FLOAT_FILTER_DRDY != CONFIG_FLOAT_SERVER_DRDY, "Two DRDY pins required");
#define FREE_ADC(p) ((p) != CONFIG_FLOAT_FILTER_DRDY && (p) != CONFIG_FLOAT_SERVER_DRDY)
#else
#define FREE_ADC(p) 1
#endif
#ifdef CONFIG_FLOAT_TF_LOG
#define CHECK_TF(p) _Static_assert(GPIO_IS_VALID_OUTPUT_GPIO(p) && FREE_PIN(p) && FREE_UART(p) && FREE_ADC(p), "Check " #p)
CHECK_TF(CONFIG_FLOAT_TF_CLK);
CHECK_TF(CONFIG_FLOAT_TF_CMD);
CHECK_TF(CONFIG_FLOAT_TF_D0);
_Static_assert(CONFIG_FLOAT_TF_CLK != CONFIG_FLOAT_TF_CMD && CONFIG_FLOAT_TF_CLK != CONFIG_FLOAT_TF_D0 &&
               CONFIG_FLOAT_TF_CMD != CONFIG_FLOAT_TF_D0, "Three TF pins required");
#endif
