// SPDX-License-Identifier: Apache-2.0
#include <stdbool.h>
#include "c6_power.h"
#include "link.h"
#include "link_pins.h"
#include "driver/gpio.h"
#include "esp_sleep.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nimble/nimble_port.h"

#define EN CONFIG_FLOAT_P4_EN
#define READY CONFIG_FLOAT_OFF_OK
#define TOUCH CONFIG_FLOAT_TP_INT
// Reserve the C6 flash bus and USB Serial/JTAG pads. Check board-specific
// boot straps, external oscillators and the actual module pinout separately.
#define AVAILABLE(p) ((p) >= 0 && (p) < 24 && (p) != 12 && (p) != 13 && FREE_CONSOLE(p) && FREE_UART(p))
_Static_assert(AVAILABLE(EN) && GPIO_IS_VALID_OUTPUT_GPIO(EN), "Check C6 P4_EN");
_Static_assert(AVAILABLE(READY) && GPIO_IS_VALID_GPIO(READY), "Check C6 OFF_OK");
_Static_assert(AVAILABLE(TOUCH) && TOUCH <= 7, "Check C6 EXT1 touch input");
_Static_assert(EN != READY && READY != TOUCH && TOUCH != EN, "Power pins must be distinct");

static bool armed;
static int64_t high_since;

void c6_power_start(void)
{
    // Cold boot and EXT1 wake both run app_main. Preload EN before lifting
    // its sleep hold. External resistors define levels during reset.
    const gpio_config_t in = {.pin_bit_mask = (1ULL << READY) | (1ULL << TOUCH), .mode = GPIO_MODE_INPUT};
    const gpio_config_t out = {.pin_bit_mask = 1ULL << EN, .mode = GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&in));
    ESP_ERROR_CHECK(gpio_hold_dis(TOUCH));
#ifdef CONFIG_FLOAT_TP_ACTIVE_HIGH
    const esp_sleep_ext1_wakeup_mode_t mode = ESP_EXT1_WAKEUP_ANY_HIGH;
#else
    const esp_sleep_ext1_wakeup_mode_t mode = ESP_EXT1_WAKEUP_ANY_LOW;
#endif
    ESP_ERROR_CHECK(esp_sleep_enable_ext1_wakeup_io(1ULL << TOUCH, mode));
    ESP_ERROR_CHECK(gpio_set_level(EN, 1));
    ESP_ERROR_CHECK(gpio_config(&out));
    ESP_ERROR_CHECK(gpio_hold_dis(EN));
    armed = !gpio_get_level(READY);
    high_since = 0;
}

void c6_power_poll(void)
{
    // A reset, unplugged wire or silent UART never grants permission to cut.
    if (!gpio_get_level(READY)) {
        armed = true;
        high_since = 0;
        return;
    }
    if (!armed) return;
    int64_t now = esp_timer_get_time();
    if (!high_since) high_since = now;
    if (now - high_since < 40000) return;

#ifdef CONFIG_FLOAT_UART1
    // The bridge task is the sole UART producer. Do not drive an unpowered P4.
    const gpio_config_t isolate = {.mode = GPIO_MODE_DISABLE,
        .pin_bit_mask = (1ULL << CONFIG_FLOAT_TX) | (1ULL << CONFIG_FLOAT_RX)};
    ESP_ERROR_CHECK(gpio_config(&isolate));
#endif
#ifdef CONFIG_FLOAT_SDIO
    link_quiesce();
#endif
    ESP_ERROR_CHECK(gpio_set_level(EN, 0));
    ESP_ERROR_CHECK(gpio_hold_en(EN)); // ESP32-C6 supports single-pad hold in deep sleep

    // Called by the bridge task, never by the NimBLE host itself.
    if (nimble_port_stop() == 0) {
        ESP_ERROR_CHECK_WITHOUT_ABORT(nimble_port_deinit());
    } else {
        ESP_LOGW("power", "BLE stop failed, entering deep sleep");
    }
    // Allow rail discharge even if a new touch is already asserting EXT1.
    vTaskDelay(pdMS_TO_TICKS(100));
    esp_deep_sleep_start();
}
