// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "sdio_slot.h"
void link_start(void);
bool link_poll(packet_t *p);
void link_send(packet_t p);
void link_quiesce(void);
