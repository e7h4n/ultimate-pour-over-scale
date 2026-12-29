// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "flow.h"

void p4_power_init(void);
bool p4_power_touch(bool down, uint32_t errors);
bool p4_power_can_stop(const flow_t *flow);
void p4_power_finish(void);
