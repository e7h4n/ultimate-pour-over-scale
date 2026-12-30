// SPDX-License-Identifier: Apache-2.0
// Compile the same C files as the A5 build. No independent rewrite of the
// estimator.
#include "bridge.h"
#include "test_header.h"
#include <math.h>
#include <stddef.h>

static double digit(double g) {
  return copysign(floor(fabs(g) * 10 + 0.500001) / 10, g);
}
// Inputs: aligned edge-time array [seconds not used, units are microseconds],
// J4/J5 code arrays. Output: actual control task's fx_input_t data alongside
// its own 10Hz held reference.
int replay(const int32_t *t0, const int32_t *x, int n, const int32_t *t1,
           const int32_t *y, int m, const int32_t *t, int frames, double *out,
           int tare_us) {
  scale_t s;
  bridge_t b;
  if (!bridge_init(&b, &unit_cal))
    return -1;
  scale_init(&s, 180, 1);
  s.require_bridge = true;
  int next = 0, other = 0, bad = 0;
  bool tared = false;
  double basezero = 0;
  for (int i = 0; i < frames; i++) {
    int64_t now = 10000000LL + t[i];
    while ((next < n && t0[next] <= t[i]) || (other < m && t1[other] <= t[i])) {
      if (other >= m || (next < n && t0[next] <= t1[other])) {
        if (!bridge_push(&b, &s, 0, 10000000LL + t0[next], x[next]))
          bad++;
        next++;
      } else {
        if (!bridge_push(&b, &s, 1, 10000000LL + t1[other], y[other]))
          bad++;
        other++;
      }
    }
    bridge_watch(&b, &s, now);
    int press = t[i] >= tare_us && !tared ? 2 : 0;
    if (press) {
      tared = true;
      basezero = s.raw[0] / 100.;
    }
    fx_input_t f;
    scale_frame(&s, now, t[i] * 1e-6f,
                i ? (t[i] - t[i - 1]) * 1e-6f : .0165763f, press, &f);
    if (f.tared)
      basezero = s.raw[0] / 100.;
    int state = s.f.state;
    double *o = out + 12 * i;
    o[0] = digit(f.mode == FX_IDLE ? f.weight : f.water);
    o[1] = f.mode == FX_IDLE ? s.raw[0] / 100. - basezero : s.water / 100.;
    o[2] = s.live_g - s.f.zero;
    o[3] = s.raw[0] * .01;
    o[4] = f.out_flow;
    o[5] = state;
    o[6] = f.missing;
    o[7] = s.interrupted;
    o[8] = s.out * .01;
    o[9] = s.water * .01;
    o[10] = s.onset_us ? (s.onset_us - 10000000) * 1e-6 : 0;
    o[11] = f.tared;
  }
  return bad;
}
