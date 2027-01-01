// SPDX-License-Identifier: Apache-2.0
#include "bridge_adc.h"
#include "../../../pcb/A5-R4E/Firmware/scale_port.h"
#include "driver/gpio.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#ifdef CONFIG_FLOAT_A5_CALIBRATED
#include "freertos/semphr.h"
static SemaphoreHandle_t stopped;
#endif

static const gpio_num_t data[2] = {F33_A1_RDY, F33_A2_RDY};
static QueueHandle_t edges, readings;
static portMUX_TYPE guard = portMUX_INITIALIZER_UNLOCKED;

static void output(unsigned pin, bool level) { gpio_set_level(pin, level); }
static bool input(unsigned pin) { return gpio_get_level(pin); }
static void delay_us(unsigned us) { esp_rom_delay_us(us); }
static const f33_io pins = {output, input, delay_us};

// DRDY and DOUT share a wire. Disable the level request before clocking
// data, re-arm only after pulse 25. Each channel can have one pending edge.
static void ready(void *arg) {
  int ch = (int)(intptr_t)arg;
  bridge_sample_t e = {.us = esp_timer_get_time(), .channel = ch};
  gpio_intr_disable(data[ch]);
  BaseType_t wake = pdFALSE;
  if (xQueueSendFromISR(edges, &e, &wake) != pdTRUE) {
    // Leave it masked. The other channel or the watchdog reports the fault.
    return;
  }
  if (wake)
    portYIELD_FROM_ISR();
}

static void read_task(void *arg) {
  (void)arg;
  bool overflow = false;
  bridge_sample_t f;
  for (;;) {
    if (xQueueReceive(edges, &f, portMAX_DELAY) != pdTRUE)
      continue;
    int ch = f.channel;
#ifdef CONFIG_FLOAT_A5_CALIBRATED
    if (ch == -1) {
      for (int i=0;i<2;i++) {
        ESP_ERROR_CHECK(gpio_intr_disable(data[i]));
        ESP_ERROR_CHECK(gpio_isr_handler_remove(data[i]));
      }
      ESP_ERROR_CHECK(gpio_set_level(F33_A_PD,0));
      xSemaphoreGive(stopped);
      vTaskDelete(NULL);
      return;
    }
#endif
    int64_t wait = esp_timer_get_time() - f.us;
    portENTER_CRITICAL(&guard);
    bool ok = f33_read(pins, ch, &f.code);
    portEXIT_CRITICAL(&guard);
    f.valid = ok && wait >= 0 && wait < 8000 &&
              esp_timer_get_time() - f.us < 10000 && !overflow;
    overflow = xQueueSend(readings, &f, 0) != pdTRUE;
    // Do not spin on a short to GND. A low level will retrigger on re-arm.
    if (!gpio_get_level(data[ch]))
      vTaskDelay(pdMS_TO_TICKS(25) + 1);
    ESP_ERROR_CHECK(gpio_intr_enable(data[ch]));
  }
}

bool bridge_adc_next(bridge_sample_t *f) {
  return xQueueReceive(readings, f, 0) == pdTRUE;
}

void bridge_adc_start(void) {
  edges = xQueueCreate(4, sizeof(bridge_sample_t));
  readings = xQueueCreate(64, sizeof(bridge_sample_t));
  ESP_ERROR_CHECK((edges && readings) ? ESP_OK : ESP_ERR_NO_MEM);
  const gpio_config_t out = {.pin_bit_mask = (1ULL << F33_A_PD) |
                                             (1ULL << F33_A1_CK) |
                                             (1ULL << F33_A2_CK),
                             .mode = GPIO_MODE_OUTPUT};
  const gpio_config_t in = {.pin_bit_mask =
                                (1ULL << F33_A1_RDY) | (1ULL << F33_A2_RDY),
                            .mode = GPIO_MODE_INPUT};
  ESP_ERROR_CHECK(gpio_config(&out));
  ESP_ERROR_CHECK(gpio_config(&in));
  esp_err_t err = gpio_install_isr_service(0);
  if (err != ESP_ERR_INVALID_STATE)
    ESP_ERROR_CHECK(err);
  f33_adc_start(pins);
  for (int ch = 0; ch < 2; ch++) {
    ESP_ERROR_CHECK(gpio_set_intr_type(data[ch], GPIO_INTR_LOW_LEVEL));
    ESP_ERROR_CHECK(
        gpio_isr_handler_add(data[ch], ready, (void *)(intptr_t)ch));
  }
  ESP_ERROR_CHECK(xTaskCreatePinnedToCore(read_task, "a5_adc", 4096, NULL, 12,
                                          NULL, 0) == pdPASS
                      ? ESP_OK
                      : ESP_ERR_NO_MEM);
}

#ifdef CONFIG_FLOAT_A5_CALIBRATED
void bridge_adc_stop(void) {
  // Same task serializes the final 25 clocks, ISR removal and ADC power-down.
  const bridge_sample_t stop = {.channel=-1};
  stopped=xSemaphoreCreateBinary();
  ESP_ERROR_CHECK(stopped ? ESP_OK : ESP_ERR_NO_MEM);
  xQueueSend(edges,&stop,portMAX_DELAY);
  xSemaphoreTake(stopped,portMAX_DELAY);
}
#endif
