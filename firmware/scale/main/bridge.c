// SPDX-License-Identifier: Apache-2.0
#include "bridge.h"
#ifdef ESP_PLATFORM
#include "sdkconfig.h"
#endif
#ifdef CONFIG_FLOAT_FLASH_LOG
#include "flash_log.h"
#endif
#include <math.h>
#include <string.h>

#ifdef CONFIG_FLOAT_C53
/* CS1237 runs at 40 Hz (25 ms period); 4-point decimation emits exact 10 Hz pairs. */
#define PERIOD      25000
#define MAX_WAIT    60000
#define DT_MIN_US   18000
#define DT_MAX_US   33000
#define BIN_COUNT   4
#define BIN_CENTROID_US 37500
#define BIN_TO_CG   25.0
#else
/* Legacy 80 Hz ADS1232 cadence (used by host validation scenarios.py). */
#define PERIOD      12500
#define MAX_WAIT    30000
#define DT_MIN_US   10000
#define DT_MAX_US   15000
#define BIN_COUNT   8
#define BIN_CENTROID_US 43750
#define BIN_TO_CG   12.5
#endif

bool bridge_init(bridge_t *b, const bridge_cal_t *cal) {
  if (!b)
    return false;
  *b = (bridge_t){0};
  if (!cal)
    return false;
  const double (*m)[2] = cal->grams_per_count;
  double norm2 = 0;
  for (int j = 0; j < 2; j++) {
    if (!isfinite(cal->zero[j]) || fabs(cal->zero[j]) >= 8388607)
      return false;
    for (int k = 0; k < 2; k++) {
      if (!isfinite(m[j][k]) || fabs(m[j][k]) > 1)
        return false;
      norm2 += m[j][k] * m[j][k];
    }
  }
  // Reject ill-conditioned matrices as well as uncalibrated units.
  double det = m[0][0] * m[1][1] - m[0][1] * m[1][0];
  if (norm2 < 1e-15 || fabs(det) < .01 * norm2)
    return false;
  b->cal = *cal;
  b->ready = true;
  return true;
}

void bridge_fault(bridge_t *b, scale_t *s) {
  bridge_cal_t cal = b->cal;
  bool ready = b->ready;
  *b = (bridge_t){.cal = cal, .ready = ready};
  scale_sensor_lost(s);
}

void bridge_watch(bridge_t *b, scale_t *s, int64_t now) {
  for (int i = 0; i < 2; i++) {
    int64_t last = b->lane[i].last_edge;
    if (last && now - last > MAX_WAIT) {
      bridge_fault(b, s);
      return;
    }
  }
  if (b->last_pair && now - b->last_pair > MAX_WAIT + 3 * PERIOD)
    bridge_fault(b, s);
}

static bool interpolate(const bridge_lane_t *lane, int64_t t, double *v) {
  for (int i = 1; i < lane->n; i++) {
    int64_t a = lane->time[i], z = lane->time[i - 1];
    if (a <= t && t <= z && z > a) {
      *v = lane->code[i] +
           (double)(t - a) / (z - a) * (lane->code[i - 1] - lane->code[i]);
      return true;
    }
  }
  return false; // No prediction through gaps.
}

static float mean(const bridge_t *b, int count, int back) {
  double sum = 0;
  for (int i = 0; i < count; i++)
    sum += b->total[(b->index + 42 - back - i) % 42];
  return (float)(sum / count);
}

