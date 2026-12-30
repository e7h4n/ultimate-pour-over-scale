// SPDX-License-Identifier: Apache-2.0
// Drive the actual ISR and read task to an empty queue with simulated
// pins/time. The task runs sequentially. No physical GPIO timing or preemption
// is inferred.
#include "bridge_adc.h"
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
  bool high, armed, stuck;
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
#define ESP_ERROR_CHECK(e) assert((e) == 0)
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
static int gpio_config(const gpio_config_t *c) {
  assert((c->mode == 1 &&
          c->pin_bit_mask == ((1 << 15) | (1 << 16) | (1 << 18))) ||
         (c->mode == 2 && c->pin_bit_mask == ((1 << 17) | (1 << 19))));
  return 0;
}
static int gpio_install_isr_service(int flags) {
  assert(!flags);
  return ESP_ERR_INVALID_STATE;
}
static int ch(int pin) {
  assert(pin == 17 || pin == 19);
  return (pin - 17) / 2;
}
static int gpio_set_intr_type(int pin, int type) {
  assert(ch(pin) >= 0 && type == GPIO_INTR_LOW_LEVEL);
  return 0;
}
static int gpio_isr_handler_add(int pin, void (*fn)(void *), void *arg) {
  struct line *s = &lane[ch(pin)];
  s->irq = fn;
  s->arg = arg;
  s->armed = true;
  return 0;
}
static int gpio_intr_disable(int pin) {
  struct line *s = &lane[ch(pin)];
  assert(s->armed);
  s->armed = false;
  return 0;
}
static int gpio_intr_enable(int pin) {
  struct line *s = &lane[ch(pin)];
  assert(!s->armed && !s->high && s->pulses == 25);
  s->armed = true;
  return 0;
}
static void gpio_set_level(unsigned pin, bool high) {
  if (pin == 15)
    return;
  struct line *s = &lane[ch(pin + 1)];
  assert(!s->armed);
  if (high) {
    assert(!s->high);
    s->pulses++;
  }
  s->high = high;
}
static int gpio_get_level(unsigned pin) {
  struct line *s = &lane[ch(pin)];
  assert(!s->armed);
  if (!s->pulses)
    return 0;
  if (s->pulses == 25)
    return !s->stuck;
  assert(s->high && s->pulses < 25);
  return (s->bits >> (24 - s->pulses)) & 1;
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
// Run the whole overflow and recovery sequence in one read_task invocation.
// Resuming the mock from the harness would reset its local overflow flag.
static int batch;
static void saturate(void) {
  bridge_sample_t s;
  clk += 12500;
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
  assert(clk == 10300);
  edge(0, 0x7fe123, false);
  edge(1, 0xffffeb, false);
  drain();
  bridge_sample_t s;
  assert(bridge_adc_next(&s) && s.valid && s.us == 10300 &&
         s.code == 0x7fe123 && s.channel == 0);
  assert(bridge_adc_next(&s) && s.valid && s.us == 10300 && s.code == -21 &&
         s.channel == 1);
  assert(!bridge_adc_next(&s) && clk == 10400);
  edge(1, 50, false);
  clk += 8050;
  drain();
  assert(bridge_adc_next(&s) && !s.valid);
  edge(0, 42, true);
  drain();
  assert(bridge_adc_next(&s) && !s.valid && retry_ticks >= 3);
  on_wait = saturate;
  drain();
  assert(batch == 67 && bridge_adc_next(&s) && s.valid && s.code == 22);
  puts("PASS ISR masking, simultaneous DRDY, queued ordering, late service, "
       "stuck DOUT backoff, queue loss and recovery (host emulation)");
}
