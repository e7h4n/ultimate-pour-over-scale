// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "bridge.h"

bool inputs_init(const bridge_cal_t *cal);
void inputs_poll(scale_t *s);
void inputs_sync(const scale_t *s);
