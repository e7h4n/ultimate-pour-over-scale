// SPDX-License-Identifier: Apache-2.0
// Independent C5.3 bench build. Raw CS1237 codes + USB DIAG (VBAT/CHG/NTC/BEEP).
#include "bridge_adc.h"
#include "a5_console.h"
#include "a5_status_bias.h"
#include "c53_audio.h"
#include "c53_power_sense.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <inttypes.h>
#include <stdio.h>

void app_main(void) {
  a5_enable_status_bias();
  c53_power_sense_init();
  c53_audio_init();
  a5_console_start();
  bridge_adc_start();
  int64_t last[2] = {0, 0}, next = esp_timer_get_time() + 1000000;
  for (;;) {
    bridge_sample_t f;
    while (bridge_adc_next(&f)) {
      printf("A5RAW,%" PRId64 ",%d,%" PRId32 ",%d\n", f.us, f.channel, f.code,
             f.valid);
      last[f.channel] = f.us;
    }
    int64_t now = esp_timer_get_time();
    if (now >= next) {
      if (now - last[0] > 60000 || now - last[1] > 60000)
        printf("A5FAULT,%" PRId64 ",missing\n", now);
      fflush(stdout);
      next = now + 1000000;
    }
    vTaskDelay(1);
  }
}