static bool emit(bridge_t *b, scale_t *s, int64_t t) {
  double raw[2], g[2];
  for (int j = 0; j < 2; j++) {
    if (!interpolate(&b->lane[j], t, &raw[j]))
      return false;
    raw[j] -= b->cal.zero[j];
  }
  for (int j = 0; j < 2; j++) {
    g[j] = b->cal.grams_per_count[j][0] * raw[0] +
           b->cal.grams_per_count[j][1] * raw[1];
    if (!isfinite(g[j]) || fabs(g[j]) > 10000)
      return false;
    b->support[b->bin][j] = (float)g[j];
  }
  b->last_pair = t;
  b->index = (b->index + 1) % 42;
  b->total[b->index] = (float)(g[0] + g[1]);
  if (b->n < 42)
    b->n++;
  if (++b->bin == BIN_COUNT) {
    b->bin = 0;
    double a = 0, d = 0;
    for (int i = 0; i < BIN_COUNT; i++) {
      a += b->support[i][0];
      d += b->support[i][1];
    }
    // Match event time to the decimation centroid. Hand off 0.01 g to the event
    // path.
    const int64_t us = t - BIN_CENTROID_US;
    const int32_t filter = (int32_t)llround(a * BIN_TO_CG);
    const int32_t server = (int32_t)llround(d * BIN_TO_CG);
    if (!scale_sample(s, us, filter, server))
      return false;
#ifdef CONFIG_FLOAT_FLASH_LOG
    // The two interpolated windows have the same centroid. No new ADC reads.
    flash_log_observe(s, (input_pair_t){.sample=true, .us=us,
                    .filter_cg=filter, .server_cg=server});
#endif
  }
  if (b->n >= 3 && s->online) {
    float fast =
        0.29289322f * (b->total[b->index] + b->total[(b->index + 40) % 42]) +
        0.41421356f * b->total[(b->index + 41) % 42];
    float live = fast;
    if (b->n == 42) {
      float tiny = mean(b, 5, 0);
      if (fabsf(fast - mean(b, 16, 0)) >= .13f)
        b->quick = 28;
      else if (b->quick)
        b->quick--;
      if (fabsf(tiny - mean(b, 32, 10)) > .08f)
        b->small = 28;
      else if (b->small)
        b->small--;
      if (!b->quick)
        live = b->small ? tiny : mean(b, 32, 0);
    }
    // Tare from a settled estimate, even if a previous blip is still
    // holding the live path in fast mode. Never average over a fresh step.
    float reference = live;
    if (b->n == 42 && s->f.stable) {
      float deep = mean(b, 42, 0);
      if (fabsf(mean(b, 16, 0) - deep) < .04f && fabsf(fast - deep) < .14f)
        reference = deep;
    }
    s->reference_g = reference;
    s->live_g = live;
    s->have_live = true;
  }
  return true;
}

static bool sample(bridge_t *b, scale_t *s, int ch, int64_t us, int32_t code) {
  if (!b->ready || (unsigned)ch > 1 || us <= 0 || code <= -8388608 ||
      code >= 8388607)
    return false;
  bridge_lane_t *l = &b->lane[ch];
  if (l->last_edge) {
    int64_t dt = us - l->last_edge;
    if (dt < DT_MIN_US || dt > DT_MAX_US)
      return false;
    l->period += (int)(dt - l->period) / 8;
  } else
    l->period = PERIOD;
  l->last_edge = us;
  // TI SBAS350H, discard unsettled conversions. Each internal oscillator is
  // independent.
  if (l->warm < 4) {
    l->warm++;
    return true;
  }
  if (l->n < 4)
    l->n++;
  for (int i = l->n - 1; i > 0; i--) {
    l->time[i] = l->time[i - 1];
    l->code[i] = l->code[i - 1];
  }
  l->time[0] = us - 2 * l->period;
  l->code[0] = code;
  bridge_lane_t *o = &b->lane[1 - ch];
  if (!o->last_edge || us - o->last_edge > MAX_WAIT)
    return false;
  if (o->n < 2 || l->n < 2)
    return true;
  int64_t last = l->time[0] < o->time[0] ? l->time[0] : o->time[0];
  if (!b->next)
    b->next = last;
  while (last >= b->next) {
    if (!emit(b, s, b->next))
      return false;
    b->next += PERIOD;
  }
  return true;
}

bool bridge_push(bridge_t *b, scale_t *s, int ch, int64_t us, int32_t code) {
  if (sample(b, s, ch, us, code))
    return true;
  bridge_fault(b, s);
  return false;
}
