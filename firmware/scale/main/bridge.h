// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "scale.h"
#include <stdbool.h>
#include <stdint.h>

// Rows describe the physical supports (filter, server), columns are J4, J5.
// Sign, scale and cross-talk are measured for the assembled unit. No default
// slope.
typedef struct {
  double zero[2], grams_per_count[2][2];
} bridge_cal_t;
typedef struct {
  int64_t time[4], last_edge;
  int32_t code[4];
  int period, warm, n;
} bridge_lane_t;
typedef struct {
  bridge_cal_t cal;
  bridge_lane_t lane[2];
  int64_t next, last_pair;
  float total[42], support[8][2];
  unsigned n, index, bin, quick, small;
  bool ready;
} bridge_t;
bool bridge_init(bridge_t *b, const bridge_cal_t *cal);
// Ingest each independent DRDY event exactly once, sequentially on the UI task.
// Returns false on a fault. A valid sample need not emit a new pair.
bool bridge_push(bridge_t *b, scale_t *s, int ch, int64_t us, int32_t code);
void bridge_fault(bridge_t *b, scale_t *s);
void bridge_watch(bridge_t *b, scale_t *s, int64_t now);
