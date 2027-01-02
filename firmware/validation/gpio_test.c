// SPDX-License-Identifier: Apache-2.0
// Drive the actual C5.3 CS1237 ISR and read task to an empty queue with
// simulated pins/time. The task runs sequentially. No physical GPIO timing or
// preemption is inferred.
#include "bridge_adc.h"
#include "../../../pcb/C5.3/Firmware/f33_pins.h"
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
typedef int BaseType_t, portMUX_TYPE, gpio_num_t, esp_err_t;
typedef struct {
  uint64_t pin_bit_mask;
  int mode;
} gpio_config_t;
typedef struct {
  bridge_sample_t v[64];
  int cap, n;
} queue_t;
typedef queue_t *QueueHandle_t;
static queue_t q[2];
static int nq;
static jmp_buf stop;
static int64_t clk;
static struct line {
  int bits, pulses;
  int64_t high_since;
  bool high, armed, stuck, dout_out, host_dout;
  uint8_t cfg, cmd_bits, wr_byte;
  bool writing_cfg, reading_cfg;
  void (*irq)(void *);
  void *arg;
} lane[2];
static void (*worker)(void *);
static unsigned retry_ticks;
enum {
  ESP_OK = 0,
  ESP_ERR_INVALID_STATE = 1,
  ESP_ERR_NO_MEM = 2,
  GPIO_MODE_OUTPUT = 1,
  GPIO_MODE_INPUT = 2,
  GPIO_INTR_LOW_LEVEL = 3,
  pdFALSE = 0,
  pdTRUE = 1,
  pdPASS = 1,
  portMAX_DELAY = 9999,
  portMUX_INITIALIZER_UNLOCKED = 0
};
#define IRAM_ATTR
#define ESP_ERROR_CHECK(e) assert((e) == 0)
#define ESP_LOGI(tag, ...) ((void)(tag))
#define ESP_LOGW(tag, ...) ((void)(tag))
#define ESP_LOGE(tag, ...) ((void)(tag))
#define portYIELD_FROM_ISR() ((void)0)
#define pdMS_TO_TICKS(n) ((n) / 10)
#define portENTER_CRITICAL(x) assert(++*(x) == 1)
#define portEXIT_CRITICAL(x) assert(--*(x) == 0)
static int64_t esp_timer_get_time(void) { return clk; }
static void esp_rom_delay_us(unsigned n) { clk += n; }
static void vTaskDelay(int ticks) {
  retry_ticks += ticks;
  clk += ticks * 10000;
}
static QueueHandle_t xQueueCreate(int n, size_t bytes) {
  assert(bytes == sizeof(bridge_sample_t) && n <= 64 && nq < 2);
  q[nq].cap = n;
  return &q[nq++];
}
static int xQueueSend(QueueHandle_t k, const bridge_sample_t *v, int wait) {
  assert(!wait);
  if (k->n == k->cap)
    return 0;
  k->v[k->n++] = *v;
  return 1;
}
static int xQueueSendFromISR(QueueHandle_t k, const bridge_sample_t *v,
                             int *wake) {
  *wake = 1;
  return xQueueSend(k, v, 0);
}
static void (*on_wait)(void);
static int xQueueReceive(QueueHandle_t k, bridge_sample_t *v, int wait) {
  if (!k->n && wait && on_wait)
    on_wait();
  if (!k->n) {
    if (wait)
      longjmp(stop, 1);
    return 0;
  }
  *v = k->v[0];
  memmove(k->v, k->v + 1, (--k->n) * sizeof(*v));
  return 1;
}
static int xTaskCreatePinnedToCore(void (*fn)(void *), const char *n, int sz,
                                   void *arg, int p, void *out, int core) {
  assert(n && sz >= 2048 && !arg && p > 5 && !out && !core);
  worker = fn;
  return 1;
}
static int ch_of(unsigned pin) {
  if (pin == F33_A1_CK || pin == F33_A1_RDY)
    return 0;
  if (pin == F33_A2_CK || pin == F33_A2_RDY)
    return 1;
  assert(!"unexpected pin");
  return 0;
}
static int gpio_config(const gpio_config_t *c) {
  uint64_t ck_mask = (1ULL << F33_A1_CK) | (1ULL << F33_A2_CK);
  uint64_t dt_mask = (1ULL << F33_A1_RDY) | (1ULL << F33_A2_RDY);
  assert((c->mode == GPIO_MODE_OUTPUT && c->pin_bit_mask == ck_mask) ||
         (c->mode == GPIO_MODE_INPUT && c->pin_bit_mask == dt_mask));
  return 0;
}
static int gpio_set_direction(unsigned pin, int mode) {
  struct line *s = &lane[ch_of(pin)];
  s->dout_out = (mode == GPIO_MODE_OUTPUT);
  return 0;
}
static int gpio_install_isr_service(int flags) {
  assert(!flags);
  return ESP_ERR_INVALID_STATE;
}
static int gpio_set_intr_type(int pin, int type) {
  assert(ch_of(pin) >= 0 && type == GPIO_INTR_LOW_LEVEL);
  return 0;
}
static int gpio_isr_handler_add(int pin, void (*fn)(void *), void *arg) {
  struct line *s = &lane[ch_of(pin)];
  s->irq = fn;
  s->arg = arg;
  s->armed = true;
  return 0;
}
static int gpio_intr_disable(int pin) {
  struct line *s = &lane[ch_of(pin)];
  assert(s->armed);
  s->armed = false;
  return 0;
}
static int gpio_intr_enable(int pin) {
  struct line *s = &lane[ch_of(pin)];
  assert(!s->armed && !s->high && s->pulses == 27);
  s->armed = true;
  return 0;
}
static int gpio_set_level(unsigned pin, bool high) {
  struct line *s = &lane[ch_of(pin)];
  if (pin == F33_A1_RDY || pin == F33_A2_RDY) {
    s->host_dout = high;
    return 0;
  }
  assert(!s->armed);
  if (high && !s->high) {
    s->high_since = clk;
    s->pulses++;
    if (s->pulses >= 30 && s->pulses <= 36) {
      s->cmd_bits = (uint8_t)((s->cmd_bits << 1) | (s->host_dout ? 1u : 0u));
      if (s->pulses == 36) {
        uint8_t cmd7 = s->cmd_bits & 0x7fu;
        s->writing_cfg = (cmd7 == 0x65u);
        s->reading_cfg = (cmd7 == 0x56u);
        s->wr_byte = 0;
      }
    } else if (s->pulses >= 38 && s->pulses <= 45 && s->writing_cfg) {
      s->wr_byte = (uint8_t)((s->wr_byte << 1) | (s->host_dout ? 1u : 0u));
      if (s->pulses == 45)
        s->cfg = s->wr_byte;
    }
  } else if (!high && s->high) {
    if (clk - s->high_since >= 100 || s->pulses == 46)
      s->pulses = 0;
  }
  s->high = high;
  return 0;
}
static int gpio_get_level(unsigned pin) {
  struct line *s = &lane[ch_of(pin)];
  assert(!s->armed);
  if (!s->pulses)
    return 0;
  if (s->pulses <= 24)
    return (s->bits >> (24 - s->pulses)) & 1;
  if (s->pulses >= 25 && s->pulses <= 27)
    return !s->stuck;
  if (s->pulses >= 38 && s->pulses <= 45 && s->reading_cfg)
    return (s->cfg >> (45 - s->pulses)) & 1;
  return 1;
}
#include "../scale/main/bridge_adc.c"
static void edge(int i, int bits, bool stuck) {
  struct line *s = &lane[i];
  assert(s->armed);
  s->pulses = 0;
  s->bits = bits;
  s->stuck = stuck;
  s->irq(s->arg);
  assert(!s->armed);
}
static void drain(void) {
  if (!setjmp(stop))
    worker(NULL);
}
static int batch;
static void saturate(void) {
  bridge_sample_t s;
  clk += 25000;
  if (batch < 65)
    edge(batch % 2, 60, false);
  else if (batch == 65) {
    for (int i = 0; i < 64; i++)
      assert(bridge_adc_next(&s) && s.valid);
    assert(!bridge_adc_next(&s));
    edge(1, 21, false);
  } else if (batch == 66) {
    assert(bridge_adc_next(&s) && !s.valid);
    edge(0, 22, false);
  } else {
    on_wait = NULL;
    return;
  }
  batch++;
}
int main(void) {
  clk = 10000;
  bridge_adc_start();
  assert(bridge_adc_config_byte(0) == CS1237_CFG_C53_BRIDGE);
  assert(bridge_adc_config_byte(1) == CS1237_CFG_C53_BRIDGE);
  int64_t t0 = clk;
  edge(0, 0x7fe123, false);
  edge(1, 0xffffeb, false);
  drain();
  bridge_sample_t s;
  assert(bridge_adc_next(&s) && s.valid && s.us == t0 &&
         s.code == 0x7fe123 && s.channel == 0);
  assert(bridge_adc_next(&s) && s.valid && s.us == t0 && s.code == -21 &&
         s.channel == 1);
  assert(!bridge_adc_next(&s));
  edge(1, 50, false);
  clk += 24050;
  drain();
  assert(bridge_adc_next(&s) && !s.valid);
  edge(0, 42, true);
  drain();
  assert(bridge_adc_next(&s) && !s.valid && retry_ticks >= 3);
  on_wait = saturate;
  drain();
  assert(batch == 67 && bridge_adc_next(&s) && s.valid && s.code == 22);
  puts("PASS C5.3 CS1237 ISR masking, 0x5C config verify, simultaneous DRDY, "
       "late service, stuck DOUT backoff, queue loss and recovery");
}
