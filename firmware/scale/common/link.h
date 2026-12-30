// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "wire.h"
void link_start(void);
bool link_poll(packet_t *p);
void link_send(packet_t p);
bool link_stop(void);
void link_quiesce(void);
