// SPDX-License-Identifier: Apache-2.0
#include "../../pcb/C5.3/Firmware/scale_port.h"
#include "bridge.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
static unsigned word, nc, dt, dt_start, pin, pulses;
static bool level, fail;
static void write_pin(unsigned k, bool v) {
  assert(k == pin && level != v);
  level = v;
  if (v) {
    assert(dt >= dt_start);
    dt_start = dt;
    pulses++;
  } else
    assert(dt > dt_start);
}
static void delay(unsigned v) {
  assert(v >= 1);
  dt += v;
}
static bool sense(unsigned k) {
  assert(k == nc);
  if (!pulses)
    return false;
  if (pulses == 25)
    return !fail;
  assert(level && dt > dt_start && pulses <= 24);
  return (word >> (24 - pulses)) & 1;
}
static unsigned audit(int ch, uint32_t bits, bool stuck) {
  pin = ch ? F33_A2_CK : F33_A1_CK;
  nc = ch ? F33_A2_RDY : F33_A1_RDY;
  word = bits;
  pulses = 0;
  dt = dt_start = 0;
  int32_t out = 0;
  fail = stuck;
  bool ok = f33_read((f33_io){write_pin, sense, delay}, ch, &out);
  assert(ok == (!stuck && bits != 0x800000 && bits != 0x7fffff));
  assert(pulses == 25 && !level && dt == 50);
  if (ok)
    assert(out == (bits & 0x800000 ? (int32_t)bits - 16777216 : (int32_t)bits));
  return (unsigned)ok;
}
static const bridge_cal_t cal = {{0, 0}, {{.001, 0}, {0, -.001}}};
static scale_t s;
static bridge_t b;
static int64_t us;
static fx_input_t shown;
static void reset(void) {
  scale_init(&s, 180, 10);
  assert(bridge_init(&b, &cal));
  us = 100000;
}
static void feed(int a, int y) {
  us += 12500;
  assert(bridge_push(&b, &s, 0, us, a));
  assert(bridge_push(&b, &s, 1, us + 6100, -y));
  bridge_watch(&b, &s, us + 6500);
  assert(scale_frame(&s, us + 6500, us / 1e6f, .0125f, 0, &shown));
}
static void fill(int n, int a, int y) {
  for (int k = 0; k < n; k++)
    feed(a, y);
}
static void start(void) {
  reset();
  fill(240, 100000, 120000);
  for (int j = 0; j <= 400; j++)
    feed(100000 + j * 25, 120000 + j * 100);
  assert(s.f.state == FLOW_BREW && !s.interrupted && !shown.missing);
  assert(fabsf(s.out_rate - 8) < .02);
}
int main(void) {
  for (int ch = 0; ch < 2; ch++) {
    for (unsigned i = 0; i < 65536; i++)
      audit(ch, (i * 65537u + 0x123456u) & 0xffffff, false);
    for (unsigned w = 0x7ffffe; w <= 0x800001; w++)
      audit(ch, w, false);
    audit(ch, 0, false);
    audit(ch, 0xffffff, false);
    audit(ch, 0xaaaaaa, true);
  }
  puts("PASS 131086 simulated 25-clock reads including saturation, signed "
       "extremes and stuck DOUT");
  assert(!bridge_init(&b, NULL));
  bridge_cal_t no = cal;
  no.grams_per_count[0][0] = NAN;
  assert(!bridge_init(&b, &no));
  no = cal;
  no.grams_per_count[0][0] = 1e-9;
  assert(!bridge_init(&b, &no));
  reset();
  fill(4, 500, 0);
  assert(!s.online && shown.missing && !s.have_live);
  fill(80, 200040, 0);
  assert(fabsf(s.f.reading - 200.04f) < .001f);
  assert(flow_event(&s.f, FLOW_RIGHT, 0));
  fill(60, 200050, 0);
  assert(fabsf(s.f.reading - s.f.zero - .01f) < .00006f && shown.weight == 0);
  fill(60, 200140, 0);
  assert(fabsf(shown.weight - .1f) < .001f);
  puts(
      "PASS calibration guards, startup masking, tare before display rounding");
  for (int i = 0; i < 7; i++) {
    start();
    switch (i) {
    case 0:
      assert(!bridge_push(&b, &s, 0, us + 12500, 8388607));
      break;
    case 1:
      assert(!bridge_push(&b, &s, 1, us + 18600, -8388608));
      break;
    case 2:
      assert(!bridge_push(&b, &s, 0, us, 0));
      break;
    case 3:
      assert(!bridge_push(&b, &s, 0, us - 100, 0));
      break;
    case 4:
      assert(!bridge_push(&b, &s, 0, us + 25000, 0));
      break;
    case 5:
      bridge_watch(&b, &s, us + 50000);
      break;
    case 6:
      assert(!bridge_push(&b, &s, 2, us + 12500, 0));
      break;
    }
    assert(!s.online && s.interrupted && !s.f.valid && !s.have_live);
    assert(!flow_event(&s.f, FLOW_RIGHT, 0));
    us += 51000;
    fill(100, 0, 0);
    assert(s.f.state == FLOW_BREW && s.interrupted && shown.missing);
    assert(!s.f.valid && !flow_event(&s.f, FLOW_RIGHT, 0));
    assert(scale_frame(&s, us + 8000, us / 1e6f, .016f, 1, &shown));
    assert(scale_frame(&s, us + 24500, us / 1e6f, .016f, 0, &shown));
    assert(s.f.state == FLOW_IDLE && !scale_waiting(&s) && !s.interrupted);
  }
  puts("PASS seven mid-pour faults latch interruption, no false cup lift or "
       "tare");
  start();
  fill(240, 110000, 160000);
  fill(520, 0, 160000);
  assert(s.f.state == FLOW_DONE && !s.interrupted);
  fprintf(stderr, "lift returned %d / %d, zero %d %d, end %lld\n", s.water,
          s.out, s.duo.zero[0], s.duo.zero[1], (long long)s.duo.end_us);
  assert(abs(s.water - 5000) <= 1 && abs(s.out - 4000) <= 1);
  puts("PASS 10 g/s input, 8 g/s beverage, stop and lift retain 50.0 / 40.0 g");
  return 0;
}
