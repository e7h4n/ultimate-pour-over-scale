// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "driver/i2c_master.h"
// Preflight budget only: allow 250 mV for supply droop below the idle reading.
// Measure at U17 VIN on real hardware. VSENSE is SYS, not cell state of charge.
#define R3_SCAN_MIN_MV 3450
void r3_aux_start(i2c_master_bus_handle_t host);
int r3_sys_mv(void);  // Negative on invalid reading.
