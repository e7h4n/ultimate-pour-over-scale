// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "brew_log.h"

void tf_card_init(void);
// Call on the control task after each sample, accepted TDS and UI frame.
void tf_card_observe(const scale_t *s, input_pair_t sample);
// Control task only, after submitting FLOW_OFF. Includes file close and unmount.
bool tf_card_ready_for_off(void);
