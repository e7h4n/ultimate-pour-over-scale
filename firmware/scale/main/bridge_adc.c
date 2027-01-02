// SPDX-License-Identifier: Apache-2.0
// Dual CS1237-SO 24-bit bridge ADC driver for Float 35 C5.3 (U13=J4 ch0, U14=J5 ch1).
#include "bridge_adc.h"
#include "cs1237.h"
#include "../../../pcb/C5.3/Firmware/f33_pins.h"
#include "driver/gpio.h"
#ifdef CONFIG_FLOAT_C53
#include "esp_log.h"
#endif
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#ifdef CONFIG_FLOAT_A5_CALIBRATED
#include "freertos/semphr.h"
static SemaphoreHandle_t stopped;
#endif

static const char *TAG = "cs1237";
static const gpio_num_t sclk_pin[2] = {F33_A1_CK, F33_A2_CK};
static const gpio_num_t dout_pin[2] = {F33_A1_RDY, F33_A2_RDY};
static QueueHandle_t edges, readings;
static portMUX_TYPE guard = portMUX_INITIALIZER_UNLOCKED;
static uint8_t verified_cfg[2];

static void sclk_out(unsigned pin, bool level) { gpio_set_level(pin, level ? 1 : 0); }
static void dout_dir(unsigned pin, bool output) {
  gpio_set_direction(pin, output ? GPIO_MODE_OUTPUT : GPIO_MODE_INPUT);
}
static void dout_out(unsigned pin, bool level) { gpio_set_level(pin, level ? 1 : 0); }
static bool dout_in(unsigned pin) { return gpio_get_level(pin) != 0; }
static void delay_us(unsigned us) { esp_rom_delay_us(us); }

static const cs1237_io_t cs_io = {
    .sclk_out = sclk_out,
    .dout_dir = dout_dir,
    .dout_out = dout_out,
    .dout_in  = dout_in,
    .delay_us = delay_us,
};

uint8_t bridge_adc_config_byte(int channel) {
  return (channel >= 0 && channel < 2) ? verified_cfg[channel] : 0;
}

static bool wait_drdy_low(gpio_num_t dt, int timeout_ms) {
  const int64_t end = esp_timer_get_time() + (int64_t)timeout_ms * 1000LL;
  while (gpio_get_level(dt)) {
    if (esp_timer_get_time() >= end) return false;
    vTaskDelay(1);
  }
  return true;
}

static bool configure_channel(int ch, uint8_t target_cfg) {
  const gpio_num_t ck = sclk_pin[ch], dt = dout_pin[ch];
  cs1237_wake(&cs_io, ck, dt);
  for (int attempt = 0; attempt < 3; attempt++) {
    if (!wait_drdy_low(dt, 250)) continue;
    portENTER_CRITICAL(&guard);
    bool wr_ok = cs1237_write_config(&cs_io, ck, dt, target_cfg);
    portEXIT_CRITICAL(&guard);
    if (!wr_ok) continue;

    /* Next DRDY carries the newly configured rate; read back config to verify. */
    if (!wait_drdy_low(dt, 250)) continue;
    uint8_t rd = 0;
    portENTER_CRITICAL(&guard);
    bool rd_ok = cs1237_read_config(&cs_io, ck, dt, &rd);
    portEXIT_CRITICAL(&guard);
    if (rd_ok && (rd & 0x7fu) == (target_cfg & 0x7fu)) {
      verified_cfg[ch] = rd;
      ESP_LOGI(TAG, "ch%d (U%d) configured: cfg=0x%02x (40Hz PGA=128 REFO_OFF)",
               ch, ch == 0 ? 13 : 14, rd);
      return true;
    }
    ESP_LOGW(TAG, "ch%d config verify mismatch (got 0x%02x, want 0x%02x, try %d)",
             ch, rd, target_cfg, attempt + 1);
  }
  ESP_LOGE(TAG, "ch%d (U%d) CS1237 init failed", ch, ch == 0 ? 13 : 14);
  return false;
}

// DRDY and DOUT share a wire. Disable the level request before clocking
// data, re-arm only after pulse 27. Each channel can have one pending edge.
static void IRAM_ATTR ready(void *arg) {
  int ch = (int)(intptr_t)arg;
  bridge_sample_t e = {.us = esp_timer_get_time(), .channel = ch};
  gpio_intr_disable(dout_pin[ch]);
  BaseType_t wake = pdFALSE;
  if (xQueueSendFromISR(edges, &e, &wake) != pdTRUE) {
    return;
  }
  if (wake) portYIELD_FROM_ISR();
}

