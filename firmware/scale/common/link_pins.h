// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "sdkconfig.h"
#include "soc/uart_pins.h"

#if CONFIG_ESP_CONSOLE_UART_DEFAULT
#define FREE_CONSOLE(p) ((p) != U0RXD_GPIO_NUM && (p) != U0TXD_GPIO_NUM)
#elif CONFIG_ESP_CONSOLE_UART_CUSTOM
#define FREE_CONSOLE(p) ((p) != CONFIG_ESP_CONSOLE_UART_RX_GPIO && (p) != CONFIG_ESP_CONSOLE_UART_TX_GPIO)
#else
#define FREE_CONSOLE(p) 1
#endif
#ifdef CONFIG_FLOAT_UART1
#define FREE_UART(p) ((p) != CONFIG_FLOAT_TX && (p) != CONFIG_FLOAT_RX)
#else
#define FREE_UART(p) 1
#endif
