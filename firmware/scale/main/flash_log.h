// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "brew_log.h"

void flash_log_init(void);
// Call on the control task after each sample, accepted TDS and UI frame.
void flash_log_observe(const scale_t *s, input_pair_t sample);
// Control task only, after submitting FLOW_OFF. Includes verification of the last flash write.
bool flash_log_ready_for_off(void);
bool flash_log_command(const char *cmd);