static void read_task(void *arg) {
  (void)arg;
  bool overflow = false;
  bridge_sample_t f;
  for (;;) {
    if (xQueueReceive(edges, &f, portMAX_DELAY) != pdTRUE) continue;
    int ch = f.channel;
#ifdef CONFIG_FLOAT_A5_CALIBRATED
    if (ch == -1) {
      for (int i = 0; i < 2; i++) {
        ESP_ERROR_CHECK(gpio_intr_disable(dout_pin[i]));
        ESP_ERROR_CHECK(gpio_isr_handler_remove(dout_pin[i]));
        cs1237_power_down(&cs_io, sclk_pin[i]);
      }
      xSemaphoreGive(stopped);
      vTaskDelete(NULL);
      return;
    }
#endif
    int64_t wait = esp_timer_get_time() - f.us;
    portENTER_CRITICAL(&guard);
    bool ok = cs1237_read_raw(&cs_io, sclk_pin[ch], dout_pin[ch], &f.code);
    portEXIT_CRITICAL(&guard);
    f.valid = ok && wait >= 0 && wait < 12000 &&
              esp_timer_get_time() - f.us < 16000 && !overflow;
    overflow = xQueueSend(readings, &f, 0) != pdTRUE;
    // Do not spin on a short to GND. A low level will retrigger on re-arm.
    if (!gpio_get_level(dout_pin[ch])) vTaskDelay(pdMS_TO_TICKS(25) + 1);
    ESP_ERROR_CHECK(gpio_intr_enable(dout_pin[ch]));
  }
}

bool bridge_adc_next(bridge_sample_t *f) {
  return xQueueReceive(readings, f, 0) == pdTRUE;
}

void bridge_adc_start(void) {
  verified_cfg[0] = verified_cfg[1] = 0;
  edges = xQueueCreate(4, sizeof(bridge_sample_t));
  readings = xQueueCreate(64, sizeof(bridge_sample_t));
  ESP_ERROR_CHECK((edges && readings) ? ESP_OK : ESP_ERR_NO_MEM);

  const gpio_config_t out = {
      .pin_bit_mask = (1ULL << F33_A1_CK) | (1ULL << F33_A2_CK),
      .mode = GPIO_MODE_OUTPUT,
  };
  const gpio_config_t in = {
      .pin_bit_mask = (1ULL << F33_A1_RDY) | (1ULL << F33_A2_RDY),
      .mode = GPIO_MODE_INPUT,
  };
  ESP_ERROR_CHECK(gpio_set_level(F33_A1_CK, 0));
  ESP_ERROR_CHECK(gpio_set_level(F33_A2_CK, 0));
  ESP_ERROR_CHECK(gpio_config(&out));
  ESP_ERROR_CHECK(gpio_config(&in));

  esp_err_t err = gpio_install_isr_service(0);
  if (err != ESP_ERR_INVALID_STATE) ESP_ERROR_CHECK(err);

  /* Power-cycle via SCLK power-down then configure both CS1237s to 40 Hz, PGA=128, REFO_OFF=1. */
  for (int ch = 0; ch < 2; ch++) {
    cs1237_power_down(&cs_io, sclk_pin[ch]);
    configure_channel(ch, CS1237_CFG_C53_BRIDGE);
  }

  for (int ch = 0; ch < 2; ch++) {
    ESP_ERROR_CHECK(gpio_set_intr_type(dout_pin[ch], GPIO_INTR_LOW_LEVEL));
    ESP_ERROR_CHECK(gpio_isr_handler_add(dout_pin[ch], ready, (void *)(intptr_t)ch));
  }
  ESP_ERROR_CHECK(xTaskCreatePinnedToCore(read_task, "a5_adc", 4096, NULL, 12, NULL, 0) == pdPASS
                      ? ESP_OK
                      : ESP_ERR_NO_MEM);
}

#ifdef CONFIG_FLOAT_A5_CALIBRATED
void bridge_adc_stop(void) {
  const bridge_sample_t stop = {.channel = -1};
  stopped = xSemaphoreCreateBinary();
  ESP_ERROR_CHECK(stopped ? ESP_OK : ESP_ERR_NO_MEM);
  xQueueSend(edges, &stop, portMAX_DELAY);
  xSemaphoreTake(stopped, portMAX_DELAY);
}
#endif
