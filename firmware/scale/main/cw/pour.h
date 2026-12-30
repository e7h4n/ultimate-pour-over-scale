// SPDX-License-Identifier: MIT
#pragma once
#include <stdbool.h>
#include <stdint.h>
// Tare and pour detection use synchronized 10 Hz weight histories.
#define CW_POUR_WEIGHTS 128
#define CW_POUR_LOOKBACK_US 5000000
#define CW_POUR_PLATEAU_US 1000000
#define CW_POUR_SPREAD_CG 20
#define CW_POUR_GAP_US 1000000
#define CW_POUR_ONSET_CG 30

typedef struct {int64_t us;int32_t cg;} cw_pour_weight_t;
typedef struct {
    cw_pour_weight_t weights[CW_POUR_WEIGHTS];
    unsigned weight_count,weight_next;
} cw_pour_t;

void cw_pour_weight(cw_pour_t *p,int64_t us,int32_t weight_cg);
// Find the median of the most recent stable plateau in the five-second window.
bool cw_pour_zero(const cw_pour_t *p,int64_t end_us,int32_t *zero_cg);
